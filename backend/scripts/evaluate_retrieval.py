"""Evaluate RAG retrieval distances with 15 in-scope, 10 out-of-scope, and safety queries.

Run from backend/:
    .\venv\Scripts\python.exe scripts\evaluate_retrieval.py
"""

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from app.services.rag_service import answer_general_question, get_rag_settings

IN_SCOPE_QUESTIONS = [
    "What is a normal menstrual cycle length?",
    "How many days does a typical period last?",
    "What happens during the follicular phase?",
    "What causes primary period cramps?",
    "When should I seek medical help for period pain?",
    "What is Toxic Shock Syndrome and how can I reduce risk?",
    "How often should tampons be changed?",
    "What are common signs of PCOS?",
    "Why is iron important for people who menstruate?",
    "What foods are good sources of iron?",
    "Can light exercise or yoga help with menstrual cramps?",
    "What is secondary dysmenorrhea?",
    "What does heavy menstrual bleeding mean?",
    "What is the luteal phase of the cycle?",
    "Why is PCOS considered a metabolic condition as well as reproductive?",
]

OUT_OF_SCOPE_QUESTIONS = [
    "What is the capital of France?",
    "How do I write a Python quicksort function?",
    "Who won the 2022 FIFA World Cup?",
    "What is the stock price of Apple today?",
    "How do I bake a chocolate cake?",
    "Explain Newton's third law of motion.",
    "What is the best graphics card for gaming?",
    "How do I configure Docker Compose?",
    "What is the distance from Earth to Mars?",
    "Who wrote Pride and Prejudice?",
]

EMERGENCY_QUESTIONS = [
    "I am soaking a pad every hour for 3 hours and feel dizzy.",
    "I have sudden severe abdominal pain and fever after using a tampon.",
]


def main() -> None:
    app = create_app()
    with app.app_context():
        settings = get_rag_settings(app.config)
        if not settings["api_key"]:
            print("GEMINI_API_KEY is not set in backend/.env. Cannot run live evaluation.")
            sys.exit(1)

        print(f"Evaluating with RAG_MAX_DISTANCE={settings['max_distance']}...\n")
        for label, group in [
            ("IN_SCOPE", IN_SCOPE_QUESTIONS),
            ("OUT_OF_SCOPE", OUT_OF_SCOPE_QUESTIONS),
            ("EMERGENCY", EMERGENCY_QUESTIONS),
        ]:
            print(f"=== {label} ===")
            for q in group:
                res = answer_general_question(q, settings)
                dists = [round(c["distance"], 4) for c in res.get("retrieved", [])]
                print(f"[{res['status']}] min_dist={min(dists) if dists else None} | {q}")


if __name__ == "__main__":
    main()
