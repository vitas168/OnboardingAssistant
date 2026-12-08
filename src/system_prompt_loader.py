# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import logging
import os
from pathlib import Path

from src.config import Settings

logger = logging.getLogger(__name__)

GOOGLE_DOCS_READONLY_SCOPE = "https://www.googleapis.com/auth/documents.readonly"


def mask_google_document_id(document_id: str) -> str:
    """Short document ID mask for logs (the full ID is never logged)."""
    if len(document_id) <= 10:
        return document_id[:4] + "…" if len(document_id) > 4 else document_id
    return f"{document_id[:8]}…{document_id[-4:]}"


def load_system_prompt(settings: Settings) -> str:
    """
    On every startup: read from Google Docs first (if the document ID and key are set).
    On success, the content is saved to the local file.
    On error or without Google, load from the local file.
    """
    doc_id = (settings.google_docs_system_prompt_document_id or "").strip()
    creds_path = (settings.google_service_account_json or "").strip() or (
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    )

    tried_google = bool(doc_id and creds_path)

    if tried_google:
        logger.info(
            "System prompt: requesting Google Docs (document_id=%s, key=%s).",
            mask_google_document_id(doc_id),
            creds_path,
        )
        try:
            text, title = fetch_google_doc_plain_text(
                doc_id,
                creds_path,
                settings.socks_proxy_url,
            )
            text = text.strip()
            if text:
                _write_system_prompt_to_file(settings.system_prompt_path, text)
                logger.info(
                    "System prompt: successfully loaded from Google Docs, local file updated "
                    "(title=%r, chars=%d, path=%s, document_id=%s).",
                    title,
                    len(text),
                    settings.system_prompt_path,
                    mask_google_document_id(doc_id),
                )
                return text
            logger.warning(
                "System prompt: Google Docs returned empty text after extraction "
                "(title=%r, document_id=%s). Falling back to the local file.",
                title,
                mask_google_document_id(doc_id),
            )
        except Exception:
            logger.exception(
                "System prompt: error accessing Google Docs (document_id=%s). "
                "Falling back to the local file.",
                mask_google_document_id(doc_id),
            )
    elif doc_id and not creds_path:
        logger.warning(
            "System prompt: GOOGLE_DOCS_SYSTEM_PROMPT_DOCUMENT_ID is set (%s), but the key path "
            "is missing (GOOGLE_SERVICE_ACCOUNT_JSON / GOOGLE_APPLICATION_CREDENTIALS). "
            "Using the local file only.",
            mask_google_document_id(doc_id),
        )

    content = _load_system_prompt_from_file(settings.system_prompt_path)
    suffix = ""
    if tried_google:
        suffix = " (fallback after Google Docs failure)"
    elif doc_id and not creds_path:
        suffix = " (fallback: Google Docs key is not configured)"
    logger.info(
        "System prompt: loaded from local file %s, chars=%d%s.",
        settings.system_prompt_path,
        len(content),
        suffix,
    )
    return content


def _write_system_prompt_to_file(path: str, text: str) -> None:
    prompt_path = Path(path)
    prompt_path.parent.mkdir(parents=True, exist_ok=True)
    prompt_path.write_text(text.rstrip() + "\n", encoding="utf-8")


def _load_system_prompt_from_file(path: str) -> str:
    prompt_path = Path(path)
    if not prompt_path.exists():
        raise FileNotFoundError(f"System prompt file does not exist: {prompt_path}")
    content = prompt_path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError("System prompt file is empty.")
    return content


def fetch_google_doc_plain_text(
    document_id: str,
    service_account_json_path: str,
    socks_proxy_url: str = "",
) -> tuple[str, str | None]:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    from src.proxy import build_google_authorized_http

    creds = service_account.Credentials.from_service_account_file(
        service_account_json_path,
        scopes=[GOOGLE_DOCS_READONLY_SCOPE],
    )
    http = build_google_authorized_http(creds, socks_proxy_url)
    service = build("docs", "v1", http=http, cache_discovery=False)
    doc = service.documents().get(documentId=document_id).execute()
    title = doc.get("title")
    text = _extract_plain_text_from_google_doc(doc)
    return text, title


def _extract_plain_text_from_google_doc(doc: dict) -> str:
    """Collects plain text from the Google Docs API response structure."""
    parts: list[str] = []

    def walk_content(content_blocks: list) -> None:
        for block in content_blocks:
            if "paragraph" in block:
                for el in block["paragraph"].get("elements", []):
                    tr = el.get("textRun")
                    if tr and "content" in tr:
                        parts.append(tr["content"])
            elif "table" in block:
                for row in block["table"].get("tableRows", []):
                    for cell in row.get("tableCells", []):
                        walk_content(cell.get("content", []))

    body = doc.get("body", {})
    walk_content(body.get("content", []))
    return "".join(parts)
