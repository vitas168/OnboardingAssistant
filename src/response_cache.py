# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def normalize_question_text(text: str) -> str:
    return text.strip().lower()


def question_hash(text: str) -> str:
    normalized = normalize_question_text(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class ResponseCache:
    """JSON file with pairs "question hash (SHA-256) -> answer"."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def clear_on_startup(self) -> None:
        self._write({})

    def get_answer(self, question_text: str) -> str | None:
        key = question_hash(question_text)
        data = self._read()
        answer = data.get(key)
        if answer is None:
            return None
        return str(answer)

    def set_answer(self, question_text: str, answer: str) -> None:
        key = question_hash(question_text)
        data = self._read()
        data[key] = answer
        self._write(data)

    def _read(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            raw = self.path.read_text(encoding="utf-8").strip()
            if not raw:
                return {}
            loaded = json.loads(raw)
            if not isinstance(loaded, dict):
                return {}
            return {str(k): str(v) for k, v in loaded.items()}
        except (json.JSONDecodeError, OSError):
            return {}

    def _write(self, data: dict[str, str]) -> None:
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
