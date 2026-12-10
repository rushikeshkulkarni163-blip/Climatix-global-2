"""Letter grades shared with the disclosure score (AAA → CCC, per the platform's rating scale)."""
from __future__ import annotations

from ..taxonomy import SCORE_BANDS

LABEL = {"AAA": "Leading", "AA": "Strong", "A": "Sound", "BBB": "Adequate", "BB": "Vulnerable", "B": "Weak", "CCC": "Very weak"}


def grade(score: float | None) -> str | None:
    if score is None:
        return None
    for floor, b in SCORE_BANDS:
        if score >= floor:
            return b
    return "CCC"
