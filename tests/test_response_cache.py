# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
from pathlib import Path

from src.response_cache import ResponseCache, question_hash


def test_question_hash_is_case_insensitive_and_strips_whitespace() -> None:
    h1 = question_hash("  Hello World  ")
    h2 = question_hash("hello world")
    assert h1 == h2


def test_clear_on_startup_writes_empty_json(tmp_path: Path) -> None:
    path = tmp_path / "cache.json"
    path.write_text('{"old": "x"}', encoding="utf-8")
    cache = ResponseCache(path)
    cache.clear_on_startup()
    assert json.loads(path.read_text(encoding="utf-8")) == {}


def test_set_and_get_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "c.json"
    cache = ResponseCache(path)
    cache.clear_on_startup()
    cache.set_answer("How is delivery?", "2-5 days")
    key = question_hash("How is delivery?")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert key in data
    assert cache.get_answer("how is delivery?") == "2-5 days"
