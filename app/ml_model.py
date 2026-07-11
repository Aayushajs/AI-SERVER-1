"""
ml_model.py

Loads the trained Random Forest model and TF-IDF vectorizer once at startup,
then exposes one function: predict_specialist().

This file does NOT train anything. Training happens in Colab (Step 7).
This file only loads what Colab already saved, and uses it to make predictions
on real patient slot data coming from chatbot.py.
"""

import os
import joblib

# ---------------------------------------------------------------------------
# Load model and vectorizer ONCE, when this module is first imported.
# This matters because main.py will call predict_specialist() on every
# single chat request. Re-loading both .pkl files from disk on every
# request would be slow and pointless, since the trained model never
# changes between requests.
# ---------------------------------------------------------------------------

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "specialist_model.pkl")
VECTORIZER_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "tfidf_vectorizer.pkl")

model = joblib.load(MODEL_PATH)
vectorizer = joblib.load(VECTORIZER_PATH)


def predict_specialist(chief_complaint: str, history: str = "") -> dict:
    """
    Combines chief_complaint and history into one string, runs it through
    the same TF-IDF vectorizer used during training, then asks the Random
    Forest model to predict the specialist.

    Why combine chief_complaint + history:
    history often carries the cause of the problem ("fell while playing
    cricket"), which can point more clearly to a specialist than the
    complaint alone ("joint pain"). Combining the two gives the model
    more context to work with, the same way a doctor would read the
    full picture instead of just the first sentence.

    Parameters:
        chief_complaint: the main symptom slot, filled first in chatbot.py
        history: the history slot, filled later in chatbot.py.
                 Defaults to empty string in case it's ever called before
                 history is filled (defensive, shouldn't normally happen
                 since this only runs after all 4 slots are filled).

    Returns:
        dict with predicted_specialist and confidence_score, ready to be
        saved directly into save_soap_note() in database.py.
    """
    combined_text = f"{chief_complaint} {history}".strip()

    # transform(), NOT fit_transform(). The vectorizer already learned its
    # 2000-word vocabulary during training in Colab. Using fit_transform()
    # here would make it learn a brand new vocabulary from just this one
    # sentence, which breaks everything, since the model expects the exact
    # same word-to-number mapping it was trained on.
    vec = vectorizer.transform([combined_text])

    prediction = model.predict(vec)[0]
    probabilities = model.predict_proba(vec)[0]
    confidence = float(max(probabilities))

    return {
        "predicted_specialist": prediction,
        "confidence_score": round(confidence, 4)
    }