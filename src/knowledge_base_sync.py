# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path

from googleapiclient.errors import HttpError

from src.config import Settings

logger = logging.getLogger(__name__)

GOOGLE_SHEETS_READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
SHEET_RANGE = "Sheet1!A:A"


def _http_error_hint(err: HttpError) -> str:
    try:
        raw = err.content.decode("utf-8") if err.content else ""
        data = json.loads(raw)
        for item in data.get("error", {}).get("details", []) or []:
            if item.get("@type") == "type.googleapis.com/google.rpc.LocalizedMessage":
                return str(item.get("message", ""))
        return data.get("error", {}).get("message", "") or str(err)
    except (json.JSONDecodeError, OSError, TypeError, AttributeError, ValueError):
        return str(err)


def _answers_column_key(fieldnames: list[str] | None) -> str | None:
    if not fieldnames:
        return None
    for name in fieldnames:
        if name and name.strip().casefold() == "answers":
            return name
    return fieldnames[0] if fieldnames else None


def fetch_answers_from_google_sheets(settings: Settings) -> list[str]:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    from src.proxy import build_google_authorized_http

    creds = service_account.Credentials.from_service_account_file(
        settings.google_service_account_json,
        scopes=[GOOGLE_SHEETS_READONLY_SCOPE],
    )
    http = build_google_authorized_http(creds, settings.socks_proxy_url)
    service = build("sheets", "v4", http=http, cache_discovery=False)
    result = (
        service.spreadsheets()
        .values()
        .get(
            spreadsheetId=settings.google_sheets_knowledge_base_spreadsheet_id,
            range=SHEET_RANGE,
        )
        .execute()
    )
    rows = result.get("values", [])
    answers: list[str] = []
    for i, row in enumerate(rows):
        if not row:
            continue
        raw = row[0] if row[0] is not None else ""
        cell = str(raw).strip()
        if not cell:
            continue
        if i == 0 and cell.casefold() == "answers":
            continue
        answers.append(cell)
    return answers


def write_knowledge_base_csv(path: Path, answers: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Answers"])
        for text in answers:
            writer.writerow([text])


def sync_knowledge_base_csv(settings: Settings) -> None:
    """Loads the Answers column from Google Sheets into CSV; on error, keeps/uses the local file."""
    csv_path = Path(settings.knowledge_base_csv_path)
    spreadsheet_id = settings.google_sheets_knowledge_base_spreadsheet_id
    key_path = settings.google_service_account_json

    if not spreadsheet_id:
        logger.info(
            "GOOGLE_SHEETS_KNOWLEDGE_BASE_SPREADSHEET_ID is not set — "
            "the knowledge base will be loaded only from %s",
            csv_path,
        )
        return
    if not key_path:
        logger.warning(
            "GOOGLE_SERVICE_ACCOUNT_JSON is not set — skipping Google Sheets sync, using %s",
            csv_path,
        )
        return
    key_file = Path(key_path)
    if not key_file.is_file():
        logger.warning(
            "Service account key file not found (%s) — skipping Google Sheets, using %s",
            key_path,
            csv_path,
        )
        return

    try:
        answers = fetch_answers_from_google_sheets(settings)
        if not answers:
            logger.warning(
                "Google Sheets returned an empty list of answers — "
                "the local file was not changed: %s",
                csv_path.resolve(),
            )
            return
        write_knowledge_base_csv(csv_path, answers)
        logger.info(
            "Knowledge base saved from Google Sheets (%d rows), local file updated: %s",
            len(answers),
            csv_path.resolve(),
        )
    except HttpError as err:
        hint = _http_error_hint(err)
        logger.warning(
            "Google Sheets API: %s — using local file %s. "
            "If the API is disabled: Google Cloud Console → APIs & Services → enable "
            "\"Google Sheets API\" for this key's project; grant the service account "
            "\"Viewer\" access to the spreadsheet.",
            hint,
            csv_path,
        )
    except Exception:
        logger.exception(
            "Failed to load Google Sheets; the local file %s will be used if available",
            csv_path,
        )


def read_answers_from_csv(path: Path) -> list[tuple[int, str]]:
    """Returns pairs (data row number in the CSV, starting at 1 after the header, text)."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        key = _answers_column_key(list(reader.fieldnames or []))
        if not key:
            return []
        out: list[tuple[int, str]] = []
        for row_index, row in enumerate(reader, start=2):
            text = (row.get(key) or "").strip()
            if text:
                out.append((row_index, text))
        return out
