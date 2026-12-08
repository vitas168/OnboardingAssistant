# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

from src.config import load_settings


def test_load_settings_reads_required_values_from_env(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-telegram-token")
    monkeypatch.setenv("ADMIN_ALERT_CHAT_ID", "-100123")
    monkeypatch.setenv("GOOGLE_DOCS_SYSTEM_PROMPT_DOCUMENT_ID", "")
    monkeypatch.setenv("GOOGLE_DOCS_SCENARIO_DOCUMENT_ID", "")
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test")
    monkeypatch.setenv("OPENAI_EMBEDDING_MODEL", "text-embedding-test")
    monkeypatch.setenv("KNOWLEDGE_BASE_CSV_PATH", "./kb.csv")
    monkeypatch.setenv("SYSTEM_PROMPT_PATH", "./prompts/system_prompt.txt")
    monkeypatch.setenv("CHROMA_PATH", "./chroma")
    monkeypatch.setenv("CHROMA_COLLECTION", "kb_collection")
    monkeypatch.setenv("RAG_TOP_K", "7")
    monkeypatch.setenv("CONFIDENCE_THRESHOLD", "0.74")
    monkeypatch.setenv("DIALOG_HISTORY_LIMIT", "11")
    monkeypatch.setenv("SQLITE_DB_PATH", "./data/test.db")
    monkeypatch.setenv("CACHE_JSON_PATH", "./data/test_cache.json")
    monkeypatch.setenv("SOCKS_PROXY_URL", "socks5://127.0.0.1:1080")

    settings = load_settings()

    assert settings.openai_api_key == "test-openai-key"
    assert settings.telegram_bot_token == "test-telegram-token"
    assert settings.admin_alert_chat_id == -100123
    assert settings.openai_model == "gpt-test"
    assert settings.openai_embedding_model == "text-embedding-test"
    assert settings.knowledge_base_csv_path == "./kb.csv"
    assert settings.chroma_collection == "kb_collection"
    assert settings.rag_top_k == 7
    assert settings.confidence_threshold == 0.74
    assert settings.dialog_history_limit == 11
    assert settings.sqlite_db_path == "./data/test.db"
    assert settings.cache_json_path == "./data/test_cache.json"
    assert settings.google_docs_system_prompt_document_id == ""
    assert settings.google_docs_scenario_document_id == ""
    assert settings.scenario_guidance_path == "./prompts/scenario_guidance.json"
    assert settings.google_service_account_json == ""
    assert settings.socks_proxy_url == "socks5://127.0.0.1:1080"
