"""
chatbot.py

Handles the full patient conversation flow:
  Step 4 - LangChain + Groq connection, medical receptionist system prompt
  Step 5 - Slot tracking logic (chief_complaint, duration, severity, history)
  Step 6 - SOAP note generation once all 4 slots are filled

After Step 6, it automatically:
  - Calls predict_specialist() from ml_model.py
  - Saves everything to PostgreSQL via database.py

Single entry point for main.py to call: chat()
"""

import os
import json
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from ml_model import predict_specialist
from database import save_message, save_soap_note

load_dotenv()

# ---------------------------------------------------------------------------
# LLM setup — loaded once when module is imported
# ---------------------------------------------------------------------------

llm = ChatGroq(
    api_key=os.getenv("GROQ_API_KEY"),
    model_name="llama-3.1-8b-instant",   # free, fast, confirmed in your project plan
    temperature=0.3                 # low temperature = consistent, focused replies
                                    # higher values make it more creative but less
                                    # reliable for structured slot collection
)

# ---------------------------------------------------------------------------
# Slot tracking — Step 5
# ---------------------------------------------------------------------------

def empty_slots() -> dict:
    """Returns a fresh slots dictionary with all values set to None."""
    return {
        "chief_complaint": None,
        "duration": None,
        "severity": None,
        "history": None
    }


def all_slots_filled(slots: dict) -> bool:
    """Returns True only when every slot has a value."""
    return all(value is not None for value in slots.values())


# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

def build_collection_prompt(slots: dict) -> str:
    """
    Builds the system prompt for slot collection (Steps 4 and 5).

    Passes the current slot state directly into the prompt so the LLM
    always knows exactly what it has already collected and what it still
    needs to ask. This is the core of the slot-filling logic: the LLM
    doesn't need to remember anything between turns because we tell it
    the current state on every single message.

    The LLM is instructed to extract slot values from whatever the patient
    says naturally, not just from direct answers. For example if a patient
    says "I've had this knee pain since I fell last week playing cricket",
    the LLM should extract:
      chief_complaint = "knee pain"
      duration        = "one week"
      history         = "fell while playing cricket"
    ...all from one sentence, and only ask for severity since that's missing.
    """
    return f"""You are a medical receptionist at a clinic. Your job is to collect 
information from the patient by having a natural, empathetic conversation.

You need to collect exactly these 4 pieces of information:
1. chief_complaint - What is the main symptom or problem?
2. duration - How long have they had this problem?
3. severity - Is it mild, moderate, or severe?
4. history - Any relevant background? (what caused it, past conditions, medications)

CURRENT SLOT STATE:
- chief_complaint: {slots['chief_complaint']}
- duration: {slots['duration']}  
- severity: {slots['severity']}
- history: {slots['history']}

RULES:
- Ask for ONE missing slot at a time. Never ask two questions in one message.
- Extract slot values from what the patient says naturally, even if they 
  volunteer multiple pieces of information in one message.
- Be warm and empathetic. This is a patient who may be unwell.
- For severity, ask: "Would you describe it as mild, moderate, or severe?"
- Keep your responses short, 1-3 sentences maximum.
- Once you have collected a piece of information, never ask for it again.
- Only ask about what is still None in the slot state above.

IMPORTANT: Respond ONLY with your next message to the patient.
Do not include any JSON, slot labels, or internal notes in your reply."""


SOAP_GENERATION_PROMPT = """You are a medical documentation assistant. 
Based on the patient information provided, generate a structured SOAP note.

Return ONLY a valid JSON object with exactly these 4 keys:
{{
  "subjective": "What the patient reported in their own words",
  "objective": "Observable symptoms and relevant patient details",
  "assessment": "Possible cause or condition based on reported symptoms",
  "plan": "Recommended next step (e.g. refer to specialist, further examination)"
}}

Do not include any text before or after the JSON object.
Do not include markdown formatting or code blocks."""


# ---------------------------------------------------------------------------
# Slot extraction — Step 5
# ---------------------------------------------------------------------------

def extract_slots_from_response(slots: dict, user_message: str, ai_response: str) -> dict:
    """
    Uses a separate LLM call to extract slot values from the conversation.

    Why a separate call: the main conversation LLM is focused on giving
    a good patient-facing response. Asking it to also output structured
    JSON in the same response makes its replies awkward and inconsistent.
    Keeping extraction separate means each LLM call has one clear job.

    This runs after every user message and updates only the slots that
    are still None. Already-filled slots are never overwritten, since
    the patient's first answer is always the most accurate one.
    """
    extraction_prompt = f"""Extract medical information from this patient message.

Patient said: "{user_message}"
Assistant just said: "{ai_response}"

Current slot state (None means not collected yet):
- chief_complaint: {slots['chief_complaint']}
- duration: {slots['duration']}
- severity: {slots['severity']}  
- history: {slots['history']}

Extract any NEW information from the patient message and return ONLY a JSON object:
{{
  "chief_complaint": "extracted value or null if not mentioned",
  "duration": "extracted value or null if not mentioned", 
  "severity": "mild/moderate/severe or null if not mentioned",
  "history": "extracted value or null if not mentioned"
}}

Rules:
- Only extract from what the patient said, not from the assistant response.
- Return null for slots already filled (do not re-extract them).
- Return null for anything not clearly mentioned by the patient.
- Return ONLY the JSON object, no other text."""

    try:
        response = llm.invoke([HumanMessage(content=extraction_prompt)])
        raw = response.content.strip()

        # Strip markdown code blocks if LLM wraps response in them
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        extracted = json.loads(raw)

        # Only update slots that are still None
        # Never overwrite an already-filled slot
        updated_slots = slots.copy()
        for key in updated_slots:
            if updated_slots[key] is None and extracted.get(key) not in (None, "null", ""):
                updated_slots[key] = extracted[key]

        return updated_slots

    except Exception as e:
        print(f"Slot extraction error: {e}")
        return slots  # Return unchanged slots if extraction fails


