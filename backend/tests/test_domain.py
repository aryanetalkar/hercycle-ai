"""Tests for HerCycle topic validation."""

from app.rag.domain import is_hercycle_question


def test_menstrual_health_questions_are_allowed():
    questions = [
        "What causes PCOS?",
        "Why are my periods irregular?",
        "How can I manage menstrual cramps?",
        "What are the phases of the menstrual cycle?",
        "How should I clean the vagina?",
        "Which foods provide dietary iron?",
        "How does vitamin C affect iron absorption?",
    ]

    for question in questions:
        assert is_hercycle_question(question), question


def test_unrelated_questions_are_rejected():
    questions = [
        "Who won the IPL?",
        "How do I sort a list in Python?",
        "What is the capital of Japan?",
        "How do I bake a chocolate cake?",
        "How do I repair a bicycle?",
    ]

    for question in questions:
        assert not is_hercycle_question(question), question


def test_empty_questions_are_rejected():
    assert not is_hercycle_question("")
    assert not is_hercycle_question("   ")
    assert not is_hercycle_question(None)