# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

from types import MethodType, SimpleNamespace

from src.assistant import OnboardingAssistant


def _build_assistant_for_tests(confidence_threshold: float = 0.65) -> OnboardingAssistant:
    assistant = OnboardingAssistant.__new__(OnboardingAssistant)
    assistant.settings = SimpleNamespace(
        confidence_threshold=confidence_threshold,
        dialog_history_limit=7,
    )
    assistant.scenario_guidance = {
        "procedures": "procedures scenario",
        "access": "access scenario",
        "general": "general scenario",
    }
    return assistant


def test_process_employee_message_with_high_confidence_uses_generated_answer() -> None:
    assistant = _build_assistant_for_tests(confidence_threshold=0.65)

    def fake_classify_message(
        _self: OnboardingAssistant,
        _text: str,
        _history_block: str,
    ) -> dict[str, object]:
        return {
            "scenario": "access",
            "sentiment": "neutral",
            "topic": "email setup",
            "department": "Marketing",
            "confidence": 0.92,
        }

    def fake_generate_answer(
        _self: OnboardingAssistant,
        user_message: str,
        scenario: str,
        sentiment: str,
        topic: str,
        department: str,
        history_block: str,
        suppress_greeting: bool,
    ) -> tuple[str, list[str]]:
        assert user_message == "How do I set up email?"
        assert scenario == "access"
        assert sentiment == "neutral"
        assert topic == "email setup"
        assert department == "Marketing"
        assert history_block == "History is empty."
        assert suppress_greeting is False
        return "Email setup instructions.", ["knowledge_base/knowledge_base.csv#L6"]

    assistant._dialog_history = {}
    assistant._classify_message = MethodType(fake_classify_message, assistant)  # type: ignore[method-assign]
    assistant._generate_answer = MethodType(fake_generate_answer, assistant)  # type: ignore[method-assign]

    result = assistant.process_employee_message("How do I set up email?")

    assert result.category == "access"
    assert result.department == "Marketing"
    assert result.used_operator_fallback is False
    assert result.confidence_score == 0.92
    assert result.answer == "Email setup instructions."
    assert result.rag_sources == ["knowledge_base/knowledge_base.csv#L6"]
    assert result.from_cache is False
    assert len(assistant._dialog_history[0]) == 2


def test_process_employee_message_with_low_confidence_fallbacks_to_specialist() -> None:
    assistant = _build_assistant_for_tests(confidence_threshold=0.70)

    def fake_classify_message(
        _self: OnboardingAssistant,
        _text: str,
        _history_block: str,
    ) -> dict[str, object]:
        return {
            "scenario": "procedures",
            "sentiment": "neutral",
            "topic": "HR question",
            "department": "",
            "confidence": 0.42,
        }

    assistant._dialog_history = {}
    assistant._classify_message = MethodType(fake_classify_message, assistant)  # type: ignore[method-assign]

    result = assistant.process_employee_message("How do I reschedule my vacation?")

    assert result.category == "procedures"
    assert result.department == ""
    assert result.used_operator_fallback is True
    assert result.confidence_score == 0.42
    assert "forwarded your request to the relevant specialist" in result.answer
    assert result.rag_sources == []
    assert result.from_cache is False
    assert len(assistant._dialog_history[0]) == 2


def test_dialog_history_is_limited_and_configurable() -> None:
    assistant = _build_assistant_for_tests(confidence_threshold=0.65)
    assistant.settings.dialog_history_limit = 4
    assistant._dialog_history = {}

    assistant.remember_cached_dialog_turn("u1", "a1")
    assistant.remember_cached_dialog_turn("u2", "a2")
    assistant.remember_cached_dialog_turn("u3", "a3")

    history = list(assistant._dialog_history[0])
    assert history == [("user", "u2"), ("assistant", "a2"), ("user", "u3"), ("assistant", "a3")]


def test_remove_leading_greeting_trims_common_greetings() -> None:
    text = "Hello! I can help with your question."
    assert OnboardingAssistant.remove_leading_greeting(text) == "I can help with your question."


def test_normalize_department_accepts_canonical_and_case_insensitive() -> None:
    assert OnboardingAssistant._normalize_department("Production") == "Production"
    assert OnboardingAssistant._normalize_department("marketing") == "Marketing"
    assert OnboardingAssistant._normalize_department("") == ""
    assert OnboardingAssistant._normalize_department(None) == ""
    assert OnboardingAssistant._normalize_department("unknown") == ""


def test_normalize_scenario_accepts_canonical_and_aliases() -> None:
    assert OnboardingAssistant._normalize_scenario("procedures") == "procedures"
    assert OnboardingAssistant._normalize_scenario("access") == "access"
    assert OnboardingAssistant._normalize_scenario("general") == "general"
    assert OnboardingAssistant._normalize_scenario("general_questions") == "general"
    assert OnboardingAssistant._normalize_scenario("unknown") == "general"
    assert OnboardingAssistant._normalize_scenario(None) == "general"


def test_extract_confidence_uses_classification_value() -> None:
    classification: dict[str, object] = {"confidence": 0.80}
    value = OnboardingAssistant._extract_confidence_score(classification)
    assert value == 0.80
