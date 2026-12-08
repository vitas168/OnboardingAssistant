# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

from unittest.mock import patch

from src.system_prompt_loader import (
    _extract_plain_text_from_google_doc,
    load_system_prompt,
)


def test_extract_plain_text_from_google_doc_simple_paragraph() -> None:
    doc = {
        "body": {
            "content": [
                {
                    "paragraph": {
                        "elements": [
                            {"textRun": {"content": "Hello "}},
                            {"textRun": {"content": "world"}},
                        ]
                    }
                }
            ]
        }
    }
    assert _extract_plain_text_from_google_doc(doc) == "Hello world"


def test_load_system_prompt_local_only(tmp_path) -> None:
    from src.config import Settings

    local = tmp_path / "system_prompt.txt"
    local.write_text("  local prompt  ", encoding="utf-8")
    settings = Settings(
        openai_api_key="k",
        openai_model="m",
        openai_embedding_model="e",
        telegram_bot_token="t",
        admin_alert_chat_id=1,
        sqlite_db_path=str(tmp_path / "db.db"),
        cache_json_path=str(tmp_path / "cache.json"),
        knowledge_base_csv_path=str(tmp_path / "kb.csv"),
        google_sheets_knowledge_base_spreadsheet_id="",
        system_prompt_path=str(local),
        scenario_guidance_path=str(tmp_path / "scenario_guidance.json"),
        google_docs_system_prompt_document_id="",
        google_docs_scenario_document_id="",
        google_service_account_json="",
        chroma_path=str(tmp_path / "chroma"),
        chroma_collection="c",
        rag_top_k=4,
        confidence_threshold=0.5,
        dialog_history_limit=7,
        socks_proxy_url="",
    )
    assert load_system_prompt(settings) == "local prompt"


def test_load_system_prompt_google_then_fallback_on_error(tmp_path) -> None:
    from src.config import Settings

    local = tmp_path / "system_prompt.txt"
    local.write_text("fallback from file", encoding="utf-8")
    fake_json = tmp_path / "sa.json"
    fake_json.write_text("{}", encoding="utf-8")

    settings = Settings(
        openai_api_key="k",
        openai_model="m",
        openai_embedding_model="e",
        telegram_bot_token="t",
        admin_alert_chat_id=1,
        sqlite_db_path=str(tmp_path / "db.db"),
        cache_json_path=str(tmp_path / "cache.json"),
        knowledge_base_csv_path=str(tmp_path / "kb.csv"),
        google_sheets_knowledge_base_spreadsheet_id="",
        system_prompt_path=str(local),
        scenario_guidance_path=str(tmp_path / "scenario_guidance.json"),
        google_docs_system_prompt_document_id="abc123docid",
        google_docs_scenario_document_id="",
        google_service_account_json=str(fake_json),
        chroma_path=str(tmp_path / "chroma"),
        chroma_collection="c",
        rag_top_k=4,
        confidence_threshold=0.5,
        dialog_history_limit=7,
        socks_proxy_url="",
    )
    with patch(
        "src.system_prompt_loader.fetch_google_doc_plain_text",
        side_effect=OSError("network"),
    ):
        assert load_system_prompt(settings) == "fallback from file"


def test_load_system_prompt_from_google_writes_local_file(tmp_path) -> None:
    from src.config import Settings

    local = tmp_path / "system_prompt.txt"
    local.write_text("old local text", encoding="utf-8")
    fake_json = tmp_path / "sa.json"
    fake_json.write_text("{}", encoding="utf-8")

    settings = Settings(
        openai_api_key="k",
        openai_model="m",
        openai_embedding_model="e",
        telegram_bot_token="t",
        admin_alert_chat_id=1,
        sqlite_db_path=str(tmp_path / "db.db"),
        cache_json_path=str(tmp_path / "cache.json"),
        knowledge_base_csv_path=str(tmp_path / "kb.csv"),
        google_sheets_knowledge_base_spreadsheet_id="",
        system_prompt_path=str(local),
        scenario_guidance_path=str(tmp_path / "scenario_guidance.json"),
        google_docs_system_prompt_document_id="abc123docid",
        google_docs_scenario_document_id="",
        google_service_account_json=str(fake_json),
        chroma_path=str(tmp_path / "chroma"),
        chroma_collection="c",
        rag_top_k=4,
        confidence_threshold=0.5,
        dialog_history_limit=7,
        socks_proxy_url="socks5://127.0.0.1:1080",
    )
    with patch(
        "src.system_prompt_loader.fetch_google_doc_plain_text",
        return_value=("  text from Google Docs  ", "Doc title"),
    ) as fetch_mock:
        assert load_system_prompt(settings) == "text from Google Docs"
    fetch_mock.assert_called_once_with(
        "abc123docid",
        str(fake_json),
        "socks5://127.0.0.1:1080",
    )
    assert local.read_text(encoding="utf-8") == "text from Google Docs\n"
