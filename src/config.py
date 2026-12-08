# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    openai_embedding_model: str
    telegram_bot_token: str
    admin_alert_chat_id: int
    sqlite_db_path: str
    cache_json_path: str
    knowledge_base_csv_path: str
    system_prompt_path: str
    scenario_guidance_path: str
    google_docs_system_prompt_document_id: str
    google_docs_scenario_document_id: str
    google_sheets_knowledge_base_spreadsheet_id: str
    google_service_account_json: str
    chroma_path: str
    chroma_collection: str
    rag_top_k: int
    confidence_threshold: float
    dialog_history_limit: int
    socks_proxy_url: str


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Environment variable {name} is required.")
    return value


def load_settings() -> Settings:
    load_dotenv()

    return Settings(
        openai_api_key=_require_env("OPENAI_API_KEY"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        openai_embedding_model=os.getenv(
            "OPENAI_EMBEDDING_MODEL",
            "text-embedding-3-small",
        ),
        telegram_bot_token=_require_env("TELEGRAM_BOT_TOKEN"),
        admin_alert_chat_id=int(_require_env("ADMIN_ALERT_CHAT_ID")),
        sqlite_db_path=os.getenv("SQLITE_DB_PATH", "./data/support_assistant.db"),
        cache_json_path=os.getenv("CACHE_JSON_PATH", "./cache/cache.json"),
        knowledge_base_csv_path=os.getenv(
            "KNOWLEDGE_BASE_CSV_PATH",
            "./knowledge_base/knowledge_base.csv",
        ),
        system_prompt_path=os.getenv(
            "SYSTEM_PROMPT_PATH",
            "./prompts/system_prompt.txt",
        ),
        scenario_guidance_path=os.getenv(
            "SCENARIO_GUIDANCE_PATH",
            "./prompts/scenario_guidance.json",
        ),
        google_docs_system_prompt_document_id=os.getenv(
            "GOOGLE_DOCS_SYSTEM_PROMPT_DOCUMENT_ID", ""
        ).strip(),
        google_docs_scenario_document_id=os.getenv(
            "GOOGLE_DOCS_SCENARIO_DOCUMENT_ID", ""
        ).strip(),
        google_sheets_knowledge_base_spreadsheet_id=os.getenv(
            "GOOGLE_SHEETS_KNOWLEDGE_BASE_SPREADSHEET_ID",
            "",
        ).strip(),
        google_service_account_json=os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip(),
        chroma_path=os.getenv("CHROMA_PATH", "./chroma_db"),
        chroma_collection=os.getenv("CHROMA_COLLECTION", "client_support_kb"),
        rag_top_k=int(os.getenv("RAG_TOP_K", "4")),
        confidence_threshold=float(os.getenv("CONFIDENCE_THRESHOLD", "0.65")),
        dialog_history_limit=max(0, int(os.getenv("DIALOG_HISTORY_LIMIT", "7"))),
        socks_proxy_url=os.getenv("SOCKS_PROXY_URL", "").strip(),
    )
