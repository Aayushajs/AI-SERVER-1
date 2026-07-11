"""
main.py

FastAPI application with 5 endpoints:

  Existing (kept from setup):
  GET  /          - welcome message
  GET  /health    - confirms server is running

  Step 11 (new):
  POST /chat      - receives patient message, calls chatbot.py, returns bot reply
  GET  /pending   - returns all PENDING_REVIEW SOAP notes for doctor dashboard
  POST /review    - doctor approves or requests more info on a SOAP note

Session state (slots + conversation history) is stored in memory using a
plain dict keyed by patient_id. This is fine for a single-server demo.
A production system would store session state in Redis or the database.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import sys
import os

# Make sure app/ folder is in path so imports work correctly
sys.path.insert(0, os.path.dirname(__file__))

from chatbot import chat, empty_slots
from database import get_pending_soaps, update_status

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Safe-Med AI Triage API",
    description="LangChain + Groq powered patient triage system with doctor review",
    version="2.0.0"
)

# ---------------------------------------------------------------------------
# In-memory session store
# Stores slots and conversation history per patient_id
# Format: { "patient_001": { "slots": {...}, "history": [...] } }
# ---------------------------------------------------------------------------

sessions = {}


def get_session(patient_id: str) -> dict:
    """
    Returns existing session for patient_id, or creates a fresh one.
    Called at the start of every /chat request.
    """
    if patient_id not in sessions:
        sessions[patient_id] = {
            "slots": empty_slots(),
            "history": []
        }
    return sessions[patient_id]


# ---------------------------------------------------------------------------
# Request and response models
# Pydantic models validate incoming JSON automatically.
# FastAPI returns a clear 422 error if required fields are missing.
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    patient_id: str
    message: str


class ChatResponse(BaseModel):
    patient_id: str
    response: str
    slots: dict
    soap_ready: bool
    predicted_specialist: Optional[str] = None
    confidence_score: Optional[float] = None
    soap_id: Optional[int] = None


class ReviewRequest(BaseModel):
    soap_id: int
    action: str          # must be "APPROVED" or "NEEDS_MORE_INFO"
    note: Optional[str] = None   # optional doctor note, not saved to DB yet
                                  # placeholder for future feature


# ---------------------------------------------------------------------------
# Existing routes (kept from original setup, descriptions updated)
# ---------------------------------------------------------------------------

@app.get("/")
async def root():
    return {"message": "Welcome to Safe-Med AI Triage API"}


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "Safe-Med AI Triage",
        "model": "LangChain + Groq (llama-3.1-8b-instant)",
        "version": "2.0.0"
    }


# ---------------------------------------------------------------------------
# POST /chat — Step 11
# ---------------------------------------------------------------------------

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Main chat endpoint. Called on every patient message.

    Retrieves or creates the session for this patient_id, passes the
    message and current session state to chatbot.py, then updates the
    session with whatever slots were filled and the new history entry.

    Returns the bot's reply plus the current slot state and soap_ready flag.
    When soap_ready is True, also returns predicted_specialist, confidence_score,
    and soap_id so the frontend knows the conversation is complete.
    """
    patient_id = request.patient_id
    user_message = request.message

    # Get or create session for this patient
    session = get_session(patient_id)

    try:
        result = chat(
            patient_id=patient_id,
            user_message=user_message,
            slots=session["slots"],
            conversation_history=session["history"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")

    # Update session with new slot state
    session["slots"] = result["slots"]

    # Append both messages to conversation history
    session["history"].append({"role": "user", "content": user_message})
    session["history"].append({"role": "assistant", "content": result["response"]})

    # If SOAP is ready, clear the session so this patient_id can start fresh
    # if they ever chat again (e.g. a new complaint in a future visit)
    if result["soap_ready"]:
        del sessions[patient_id]

    return ChatResponse(
        patient_id=patient_id,
        response=result["response"],
        slots=result["slots"],
        soap_ready=result["soap_ready"],
        predicted_specialist=result.get("predicted_specialist"),
        confidence_score=result.get("confidence_score"),
        soap_id=result.get("soap_id")
    )


# ---------------------------------------------------------------------------
# GET /pending — Step 11
# ---------------------------------------------------------------------------

@app.get("/pending")
async def get_pending():
    """
    Returns all SOAP notes with status = PENDING_REVIEW.
    Called by the Streamlit doctor dashboard (Step 13) to populate
    the table of cases waiting for review.

    Returns an empty list if nothing is pending, never raises an error
    for an empty result since that is a valid state.
    """
    try:
        pending = get_pending_soaps()
        return {"pending_cases": pending, "count": len(pending)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# ---------------------------------------------------------------------------
# POST /review — Step 11
# ---------------------------------------------------------------------------

@app.post("/review")
async def review_soap(request: ReviewRequest):
    """
    Doctor approves or requests more info on a specific SOAP note.
    Called from the Streamlit dashboard when the doctor clicks
    Approve or Request More Info on a pending case.

    action must be exactly "APPROVED" or "NEEDS_MORE_INFO".
    Returns 400 if an invalid action is passed.
    """
    valid_actions = {"APPROVED", "NEEDS_MORE_INFO"}
    if request.action not in valid_actions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid action '{request.action}'. Must be APPROVED or NEEDS_MORE_INFO."
        )

    success = update_status(soap_id=request.soap_id, status=request.action)

    if not success:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update SOAP note {request.soap_id}."
        )

    return {
        "message": f"SOAP note {request.soap_id} updated to {request.action}.",
        "soap_id": request.soap_id,
        "status": request.action
    }