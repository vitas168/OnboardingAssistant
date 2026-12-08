# Copyright (c) 2026 Vitaly Shpinyov
# Licensed under the MIT License. See LICENSE in the project root.
# SPDX-License-Identifier: MIT

"""Company departments used to classify employee questions."""

from __future__ import annotations

COMPANY_DEPARTMENTS: tuple[str, ...] = ("Production", "Marketing", "Finance")

COMPANY_DEPARTMENTS_SET = frozenset(COMPANY_DEPARTMENTS)
