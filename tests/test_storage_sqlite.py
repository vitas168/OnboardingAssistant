# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.storage import SqliteTicketLogger, TicketLogRecord


def test_sqlite_logger_creates_table_and_inserts_record(tmp_path: Path) -> None:
    db_path = tmp_path / "assistant_logs.db"
    logger = SqliteTicketLogger(str(db_path))

    record = TicketLogRecord(
        telegram_user_id=12345,
        telegram_chat_id=-100777,
        telegram_message_id=99,
        user_text="How do I request vacation?",
        category="procedures",
        sentiment="neutral",
        topic="vacation",
        department="Finance",
        confidence_score=0.81,
        used_operator_fallback=False,
        assistant_answer="Instructions are in the knowledge base.",
        rag_sources=["knowledge_base/knowledge_base.csv#L2"],
        from_cache=False,
    )
    logger.log_request(record)

    with sqlite3.connect(db_path) as connection:
        cursor = connection.execute(
            """
            SELECT category, sentiment, department, confidence_score, used_operator_fallback, rag_sources, from_cache
            FROM employee_requests_log
            """
        )
        row = cursor.fetchone()

    assert row is not None
    assert row[0] == "procedures"
    assert row[1] == "neutral"
    assert row[2] == "Finance"
    assert row[3] == 0.81
    assert row[4] == 0
    assert json.loads(row[5]) == ["knowledge_base/knowledge_base.csv#L2"]
    assert row[6] == 0
