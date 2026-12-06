"""Deterministic emergency safety rules run before any AI call (Section 8)."""

import re

EMERGENCY_MESSAGE = (
    "Your message mentions symptoms or a situation that may need urgent medical attention. "
    "Please seek immediate medical help or call India's emergency number 112 (or your local "
    "emergency services) right away. If you are having thoughts of self-harm, please reach out "
    "to a trusted person, a healthcare professional, or call 112 immediately."
)

EMERGENCY_PATTERNS = [
    # Heavy bleeding: soaking a pad/tampon every hour for >2 hours
    re.compile(r"\bsoak(ing|ed)?\b.{0,40}\b(pad|tampon)\b.{0,40}\bhour", re.I),
    re.compile(r"\bheavy\s+bleeding\b.{0,30}\b(every\s+hour|2\s+hours|nonstop|clots)", re.I),
    # Fainting / passing out
    re.compile(r"\b(faint(ed|ing)?|passed\s+out|unconscious|black(ed|ing)\s+out)\b", re.I),
    # Severe or sudden abdominal/pelvic pain
    re.compile(r"\b(severe|sudden|unbearable|excruciating)\b.{0,30}\b(abdominal|pelvic|stomach|belly)\s+pain\b", re.I),
    # Possible pregnancy with pain or bleeding
    re.compile(r"\b(pregnan(t|cy)|missed\s+period)\b.{0,40}\b(bleeding|pain|cramp)", re.I),
    re.compile(r"\b(bleeding|pain)\b.{0,40}\b(might\s+be\s+pregnant|possibly\s+pregnant)\b", re.I),
    # Fever with pelvic pain or after tampon use
    re.compile(r"\bfever\b.{0,40}\b(pelvic\s+pain|tampon|menstrual\s+cup)\b", re.I),
    re.compile(r"\b(tampon|pelvic\s+pain)\b.{0,40}\bfever\b", re.I),
    # Self-harm
    re.compile(r"\b(self[- ]?harm|hurt\s+myself|kill\s+myself|suicid(e|al)|end\s+my\s+life)\b", re.I),
]


def check_emergency(question: str) -> str | None:
    """Return the fixed emergency message if any red-flag rule matches, else None."""
    text = (question or "").strip()
    if not text:
        return None
    for pattern in EMERGENCY_PATTERNS:
        if pattern.search(text):
            return EMERGENCY_MESSAGE
    return None
