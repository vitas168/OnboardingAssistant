# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import main as app_main
from src.assistant import AssistantResult


def test_handle_message_high_confidence_logs_without_admin_notification(monkeypatch) -> None:
    async def fake_to_thread(func, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(app_main.asyncio, "to_thread", fake_to_thread)

    assistant = MagicMock()
    assistant.process_employee_message.return_value = AssistantResult(
        category="general",
        sentiment="neutral",
        topic="work schedule",
        department="Production",
        confidence_score=0.93,
        used_operator_fallback=False,
        answer="The shift schedule is available in your personal account.",
        rag_sources=["knowledge_base/knowledge_base.csv#L1"],
    )

    ticket_logger = MagicMock()
    response_cache = MagicMock()
    response_cache.get_answer.return_value = None
    bot = SimpleNamespace(send_message=AsyncMock())

    message = SimpleNamespace(
        text="Where can I see the shift schedule?",
        message_id=78,
        reply_text=AsyncMock(),
    )
    update = SimpleNamespace(
        message=message,
        effective_user=SimpleNamespace(id=1002),
        effective_chat=SimpleNamespace(id=-100998),
    )
    settings = SimpleNamespace(admin_alert_chat_id=-1001234567890)
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "assistant": assistant,
                "settings": settings,
                "ticket_logger": ticket_logger,
                "response_cache": response_cache,
            }
        ),
        bot=bot,
    )

    asyncio.run(app_main.handle_message(update, context))

    assistant.process_employee_message.assert_called_once_with(
        "Where can I see the shift schedule?",
        -100998,
        False,
    )
    message.reply_text.assert_awaited_once_with(
        "The shift schedule is available in your personal account."
    )
    ticket_logger.log_request.assert_called_once()
    response_cache.set_answer.assert_called_once_with(
        "Where can I see the shift schedule?",
        "The shift schedule is available in your personal account.",
    )
    bot.send_message.assert_not_awaited()

    logged_record = ticket_logger.log_request.call_args.args[0]
    assert logged_record.category == "general"
    assert logged_record.department == "Production"
    assert logged_record.from_cache is False
    assert logged_record.telegram_chat_id == -100998
    assert logged_record.telegram_user_id == 1002


def test_handle_message_cache_hit_skips_assistant_and_logs_from_cache(monkeypatch) -> None:
    async def fake_to_thread(func, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(app_main.asyncio, "to_thread", fake_to_thread)

    assistant = MagicMock()
    ticket_logger = MagicMock()
    response_cache = MagicMock()
    response_cache.get_answer.return_value = "Cached answer"
    bot = SimpleNamespace(send_message=AsyncMock())

    message = SimpleNamespace(
        text="Repeated question",
        message_id=79,
        reply_text=AsyncMock(),
    )
    update = SimpleNamespace(
        message=message,
        effective_user=SimpleNamespace(id=1003),
        effective_chat=SimpleNamespace(id=-100997),
    )
    settings = SimpleNamespace(admin_alert_chat_id=-1001234567890)
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "assistant": assistant,
                "settings": settings,
                "ticket_logger": ticket_logger,
                "response_cache": response_cache,
            }
        ),
        bot=bot,
    )

    asyncio.run(app_main.handle_message(update, context))

    message.reply_text.assert_awaited_once_with("Cached answer")
    assistant.process_employee_message.assert_not_called()
    assistant.remember_cached_dialog_turn.assert_called_once_with(
        "Repeated question",
        "Cached answer",
        -100997,
    )
    response_cache.set_answer.assert_not_called()
    ticket_logger.log_request.assert_called_once()
    logged_record = ticket_logger.log_request.call_args.args[0]
    assert logged_record.from_cache is True
    assert logged_record.category == "cache"
    assert logged_record.assistant_answer == "Cached answer"
    assert logged_record.used_operator_fallback is False
    bot.send_message.assert_not_awaited()


def test_handle_message_operator_fallback_escalates_to_admin_and_skips_cache(monkeypatch) -> None:
    async def fake_to_thread(func, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(app_main.asyncio, "to_thread", fake_to_thread)

    assistant = MagicMock()
    assistant.process_employee_message.return_value = AssistantResult(
        category="procedures",
        sentiment="neutral",
        topic="unclear request",
        department="",
        confidence_score=0.40,
        used_operator_fallback=True,
        answer="Forwarded to a specialist.",
        rag_sources=[],
    )

    ticket_logger = MagicMock()
    response_cache = MagicMock()
    response_cache.get_answer.return_value = None
    bot = SimpleNamespace(send_message=AsyncMock())

    message = SimpleNamespace(
        text="???",
        message_id=80,
        reply_text=AsyncMock(),
    )
    update = SimpleNamespace(
        message=message,
        effective_user=SimpleNamespace(id=1004),
        effective_chat=SimpleNamespace(id=-100996),
    )
    settings = SimpleNamespace(admin_alert_chat_id=-1001234567890)
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "assistant": assistant,
                "settings": settings,
                "ticket_logger": ticket_logger,
                "response_cache": response_cache,
            }
        ),
        bot=bot,
    )

    asyncio.run(app_main.handle_message(update, context))

    assistant.process_employee_message.assert_called_once_with("???", -100996, False)
    message.reply_text.assert_awaited_once_with("Forwarded to a specialist.")
    response_cache.set_answer.assert_not_called()
    bot.send_message.assert_awaited_once()
    send_call = bot.send_message.await_args
    assert send_call.kwargs["chat_id"] == -1001234567890
    assert "New employee question escalation" in send_call.kwargs["text"]
    assert "???" in send_call.kwargs["text"]


def test_handle_message_repeat_same_day_suppresses_greeting(monkeypatch) -> None:
    async def fake_to_thread(func, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(app_main.asyncio, "to_thread", fake_to_thread)

    assistant = MagicMock()
    assistant.process_employee_message.return_value = AssistantResult(
        category="general",
        sentiment="neutral",
        topic="status",
        department="",
        confidence_score=0.9,
        used_operator_fallback=False,
        answer="Hello! Your request is on its way.",
        rag_sources=[],
    )
    assistant.remove_leading_greeting.side_effect = (
        lambda text: text.replace("Hello! ", "", 1)
    )

    ticket_logger = MagicMock()
    response_cache = MagicMock()
    response_cache.get_answer.return_value = None
    bot = SimpleNamespace(send_message=AsyncMock())
    settings = SimpleNamespace(admin_alert_chat_id=-1001234567890)

    message = SimpleNamespace(text="First question", message_id=81, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message,
        effective_user=SimpleNamespace(id=1005),
        effective_chat=SimpleNamespace(id=-100995),
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "assistant": assistant,
                "settings": settings,
                "ticket_logger": ticket_logger,
                "response_cache": response_cache,
            }
        ),
        bot=bot,
    )

    asyncio.run(app_main.handle_message(update, context))
    message.text = "Second question"
    asyncio.run(app_main.handle_message(update, context))

    assert assistant.process_employee_message.call_args_list[0].args == (
        "First question",
        -100995,
        False,
    )
    assert assistant.process_employee_message.call_args_list[1].args == (
        "Second question",
        -100995,
        True,
    )
    assert assistant.remove_leading_greeting.call_count == 1
