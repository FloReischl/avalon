"""Deterministic text boundaries shared by tool-result processing."""

import re


def _backwalk(text: str, end: int, start: int) -> str:
    position = max(text.rfind(delimiter, start, end) for delimiter in ("\n", ".", "!", "?"))
    return text[:position + 1] if position >= start else text[:end]


def limit_characters(text: str, limit: int, fraction: float) -> str:
    if len(text) <= limit:
        return text
    return _backwalk(text, limit, max(0, limit - int(limit * fraction)))


def limit_words(text: str, limit: int, fraction: float) -> str:
    words = [match for match in re.finditer(r"\S+", text) if any(char.isalnum() for char in match.group())]
    if len(words) <= limit:
        return text
    end = words[limit - 1].end()
    first_backwalk_word = max(0, limit - int(limit * fraction))
    start = words[first_backwalk_word].start() if first_backwalk_word < limit else end
    return _backwalk(text, end, start)


def count_words(text: str) -> int:
    return sum(any(char.isalnum() for char in word) for word in text.split())
