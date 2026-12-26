"""GSTIN format and check digit."""

import re

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def check_digit(first_fourteen: str) -> str:
    """Mod-36 check character: weights alternate 1, 2 and each product's digits are added."""
    total = 0
    for position, char in enumerate(first_fourteen):
        product = _ALPHABET.index(char) * (2 if position % 2 else 1)
        total += product // 36 + product % 36
    return _ALPHABET[(36 - total % 36) % 36]


def is_valid_gstin(value: str) -> bool:
    return bool(GSTIN_PATTERN.match(value)) and check_digit(value[:14]) == value[14]
