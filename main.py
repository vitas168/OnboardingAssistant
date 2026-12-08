# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import asyncio
import logging
from datetime import date

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from src.assistant import AssistantResult, OnboardingAssistant
from src.config import Settings, load_settings
from src.knowledge_base_sync import sync_knowledge_base_csv
from src.proxy import build_telegram_request
from src.response_cache import ResponseCache
from src.storage import SqliteTicketLogger, TicketLogRecord


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def _client_key(update: Update) -> str:
    if update.effective_user is not None:
        return f"user:{update.effective_user.id}"
    if update.effective_chat is not None:
        return f"chat:{update.effective_chat.id}"
    return "unknown"


def _is_repeat_client_today(context: ContextTypes.DEFAULT_TYPE, client_key: str) -> bool:
    today = date.today().isoformat()
    state: dict[str, str] = context.application.bot_data.setdefault(
        "last_client_request_day",
        {},
    )
    is_repeat = state.get(client_key) == today
    state[client_key] = today
    return is_repeat


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _ = context
    if update.message is None:
        return
    await update.message.reply_text(
        "Hello! I am an onboarding assistant for our company. "
        "Ask me about documents, schedules, work tools, or your probation period — "
        "I will do my best to help."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None or not update.message.text:
        return

    assistant: OnboardingAssistant = context.application.bot_data["assistant"]
    settings: Settings = context.application.bot_data["settings"]
    ticket_logger: SqliteTicketLogger = context.application.bot_data["ticket_logger"]
    response_cache: ResponseCache = context.application.bot_data["response_cache"]
    incoming_text = update.message.text
    chat_id = update.effective_chat.id if update.effective_chat else 0
    is_repeat_today = _is_repeat_client_today(context, _client_key(update))

    cached_answer = response_cache.get_answer(incoming_text)
    if cached_answer is not None:
        result = AssistantResult(
            category="cache",
            sentiment="—",
            topic="answer from cache",
            department="",
            confidence_score=1.0,
            used_operator_fallback=False,
            answer=cached_answer,
            rag_sources=[],
            from_cache=True,
        )
        if is_repeat_today:
            result.answer = assistant.remove_leading_greeting(result.answer)
        assistant.remember_cached_dialog_turn(incoming_text, result.answer, chat_id)
    else:
        result = await asyncio.to_thread(
            assistant.process_employee_message,
            incoming_text,
            chat_id,
            is_repeat_today,
        )
        if is_repeat_today:
            result.answer = assistant.remove_leading_greeting(result.answer)
        if not result.used_operator_fallback:
            response_cache.set_answer(incoming_text, result.answer)

    await update.message.reply_text(result.answer)

    try:
        await asyncio.to_thread(
            ticket_logger.log_request,
            TicketLogRecord(
                telegram_user_id=update.effective_user.id if update.effective_user else None,
                telegram_chat_id=update.effective_chat.id if update.effective_chat else 0,
                telegram_message_id=update.message.message_id,
                user_text=incoming_text,
                category=result.category,
                sentiment=result.sentiment,
                topic=result.topic,
                department=result.department,
                confidence_score=result.confidence_score,
                used_operator_fallback=result.used_operator_fallback,
                assistant_answer=result.answer,
                rag_sources=result.rag_sources,
                from_cache=result.from_cache,
            ),
        )
    except Exception:
        logger.exception("Failed to persist request into SQLite.")

    if result.used_operator_fallback:
        await notify_admin_about_escalation(update, context, result, settings)


async def notify_admin_about_escalation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    result: AssistantResult,
    settings: Settings,
) -> None:
    if update.message is None:
        return

    alert_text = (
        "New employee question escalation\n\n"
        f"Chat ID: {update.effective_chat.id if update.effective_chat else 'unknown'}\n"
        f"User ID: {update.effective_user.id if update.effective_user else 'unknown'}\n"
        f"Scenario: {result.category}\n"
        f"Department: {result.department or '—'}\n"
        f"Topic: {result.topic}\n"
        f"Sentiment: {result.sentiment}\n"
        f"Classification confidence: {result.confidence_score:.2f}\n\n"
        f"Employee question:\n{update.message.text}"
    )
    try:
        await context.bot.send_message(chat_id=settings.admin_alert_chat_id, text=alert_text)
    except Exception:
        logger.exception("Failed to send escalation notification to admin chat.")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unhandled exception while processing update.", exc_info=context.error)
    if isinstance(update, Update) and update.message is not None:
        await update.message.reply_text(
            "An error occurred while processing your question. Please try again."
        )


def build_application() -> Application:
    settings = load_settings()
    sync_knowledge_base_csv(settings)
    assistant = OnboardingAssistant(settings)
    ticket_logger = SqliteTicketLogger(settings.sqlite_db_path)
    response_cache = ResponseCache(settings.cache_json_path)
    response_cache.clear_on_startup()

    builder = ApplicationBuilder().token(settings.telegram_bot_token)
    telegram_request = build_telegram_request(settings.socks_proxy_url)
    if telegram_request is not None:
        builder = builder.request(telegram_request)
    app = builder.build()
    app.bot_data["assistant"] = assistant
    app.bot_data["ticket_logger"] = ticket_logger
    app.bot_data["response_cache"] = response_cache
    app.bot_data["settings"] = settings
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)
    return app


def main() -> None:
    app = build_application()
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
