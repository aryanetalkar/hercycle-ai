"""Tests for HerCycle topic validation."""

from app.rag.domain import (
    is_hercycle_question,
    is_contextual_hercycle_followup,
)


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


def test_menstrual_health_followup_is_allowed():
    history = [
        {"role": "user", "content": "What is a normal menstrual cycle?"},
        {"role": "assistant", "content": "A menstrual cycle is..."},
    ]

    assert is_contextual_hercycle_followup(
        "What symptoms can occur during it?",
        history,
    )


def test_unrelated_followup_is_rejected():
    history = [
        {"role": "user", "content": "How do I bake a chocolate cake?"},
        {"role": "assistant", "content": "You can start by mixing flour..."},
    ]

    assert not is_contextual_hercycle_followup(
        "How long does it take?",
        history,
    )


def test_followup_uses_most_recent_user_message():
    history = [
        {"role": "user", "content": "What is a normal menstrual cycle?"},
        {"role": "assistant", "content": "A menstrual cycle is..."},
        {"role": "user", "content": "How do I bake a chocolate cake?"},
        {"role": "assistant", "content": "Mix the ingredients..."},
    ]

    assert not is_contextual_hercycle_followup(
        "How long does it take?",
        history,
    )
