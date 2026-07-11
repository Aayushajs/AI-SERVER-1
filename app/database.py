"""
database.py

4 functions that talk to medical_ai_db:
  1. save_message()       - logs every chat message into conversations table
  2. save_soap_note()     - saves completed SOAP note into soap_notes table
  3. get_pending_soaps()  - returns all rows where status = PENDING_REVIEW
  4. update_status()      - changes a soap note status to APPROVED or NEEDS_MORE_INFO

Connection is created fresh per function call using the DATABASE_URL from .env.
This is fine for a project of this scale. A production system would use a
connection pool, but that adds complexity you don't need right now.
"""

import psycopg2
import psycopg2.extras
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def get_connection():
    """
    Opens and returns a connection to medical_ai_db.
    Called at the start of every function below.
    Kept separate so if you ever want to switch to connection pooling later,
    you only change this one function, nothing else.
    """
    return psycopg2.connect(DATABASE_URL)


# ---------------------------------------------------------------------------
# 1. save_message
# ---------------------------------------------------------------------------

def save_message(patient_id: str, role: str, message: str) -> bool:
    """
    Logs every single message exchanged in the chat into the conversations table.

    Called from chatbot.py after every user message AND every bot response,
    so the full conversation history is saved for doctor review later.

    Parameters:
        patient_id : unique identifier for the patient session
        role       : either "user" or "assistant"
        message    : the actual text of the message

    Returns True if saved successfully, False if something went wrong.
    """
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute(
            """
            INSERT INTO conversations (patient_id, role, message)
            VALUES (%s, %s, %s)
            """,
            (patient_id, role, message)
        )

        conn.commit()
        cur.close()
        conn.close()
        return True

    except Exception as e:
        print(f"save_message error: {e}")
        return False


# ---------------------------------------------------------------------------
# 2. save_soap_note
# ---------------------------------------------------------------------------

def save_soap_note(
    patient_id: str,
    slots: dict,
    soap: dict,
    predicted_specialist: str,
    confidence_score: float
) -> int | None:
    """
    Saves the completed SOAP note and ML prediction into soap_notes table.
    Status defaults to PENDING_REVIEW automatically, matching the column default
    you set when creating the table. Doctors see this in Step 13 dashboard.

    Called from chatbot.py in Step 10, after:
      - all 4 slots are filled (Step 5)
      - SOAP note is generated (Step 6)
      - specialist is predicted (Step 8)

    Parameters:
        patient_id           : same patient_id used in save_message()
        slots                : dict with keys chief_complaint, duration,
                               severity, history
        soap                 : dict with keys subjective, objective,
                               assessment, plan
        predicted_specialist : string returned by predict_specialist()
        confidence_score     : float returned by predict_specialist()

    Returns the new row's id (soap_id) so chatbot.py can reference it later,
    or None if the insert failed.
    """
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute(
            """
            INSERT INTO soap_notes (
                patient_id,
                chief_complaint,
                duration,
                severity,
                history,
                subjective,
                objective,
                assessment,
                plan,
                predicted_specialist,
                confidence_score
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                patient_id,
                slots.get("chief_complaint"),
                slots.get("duration"),
                slots.get("severity"),
                slots.get("history"),
                soap.get("subjective"),
                soap.get("objective"),
                soap.get("assessment"),
                soap.get("plan"),
                predicted_specialist,
                confidence_score
            )
        )

        # RETURNING id gives back the auto-generated id of the new row
        soap_id = cur.fetchone()[0]

        conn.commit()
        cur.close()
        conn.close()
        return soap_id

    except Exception as e:
        print(f"save_soap_note error: {e}")
        return None


# ---------------------------------------------------------------------------
# 3. get_pending_soaps
# ---------------------------------------------------------------------------

def get_pending_soaps() -> list:
    """
    Returns all rows from soap_notes where status = PENDING_REVIEW.
    Used by the Streamlit doctor dashboard in Step 13 to show the doctor
    which cases are waiting for review.

    Returns a list of dicts, one per pending case, so Streamlit can
    pass it directly to st.dataframe() without any extra processing.
    Empty list if nothing is pending or if something went wrong.
    """
    try:
        conn = get_connection()

        # RealDictCursor returns rows as dicts instead of tuples,
        # so you get {"id": 1, "patient_id": "abc", ...} instead of (1, "abc", ...)
        # Much easier to work with in Streamlit
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        cur.execute(
            """
            SELECT
                id,
                patient_id,
                chief_complaint,
                duration,
                severity,
                history,
                subjective,
                objective,
                assessment,
                plan,
                predicted_specialist,
                confidence_score,
                status,
                created_at
            FROM soap_notes
            WHERE status = 'PENDING_REVIEW'
            ORDER BY created_at ASC
            """
        )

        rows = cur.fetchall()
        cur.close()
        conn.close()

        # Convert RealDictRow objects to plain dicts for easier handling
        return [dict(row) for row in rows]

    except Exception as e:
        print(f"get_pending_soaps error: {e}")
        return []


# ---------------------------------------------------------------------------
# 4. update_status
# ---------------------------------------------------------------------------

def update_status(soap_id: int, status: str) -> bool:
    """
    Changes a soap note's status to either APPROVED or NEEDS_MORE_INFO.
    Called from the Streamlit dashboard in Step 13 when a doctor clicks
    one of the two action buttons on a pending case.

    Parameters:
        soap_id : the id returned by save_soap_note() when the note was created
        status  : must be either "APPROVED" or "NEEDS_MORE_INFO"

    Returns True if updated successfully, False if something went wrong.
    """

    # Guard against invalid status values being passed in accidentally
    allowed = {"APPROVED", "NEEDS_MORE_INFO"}
    if status not in allowed:
        print(f"update_status error: '{status}' is not a valid status. Use APPROVED or NEEDS_MORE_INFO.")
        return False

    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute(
            """
            UPDATE soap_notes
            SET status = %s
            WHERE id = %s
            """,
            (status, soap_id)
        )

        conn.commit()
        cur.close()
        conn.close()
        return True

    except Exception as e:
        print(f"update_status error: {e}")
        return False