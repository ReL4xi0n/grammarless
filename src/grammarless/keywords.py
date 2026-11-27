"""Reproducible random keyword sampling."""

from __future__ import annotations

import random


def pick_keywords(related: list[str], seed: int, n: int = 5) -> list[str]:
    unique = list(dict.fromkeys(related))
    if len(unique) <= n:
        return unique
    return random.Random(seed).sample(unique, n)
