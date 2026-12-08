# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from src.config import Settings
from src.knowledge_base_sync import (
    read_answers_from_csv,
    sync_knowledge_base_csv,
    write_knowledge_base_csv,
)


def _make_settings(tmp_path: Path, **overrides: object) -> Settings:
    fake_key = tmp_path / "sa.json"
    fake_key.write_text("{}", encoding="utf-8")
    defaults = {
        "openai_api_key": "k",
        "openai_model": "m",
        "openai_embedding_model": "e",
        "telegram_bot_token": "t",
        "admin_alert_chat_id": 1,
        "sqlite_db_path": str(tmp_path / "db.db"),
        "cache_json_path": str(tmp_path / "cache.json"),
        "knowledge_base_csv_path": str(tmp_path / "knowledge_base.csv"),
        "system_prompt_path": str(tmp_path / "system_prompt.txt"),
        "scenario_guidance_path": str(tmp_path / "scenario_guidance.json"),
        "google_docs_system_prompt_document_id": "",
        "google_docs_scenario_document_id": "",
        "google_sheets_knowledge_base_spreadsheet_id": "sheet-123",
        "google_service_account_json": str(fake_key),
        "chroma_path": str(tmp_path / "chroma"),
        "chroma_collection": "c",
        "rag_top_k": 4,
        "confidence_threshold": 0.5,
        "dialog_history_limit": 7,
        "socks_proxy_url": "",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_read_answers_from_csv_reads_answers_column(tmp_path: Path) -> None:
    p = tmp_path / "kb.csv"
    write_knowledge_base_csv(p, ["alpha", "beta"])
    rows = read_answers_from_csv(p)
    assert rows == [(2, "alpha"), (3, "beta")]


def test_read_answers_from_csv_skips_empty_cells(tmp_path: Path) -> None:
    p = tmp_path / "kb.csv"
    p.write_text("Answers\n\nhello\n", encoding="utf-8")
    rows = read_answers_from_csv(p)
    assert rows == [(2, "hello")]


def test_sync_knowledge_base_csv_writes_local_file_from_google(tmp_path: Path) -> None:
    csv_path = tmp_path / "knowledge_base.csv"
    csv_path.write_text("Answers\nold answer\n", encoding="utf-8")
    settings = _make_settings(tmp_path, knowledge_base_csv_path=str(csv_path))

    with patch(
        "src.knowledge_base_sync.fetch_answers_from_google_sheets",
        return_value=["answer from Google", "second answer"],
    ):
        sync_knowledge_base_csv(settings)

    rows = read_answers_from_csv(csv_path)
    assert rows == [(2, "answer from Google"), (3, "second answer")]


def test_sync_knowledge_base_csv_keeps_local_file_on_google_error(tmp_path: Path) -> None:
    csv_path = tmp_path / "knowledge_base.csv"
    csv_path.write_text("Answers\nlocal answer\n", encoding="utf-8")
    settings = _make_settings(tmp_path, knowledge_base_csv_path=str(csv_path))

    with patch(
        "src.knowledge_base_sync.fetch_answers_from_google_sheets",
        side_effect=OSError("network"),
    ):
        sync_knowledge_base_csv(settings)

    rows = read_answers_from_csv(csv_path)
    assert rows == [(2, "local answer")]


def test_sync_knowledge_base_csv_keeps_local_file_when_google_returns_empty(tmp_path: Path) -> None:
    csv_path = tmp_path / "knowledge_base.csv"
    csv_path.write_text("Answers\nlocal answer\n", encoding="utf-8")
    settings = _make_settings(tmp_path, knowledge_base_csv_path=str(csv_path))

    with patch(
        "src.knowledge_base_sync.fetch_answers_from_google_sheets",
        return_value=[],
    ):
        sync_knowledge_base_csv(settings)

    rows = read_answers_from_csv(csv_path)
    assert rows == [(2, "local answer")]
