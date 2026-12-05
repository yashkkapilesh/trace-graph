"""shields.io static badge for the traceability score."""

from __future__ import annotations

from urllib.parse import quote


def color_for(score: float) -> str:
    if score >= 90:
        return "brightgreen"
    if score >= 75:
        return "green"
    if score >= 60:
        return "yellow"
    if score >= 40:
        return "orange"
    return "red"


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(score: float) -> str:
    return (f"https://img.shields.io/badge/{_esc('traceability')}-{_esc(f'{round(score)}%')}-"
            f"{color_for(score)}")


def badge_markdown(score: float, link: str = "") -> str:
    img = f"![traceability: {round(score)}%]({badge_url(score)})"
    return f"[{img}]({link})" if link else img
