# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

LOG_TABLE = "employee_requests_log"
_LEGACY_LOG_TABLE = "customer_requests_log"


@dataclass
class TicketLogRecord:
    telegram_user_id: int | None
    telegram_chat_id: int
    telegram_message_id: int | None
    user_text: str
    category: str
    sentiment: str
    topic: str
    department: str
    confidence_score: float
    used_operator_fallback: bool
    assistant_answer: str
    rag_sources: list[str]
    from_cache: bool = False


class SqliteTicketLogger:
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._migrate_legacy_log_table_name()
        self._ensure_table()
        self._ensure_from_cache_column()
        self._ensure_department_column()

    def _migrate_legacy_log_table_name(self) -> None:
        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?, ?)",
                (_LEGACY_LOG_TABLE, LOG_TABLE),
            )
            names = {row[0] for row in cursor.fetchall()}
            if _LEGACY_LOG_TABLE in names and LOG_TABLE not in names:
                connection.execute(
                    f"ALTER TABLE {_LEGACY_LOG_TABLE} RENAME TO {LOG_TABLE}"
                )
            connection.commit()

    def _ensure_table(self) -> None:
        query = f"""
        CREATE TABLE IF NOT EXISTS {LOG_TABLE} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            telegram_user_id INTEGER,
            telegram_chat_id INTEGER NOT NULL,
            telegram_message_id INTEGER,
            user_text TEXT NOT NULL,
            category TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            topic TEXT NOT NULL,
            department TEXT NOT NULL DEFAULT '',
            confidence_score REAL NOT NULL,
            used_operator_fallback INTEGER NOT NULL,
            assistant_answer TEXT NOT NULL,
            rag_sources TEXT NOT NULL,
            from_cache INTEGER NOT NULL DEFAULT 0
        );
        """
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(query)
            connection.commit()

    def _ensure_from_cache_column(self) -> None:
        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(f"PRAGMA table_info({LOG_TABLE})")
            columns = {row[1] for row in cursor.fetchall()}
            if "from_cache" not in columns:
                connection.execute(
                    f"ALTER TABLE {LOG_TABLE} ADD COLUMN from_cache INTEGER NOT NULL DEFAULT 0"
                )
            connection.commit()

    def _ensure_department_column(self) -> None:
        with sqlite3.connect(self.db_path) as connection:
            cursor = connection.execute(f"PRAGMA table_info({LOG_TABLE})")
            columns = {row[1] for row in cursor.fetchall()}
            if "department" not in columns:
                connection.execute(
                    f"ALTER TABLE {LOG_TABLE} ADD COLUMN department TEXT NOT NULL DEFAULT ''"
                )
            connection.commit()

    def log_request(self, record: TicketLogRecord) -> None:
        query = f"""
        INSERT INTO {LOG_TABLE} (
            created_at,
            telegram_user_id,
            telegram_chat_id,
            telegram_message_id,
            user_text,
            category,
            sentiment,
            topic,
            department,
            confidence_score,
            used_operator_fallback,
            assistant_answer,
            rag_sources,
            from_cache
        ) VALUES (
            :created_at,
            :telegram_user_id,
            :telegram_chat_id,
            :telegram_message_id,
            :user_text,
            :category,
            :sentiment,
            :topic,
            :department,
            :confidence_score,
            :used_operator_fallback,
            :assistant_answer,
            :rag_sources,
            :from_cache
        );
        """

        payload = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "telegram_user_id": record.telegram_user_id,
            "telegram_chat_id": record.telegram_chat_id,
            "telegram_message_id": record.telegram_message_id,
            "user_text": record.user_text,
            "category": record.category,
            "sentiment": record.sentiment,
            "topic": record.topic,
            "department": record.department or "",
            "confidence_score": record.confidence_score,
            "used_operator_fallback": int(record.used_operator_fallback),
            "assistant_answer": record.assistant_answer,
            "rag_sources": json.dumps(record.rag_sources, ensure_ascii=False),
            "from_cache": int(record.from_cache),
        }

        with sqlite3.connect(self.db_path) as connection:
            connection.execute(query, payload)
            connection.commit()