# ---------------------------------------------------------------------------
# SOAP generation — Step 6
# ---------------------------------------------------------------------------

def generate_soap_note(slots: dict) -> dict:
    """
    Called once, after all 4 slots are confirmed filled.
    Sends slot data to the LLM with a structured formatting prompt
    and returns a dict with subjective, objective, assessment, plan.

    Returns a fallback dict if generation fails, so the rest of the
    flow (ML prediction, database save) can still proceed.
    """
    patient_summary = f"""
Chief Complaint: {slots['chief_complaint']}
Duration: {slots['duration']}
Severity: {slots['severity']}
History: {slots['history']}
"""

    try:
        response = llm.invoke([
            SystemMessage(content=SOAP_GENERATION_PROMPT),
            HumanMessage(content=f"Generate a SOAP note for this patient:\n{patient_summary}")
        ])

        raw = response.content.strip()

        # Strip markdown if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        soap = json.loads(raw)
        return soap

    except Exception as e:
        print(f"SOAP generation error: {e}")
        # Fallback so the flow doesn't break even if LLM output is malformed
        return {
            "subjective": slots.get("chief_complaint", "Not recorded"),
            "objective": f"Duration: {slots.get('duration')}. Severity: {slots.get('severity')}.",
            "assessment": "Unable to auto-generate. Requires doctor review.",
            "plan": "Refer to appropriate specialist based on symptoms."
        }


# ---------------------------------------------------------------------------
# Main chat function — single entry point for main.py
# ---------------------------------------------------------------------------

def chat(
    patient_id: str,
    user_message: str,
    slots: dict,
    conversation_history: list
) -> dict:
    """
    Main function called by main.py on every POST /chat request.

    Takes the current conversation state (slots + history) and the new
    user message. Returns the bot's response plus the updated state.

    main.py is responsible for storing slots and conversation_history
    between requests (in memory for now, since sessions are per patient_id).

    Parameters:
        patient_id           : unique ID for this patient session
        user_message         : what the patient just typed
        slots                : current slot dict (may have some None values)
        conversation_history : list of previous messages as dicts
                               [{"role": "user"/"assistant", "content": "..."}]

    Returns a dict:
        {
            "response": str,        # bot's reply to show the patient
            "slots": dict,          # updated slot state
            "soap_ready": bool,     # True when SOAP note has been generated
            "soap_note": dict,      # filled when soap_ready is True
            "predicted_specialist": str,   # filled when soap_ready is True
            "confidence_score": float,     # filled when soap_ready is True
            "soap_id": int          # database row id, filled when soap_ready is True
        }
    """

    # Save the incoming user message to database
    save_message(patient_id, "user", user_message)

    # Build conversation history in LangChain message format
    messages = [SystemMessage(content=build_collection_prompt(slots))]

    for msg in conversation_history:
        if msg["role"] == "user":
            messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            messages.append(AIMessage(content=msg["content"]))

    # Add the current user message
    messages.append(HumanMessage(content=user_message))

    # Get bot response from LLM
    response = llm.invoke(messages)
    bot_reply = response.content.strip()

    # Extract any newly provided slot values from this exchange
    updated_slots = extract_slots_from_response(slots, user_message, bot_reply)

    # Save the bot's response to database
    save_message(patient_id, "assistant", bot_reply)

    # Check if all slots are now filled
    if all_slots_filled(updated_slots):

        # Step 6: Generate SOAP note
        soap = generate_soap_note(updated_slots)

        # Step 8: Predict specialist
        ml_result = predict_specialist(
            chief_complaint=updated_slots["chief_complaint"],
            history=updated_slots["history"]
        )

        # Step 10: Save everything to database
        soap_id = save_soap_note(
            patient_id=patient_id,
            slots=updated_slots,
            soap=soap,
            predicted_specialist=ml_result["predicted_specialist"],
            confidence_score=ml_result["confidence_score"]
        )

        # Final message to patient confirming their info has been recorded
        completion_message = (
            f"Thank you. I have recorded all your information. "
            f"A doctor will review your case shortly. "
            f"Based on your symptoms, you may be seen by a "
            f"{ml_result['predicted_specialist']}."
        )

        # Save completion message too
        save_message(patient_id, "assistant", completion_message)

        return {
            "response": completion_message,
            "slots": updated_slots,
            "soap_ready": True,
            "soap_note": soap,
            "predicted_specialist": ml_result["predicted_specialist"],
            "confidence_score": ml_result["confidence_score"],
            "soap_id": soap_id
        }

    # Slots not yet complete — return bot reply and updated slot state
    return {
        "response": bot_reply,
        "slots": updated_slots,
        "soap_ready": False,
        "soap_note": None,
        "predicted_specialist": None,
        "confidence_score": None,
        "soap_id": None
    }