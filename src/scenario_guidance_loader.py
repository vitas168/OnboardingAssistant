# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from src.config import Settings
from src.system_prompt_loader import fetch_google_doc_plain_text, mask_google_document_id

logger = logging.getLogger(__name__)

SCENARIO_KEYS: tuple[str, ...] = ("procedures", "access", "general")

DEFAULT_SCENARIO = "general"


def load_scenario_guidance(settings: Settings) -> dict[str, str]:
    """
    On every startup: read the scenario JSON from Google Docs first
    (if the scenario document ID and key are set).
    On success, the content is saved to the local file.
    On error or without Google, load from the local file.
    """
    doc_id = (settings.google_docs_scenario_document_id or "").strip()
    creds_path = (settings.google_service_account_json or "").strip() or (
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    )

    tried_google = bool(doc_id and creds_path)

    if tried_google:
        logger.info(
            "SCENARIO_GUIDANCE: requesting Google Docs (document_id=%s, key=%s).",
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
                data = _parse_scenario_json(text)
                _write_local_file(settings.scenario_guidance_path, data)
                logger.info(
                    "SCENARIO_GUIDANCE: successfully loaded from Google Docs, local file updated "
                    "(title=%r, path=%s, document_id=%s).",
                    title,
                    settings.scenario_guidance_path,
                    mask_google_document_id(doc_id),
                )
                return data
            logger.warning(
                "SCENARIO_GUIDANCE: Google Docs returned empty text (title=%r). "
                "Falling back to the local file.",
                title,
            )
        except Exception:
            logger.exception(
                "SCENARIO_GUIDANCE: error accessing Google Docs (document_id=%s). "
                "Falling back to the local file.",
                mask_google_document_id(doc_id),
            )
    elif doc_id and not creds_path:
        logger.warning(
            "SCENARIO_GUIDANCE: GOOGLE_DOCS_SCENARIO_DOCUMENT_ID is set (%s), but the key path "
            "is missing. Using the local file.",
            mask_google_document_id(doc_id),
        )

    data = _load_from_local_file(settings.scenario_guidance_path)
    suffix = ""
    if tried_google:
        suffix = " (fallback after Google Docs failure)"
    elif doc_id and not creds_path:
        suffix = " (fallback: Google Docs key is not configured)"
    logger.info(
        "SCENARIO_GUIDANCE: loaded from local file %s%s.",
        settings.scenario_guidance_path,
        suffix,
    )
    return data


def _strip_markdown_code_fence(text: str) -> str:
    t = text.strip()
    if not t.startswith("```"):
        return t
    lines = t.split("\n")
    if lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _parse_scenario_json(raw: str) -> dict[str, str]:
    cleaned = _strip_markdown_code_fence(raw)
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("SCENARIO_GUIDANCE: expected a JSON object.")
    out: dict[str, str] = {}
    for key in SCENARIO_KEYS:
        if key not in parsed:
            raise ValueError(f"SCENARIO_GUIDANCE: missing key {key!r}.")
        val = parsed[key]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(
                f"SCENARIO_GUIDANCE: value for {key!r} must be a non-empty string."
            )
        out[key] = val.strip()
    return out


def _write_local_file(path: str, data: dict[str, str]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )


def _load_from_local_file(path: str) -> dict[str, str]:
    prompt_path = Path(path)
    if not prompt_path.exists():
        raise FileNotFoundError(f"SCENARIO_GUIDANCE: file not found: {prompt_path}")
    content = prompt_path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError("SCENARIO_GUIDANCE: local file is empty.")
    return _parse_scenario_json(content)
