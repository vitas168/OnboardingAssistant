# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
from unittest.mock import patch

from src.scenario_guidance_loader import load_scenario_guidance


def _minimal_scenario_dict() -> dict[str, str]:
    return {
        "procedures": "procedures text",
        "access": "access text",
        "general": "general text",
    }


def _make_settings(tmp_path, **overrides: object):
    from src.config import Settings

    local = tmp_path / "scenario_guidance.json"
    fake_json = tmp_path / "sa.json"
    fake_json.write_text("{}", encoding="utf-8")

    defaults = {
        "openai_api_key": "k",
        "openai_model": "m",
        "openai_embedding_model": "e",
        "telegram_bot_token": "t",
        "admin_alert_chat_id": 1,
        "sqlite_db_path": str(tmp_path / "db.db"),
        "cache_json_path": str(tmp_path / "cache.json"),
        "knowledge_base_csv_path": str(tmp_path / "kb.csv"),
        "google_sheets_knowledge_base_spreadsheet_id": "",
        "system_prompt_path": str(tmp_path / "system_prompt.txt"),
        "scenario_guidance_path": str(local),
        "google_docs_system_prompt_document_id": "",
        "google_docs_scenario_document_id": "",
        "google_service_account_json": str(fake_json),
        "chroma_path": str(tmp_path / "chroma"),
        "chroma_collection": "c",
        "rag_top_k": 4,
        "confidence_threshold": 0.5,
        "dialog_history_limit": 7,
        "socks_proxy_url": "",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_load_scenario_guidance_local_only(tmp_path) -> None:
    local = tmp_path / "scenario_guidance.json"
    data = _minimal_scenario_dict()
    local.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    settings = _make_settings(tmp_path, scenario_guidance_path=str(local))
    assert load_scenario_guidance(settings) == data


def test_load_scenario_guidance_from_google_writes_local_file(tmp_path) -> None:
    local = tmp_path / "scenario_guidance.json"
    local.write_text("{}", encoding="utf-8")

    doc_body = """```json
{
  "procedures": "from docs procedures",
  "access": "from docs access",
  "general": "from docs general"
}
```"""
    settings = _make_settings(
        tmp_path,
        scenario_guidance_path=str(local),
        google_docs_scenario_document_id="doc-scenario-123",
    )

    with patch(
        "src.scenario_guidance_loader.fetch_google_doc_plain_text",
        return_value=(doc_body, "Scenarios doc"),
    ):
        result = load_scenario_guidance(settings)

    expected = {
        "procedures": "from docs procedures",
        "access": "from docs access",
        "general": "from docs general",
    }
    assert result == expected
    assert json.loads(local.read_text(encoding="utf-8")) == expected


def test_load_scenario_guidance_google_error_falls_back_to_local(tmp_path) -> None:
    local = tmp_path / "scenario_guidance.json"
    data = _minimal_scenario_dict()
    local.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    settings = _make_settings(
        tmp_path,
        scenario_guidance_path=str(local),
        google_docs_scenario_document_id="doc-scenario-123",
    )

    with patch(
        "src.scenario_guidance_loader.fetch_google_doc_plain_text",
        side_effect=OSError("network"),
    ):
        assert load_scenario_guidance(settings) == data
