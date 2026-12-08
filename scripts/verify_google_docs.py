#!/usr/bin/env python3
# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

"""
Verify the service account JSON and access to the Google Docs API.

Usage:
  python scripts/verify_google_docs.py /path/to/key.json DOCUMENT_ID

Example DOCUMENT_ID from a URL:
  https://docs.google.com/document/d/1abc...XYZ/edit  →  1abc...XYZ
"""
from __future__ import annotations

import sys

GOOGLE_DOCS_READONLY_SCOPE = "https://www.googleapis.com/auth/documents.readonly"


def main() -> None:
    if len(sys.argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        sys.exit(2)
    key_path, document_id = sys.argv[1], sys.argv[2]

    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError as e:
        print(
            "Install dependencies: pip install google-auth google-api-python-client",
            file=sys.stderr,
        )
        raise SystemExit(1) from e

    creds = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=[GOOGLE_DOCS_READONLY_SCOPE],
    )
    service = build("docs", "v1", credentials=creds, cache_discovery=False)
    doc = service.documents().get(documentId=document_id).execute()

    title = doc.get("title", "")
    body = doc.get("body", {})
    # rough text length estimate (same as in the main application)
    chars = 0

    def walk(blocks):
        nonlocal chars
        for block in blocks:
            if "paragraph" in block:
                for el in block["paragraph"].get("elements", []):
                    tr = el.get("textRun")
                    if tr and "content" in tr:
                        chars += len(tr["content"])
            elif "table" in block:
                for row in block["table"].get("tableRows", []):
                    for cell in row.get("tableCells", []):
                        walk(cell.get("content", []))

    walk(body.get("content", []))

    print("OK: document access is available.")
    print(f"  Title: {title!r}")
    print(f"  Estimated text length: ~{chars} characters")
    if chars == 0:
        print(
            "  Warning: no characters were extracted from the document body "
            "(empty or non-standard layout)."
        )


if __name__ == "__main__":
    main()
