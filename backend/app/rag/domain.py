"""Conservative topic validation for the HerCycle menstrual health assistant."""

import re


# Topics supported by the HerCycle medical knowledge base.
DOMAIN_PATTERNS = [
    # Menstruation and menstrual cycles
    r"\b(periods?|menstruation|menstrual|menarche|amenorrhea|amenorrhoea)\b",
    r"\b(oligomenorrhea|dysmenorrhea|dysmenorrhoea|metrorrhagia)\b",
    r"\b(missed period|irregular period|menstrual cycle|cycle length)\b",

    # Reproductive and hormonal health
    r"\b(pcos|polycystic ovary|endometriosis|adenomyosis|fibroids?)\b",
    r"\b(ovulation|ovarian|uterine|uterus|endometrium|endometrial)\b",
    r"\b(estrogen|oestrogen|progesterone|prolactin|hormonal imbalance)\b",
    r"\b(thyroid|hypothyroidism|hyperthyroidism|hormones)\b",
    r"\b(pregnan(t|cy)|fertility|reproductive health|contraception)\b",
    r"\b(vulva|vagina|vaginal)\b",

    # Menstrual symptoms and care
    r"\b(cramps?|pelvic pain|menstrual pain|heavy bleeding)\b",
    r"\b(pms|pmdd|premenstrual|spotting|vaginal bleeding)\b",
    r"\b(pads?|tampons?|menstrual cups?|period underwear)\b",
    r"\b(menstrual hygiene|period hygiene|vaginal hygiene)\b",

    # Nutrition, exercise and mental wellness related to cycles
    r"\b(iron deficiency|anemia|anaemia|menstrual nutrition)\b",
    r"\b(dietary iron|iron absorption|iron-rich foods?|heme iron|non-heme iron|vitamin c)\b",
    r"\b(stress|anxiety|depression|mental wellness)\b",
    r"\b(exercise|yoga|weight loss|weight gain|caloric deficit)\b",
    r"\b(puberty|adolescent health|menstrual health)\b",
]

DOMAIN_REGEX = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in DOMAIN_PATTERNS
]

# Common menstrual-health question phrases.
DOMAIN_PHRASES = [
    "my cycle",
    "my period",
    "my periods",
    "normal cycle",
    "during menstruation",
    "before my period",
    "after my period",
    "period symptoms",
    "menstrual symptoms",
    "reproductive wellness",
]

# Follow-up questions that refer to something discussed previously.
FOLLOWUP_PATTERNS = [
    r"\b(it|its|this|that|these|those|they|them|their)\b",
    r"\b(what about|how about|and what|and how)\b",
]

FOLLOWUP_REGEX = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in FOLLOWUP_PATTERNS
]


def is_hercycle_question(question: str) -> bool:
    """Return True when a question appears related to HerCycle's domain."""

    text = (question or "").strip()

    if not text:
        return False

    if any(pattern.search(text) for pattern in DOMAIN_REGEX):
        return True

    lower_text = text.lower()

    if any(phrase in lower_text for phrase in DOMAIN_PHRASES):
        return True

    return False


def is_contextual_hercycle_followup(
    question: str,
    chat_history: list[dict] | None = None,
) -> bool:
    """
    Recognize a short follow-up when the immediately preceding user
    message was a HerCycle-domain question.
    """

    text = (question or "").strip()

    if not text or not chat_history:
        return False

    # Only treat clear references as contextual follow-ups.
    if not any(pattern.search(text) for pattern in FOLLOWUP_REGEX):
        return False

    # Find the most recent user message.
    previous_user_question = None

    for message in reversed(chat_history):
        if not isinstance(message, dict):
            continue

        if message.get("role") == "user":
            previous_user_question = message.get("content", "")
            break

    if not previous_user_question:
        return False

    # The previous user message must explicitly belong to HerCycle's domain.
    return is_hercycle_question(previous_user_question)
