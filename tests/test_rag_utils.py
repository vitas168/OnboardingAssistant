# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

from pathlib import Path

from src.rag import KnowledgeBaseIndexer


def test_chunk_text_returns_single_chunk_for_small_text() -> None:
    text = "Short text"
    chunks = KnowledgeBaseIndexer._chunk_text(text, chunk_size=100, overlap=20)
    assert chunks == [text]


def test_chunk_text_splits_and_preserves_overlap() -> None:
    text = "A" * 1200
    chunks = KnowledgeBaseIndexer._chunk_text(text, chunk_size=500, overlap=100)

    assert len(chunks) >= 3
    assert len(chunks[0]) == 500
    assert chunks[0][-100:] == chunks[1][:100]


def test_guess_department_by_filename_or_parent() -> None:
    assert KnowledgeBaseIndexer._guess_department(Path("/tmp/Production.txt")) == "Production"
    assert (
        KnowledgeBaseIndexer._guess_department(Path("/tmp/Marketing/info.txt"))
        == "Marketing"
    )
    assert KnowledgeBaseIndexer._guess_department(Path("/tmp/common.txt")) == "general"
