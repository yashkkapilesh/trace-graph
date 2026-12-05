"""``--redact``: mask emails, phone numbers and a list of names before anything is stored."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w.])\+?\d[\d\s().-]{7,}\d(?![\w.])")


@dataclass
class Redactor:
    enabled: bool = False
    names: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        names = sorted({n.strip() for n in self.names if n.strip()}, key=lambda n: (-len(n), n))
        self._names = (re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")\b", re.I)
                       if names else None)

    def apply(self, text: str) -> str:
        if not self.enabled and not self._names:
            return text
        out = text
        if self.enabled:
            out = EMAIL.sub("[email]", out)
            out = PHONE.sub(lambda m: "[phone]" if sum(c.isdigit() for c in m.group(0)) >= 9
                            else m.group(0), out)
        if self._names:
            out = self._names.sub("[name]", out)
        return out
