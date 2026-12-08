# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from dataclasses import dataclass

from src.config import Settings
from src.departments import COMPANY_DEPARTMENTS, COMPANY_DEPARTMENTS_SET
from src.proxy import create_openai_client
from src.rag import KnowledgeBaseIndexer
from src.scenario_guidance_loader import (
    DEFAULT_SCENARIO,
    SCENARIO_KEYS,
    load_scenario_guidance,
)
from src.system_prompt_loader import load_system_prompt


ALLOWED_SCENARIOS = frozenset(SCENARIO_KEYS)


@dataclass
class AssistantResult:
    category: str
    sentiment: str
    topic: str
    department: str
    confidence_score: float
    used_operator_fallback: bool
    answer: str
    rag_sources: list[str]
    from_cache: bool = False


class OnboardingAssistant:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.openai_client = create_openai_client(
            settings.openai_api_key,
            settings.socks_proxy_url,
        )
        self.system_prompt = load_system_prompt(settings)
        self.scenario_guidance = load_scenario_guidance(settings)
        self.kb_indexer = KnowledgeBaseIndexer(settings, self.openai_client)
        self.kb_indexer.rebuild_index()
        self._dialog_history: dict[int, deque[tuple[str, str]]] = defaultdict(
            lambda: deque(maxlen=max(0, settings.dialog_history_limit))
        )

    def process_employee_message(
        self,
        text: str,
        chat_id: int = 0,
        suppress_greeting: bool = False,
    ) -> AssistantResult:
        history_block = self._history_as_text(chat_id)
        classification = self._classify_message(text, history_block)
        scenario = self._normalize_scenario(classification.get("scenario"))
        sentiment = str(classification.get("sentiment", "neutral"))
        topic = str(classification.get("topic", "not determined"))
        department = self._normalize_department(classification.get("department"))
        confidence_score = self._extract_confidence_score(classification)

        if confidence_score < self.settings.confidence_threshold:
            result = AssistantResult(
                category=scenario,
                sentiment=sentiment,
                topic=topic,
                department=department,
                confidence_score=confidence_score,
                used_operator_fallback=True,
                answer=(
                    "Thank you for your question. I have forwarded your request to the relevant "
                    "specialist so that the answer is as accurate as possible. "
                    "Please wait for their reply."
                ),
                rag_sources=[],
            )
            self._remember_dialog_turn(chat_id, text, result.answer)
            return result

        answer, rag_sources = self._generate_answer(
            user_message=text,
            scenario=scenario,
            sentiment=sentiment,
            topic=topic,
            department=department,
            history_block=history_block,
            suppress_greeting=suppress_greeting,
        )
        result = AssistantResult(
            category=scenario,
            sentiment=sentiment,
            topic=topic,
            department=department,
            confidence_score=confidence_score,
            used_operator_fallback=False,
            answer=answer,
            rag_sources=rag_sources,
        )
        self._remember_dialog_turn(chat_id, text, result.answer)
        return result

    def remember_cached_dialog_turn(self, user_text: str, answer: str, chat_id: int = 0) -> None:
        self._remember_dialog_turn(chat_id, user_text, answer)

    def _classify_message(self, text: str, history_block: str) -> dict[str, object]:
        departments_list = ", ".join(COMPANY_DEPARTMENTS)
        scenarios_list = ", ".join(SCENARIO_KEYS)
        system_msg = (
            f"{self.system_prompt}\n\n"
            "Classify the employee's question. "
            "Return strict JSON with the fields: scenario, sentiment, topic, department, confidence. "
            f"scenario: exactly one of [{scenarios_list}]. "
            "procedures — onboarding paperwork, HR, policies, vacation, performance review, checklists. "
            "access — email, messenger, CRM, portal, badge, SSO, tool setup. "
            "general — schedule, culture, contacts, events, general onboarding. "
            "sentiment: short (positive/neutral/negative). "
            "topic: 2-6 words. "
            f"department: infer the department from the text — exactly one of [{departments_list}]. "
            "If the department cannot be determined from the text, use an empty string \"\". "
            "confidence: a number from 0 to 1 — how confident you are that you understood the "
            "question and can answer it from the knowledge base without involving a specialist."
        )
        response = self.openai_client.chat.completions.create(
            model=self.settings.openai_model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_msg},
                {
                    "role": "user",
                    "content": (
                        f"Recent dialog history:\n{history_block}\n\n"
                        f"Current employee question:\n{text}"
                    ),
                },
            ],
        )

        raw = response.choices[0].message.content or "{}"
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {
                "scenario": DEFAULT_SCENARIO,
                "sentiment": "neutral",
                "topic": "request",
                "department": "",
                "confidence": 0.5,
            }
        return parsed

    def _generate_answer(
        self,
        user_message: str,
        scenario: str,
        sentiment: str,
        topic: str,
        department: str,
        history_block: str,
        suppress_greeting: bool,
    ) -> tuple[str, list[str]]:
        retrieved = self.kb_indexer.search(
            query=user_message,
            department=department,
            top_k=self.settings.rag_top_k,
        )
        context_chunks = []
        rag_sources: list[str] = []
        for index, item in enumerate(retrieved, start=1):
            context_chunks.append(
                f"[Fragment {index}] Source: {item.source}\n{item.text}"
            )
            rag_sources.append(item.source)
        context_block = (
            "\n\n".join(context_chunks)
            if context_chunks
            else "No relevant fragments found in the knowledge base."
        )

        scenario_prompt = self.scenario_guidance[scenario]
        response = self.openai_client.chat.completions.create(
            model=self.settings.openai_model,
            temperature=0.3,
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"{self.system_prompt}\n\n"
                        f"{scenario_prompt}\n"
                        "Use only the knowledge base context for factual statements. "
                        "If the facts are insufficient, say so honestly and ask a clarifying question."
                        + (
                            " Do not start the answer with a greeting "
                            "(hello, hi, good morning, etc.)."
                            if suppress_greeting
                            else ""
                        )
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Recent dialog history:\n{history_block}\n\n"
                        f"Employee question: {user_message}\n"
                        f"Scenario: {scenario}\n"
                        f"Sentiment: {sentiment}\n"
                        f"Topic: {topic}\n"
                        f"Department (if identified): {department or 'not identified'}\n\n"
                        f"Knowledge base context:\n{context_block}"
                    ),
                },
            ],
        )
        return (response.choices[0].message.content or "").strip(), rag_sources

    def _history_as_text(self, chat_id: int) -> str:
        messages = self._dialog_history.get(chat_id)
        if not messages:
            return "History is empty."
        return "\n".join(f"{role}: {text}" for role, text in messages)

    def _remember_dialog_turn(self, chat_id: int, user_text: str, assistant_text: str) -> None:
        limit = max(0, self.settings.dialog_history_limit)
        if limit == 0:
            return
        if chat_id not in self._dialog_history or self._dialog_history[chat_id].maxlen != limit:
            self._dialog_history[chat_id] = deque(maxlen=limit)
        self._dialog_history[chat_id].append(("user", user_text))
        self._dialog_history[chat_id].append(("assistant", assistant_text))

    @staticmethod
    def remove_leading_greeting(text: str) -> str:
        patterns = [
            r"^\s*(hello|hi|hey|good\s+morning|good\s+afternoon|good\s+evening|greetings)\b\s*[!,.:\-]*\s*",
            r"^\s*(dear\s+(?:team|colleague|colleagues|all))\b\s*[!,.:\-]*\s*",
        ]
        cleaned = text
        for pattern in patterns:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
        return cleaned.lstrip()

    @staticmethod
    def _normalize_scenario(raw: object) -> str:
        if raw is None:
            return DEFAULT_SCENARIO
        scenario = str(raw).strip().lower()
        aliases = {
            "procedure": "procedures",
            "procedural": "procedures",
            "access": "access",
            "accesses": "access",
            "general": "general",
            "general_questions": "general",
            "general questions": "general",
        }
        if scenario in aliases:
            scenario = aliases[scenario]
        if scenario in ALLOWED_SCENARIOS:
            return scenario
        return DEFAULT_SCENARIO

    @staticmethod
    def _normalize_department(raw: object) -> str:
        if raw is None:
            return ""
        s = str(raw).strip()
        if not s:
            return ""
        if s in COMPANY_DEPARTMENTS_SET:
            return s
        lower = s.casefold()
        for department in COMPANY_DEPARTMENTS:
            if department.casefold() == lower:
                return department
        return ""

    @staticmethod
    def _extract_confidence_score(classification: dict[str, object]) -> float:
        confidence = OnboardingAssistant._to_float(classification.get("confidence"))
        if confidence <= 0:
            return 0.5
        if confidence > 1:
            return 1.0
        return confidence

    @staticmethod
    def _to_float(value: object) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
