"""Is an extracted value really printed in the document text?"""

import re
from datetime import date
from decimal import Decimal

from backend.validation.states import STATE_CODES

_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_DATE_FORMATS = (
    "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d",
    "%d-%b-%Y", "%d %b %Y", "%d %B %Y", "%d-%m-%y", "%d/%m/%y",
)  # fmt: skip


def _squash(text: str) -> str:
    return "".join(text.split()).upper()


class DocumentText:
    def __init__(self, text: str) -> None:
        self._squashed = _squash(text)
        self._numbers = {Decimal(match) for match in _NUMBER.findall(text.replace(",", ""))}

    def has_text(self, value: str) -> bool:
        return _squash(value) in self._squashed

    def has_amount(self, value: Decimal) -> bool:
        return abs(value) in self._numbers

    def has_date(self, value: date) -> bool:
        return any(self.has_text(value.strftime(fmt)) for fmt in _DATE_FORMATS)

    def has_state(self, code: str) -> bool:
        return self.has_text(STATE_CODES[code]) or code in self._squashed
