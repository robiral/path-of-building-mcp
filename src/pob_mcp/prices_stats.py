"""Trade stat tables: mod-line templates, the text and option indexes of ``/data/stats`` and line matching.

No MCP imports and no network: :func:`build_tables` turns the decoded ``/data/stats`` payload into lookups.
"""

from __future__ import annotations

import math
import re
from typing import Any, NamedTuple

from .prices_items import LocalScope

STATS_MAX_BYTES = 16 * 1024 * 1024
STAT_CATEGORIES = ("explicit", "implicit", "crafted", "enchant", "fractured", "pseudo")

_STAT_ID = re.compile(r"[a-z_]+\.[\w.|]+")
_TAG = re.compile(r"^\{([^{}]*)\}")
_SUFFIX = re.compile(r"\s*\((crafted|implicit|enchant|fractured)\)$", re.I)
_NUMBER = re.compile(r"([+-]?)(\d+(?:\.\d+)?)")
_SWAPS = (("reduced", "increased"), ("increased", "reduced"), ("less", "more"), ("more", "less"))
_ARMOUR_LOCAL = re.compile(r"\b(armour|evasion|energy shield|ward|chance to block)\b", re.I)
_EXACT = re.compile(
    r"^(adds # passive skills|adds # jewel socket passive skills|adds # small passive skills which grant nothing"
    r"|# added passive skills are jewel sockets|bathed in the blood of #|commanded leadership over #"
    r"|denoted service of #|carved to glorify #|remembrancing #)"
)


class StatMatch(NamedTuple):
    """A matched trade stat: ``option`` is set for option stats (anoints, cluster enchants, Thread of Hope ...);
    ``exact`` marks values that must match exactly (passive counts, timeless jewel seeds)."""

    id: str
    value: float | None
    option: Any = None
    exact: bool = False


class StatTables(NamedTuple):
    """Normalised stat text -> trade id, and normalised option text -> ``(trade id, option id)``, per category."""

    text: dict[str, dict[str, str]]
    options: dict[str, dict[str, tuple[str, Any]]]


def _stat_filter(stat_id: str, low: float | None, high: float | None, option: Any = None) -> dict:
    if not isinstance(stat_id, str) or not _STAT_ID.fullmatch(stat_id):
        raise ValueError(f"Invalid trade stat id '{stat_id}'")
    if option is not None:
        if isinstance(option, bool) or not isinstance(option, (int, str)) or not re.fullmatch(r"[\w.-]{1,64}", str(option)):
            raise ValueError(f"Invalid trade option '{option}' for {stat_id}")
        return {"id": stat_id, "value": {"option": option}}
    value = {key: bound for key, bound in (("min", low), ("max", high)) if bound is not None}
    return {"id": stat_id, "value": value} if value else {"id": stat_id}


def as_filter(entry: Any) -> dict:
    """A trade stat filter from ``(id, min, max)`` or a filter dict (``{"id", "value": {...}, "disabled"}``)."""
    if isinstance(entry, dict):
        value = entry.get("value") if isinstance(entry.get("value"), dict) else {}
        out = _stat_filter(entry.get("id"), value.get("min"), value.get("max"), value.get("option"))
        if entry.get("disabled"):
            out["disabled"] = True
        return out
    stat_id, low, high = entry
    return _stat_filter(stat_id, low, high)


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _split_category(line: str, default: str) -> tuple[str, str]:
    category, text = default, line.strip()
    while match := _TAG.match(text):
        tag = match.group(1).split(":", 1)[0].lower()
        if tag in ("crafted", "enchant", "fractured", "implicit"):
            category = tag
        text = text[match.end() :]
    if match := _SUFFIX.search(text):
        category = match.group(1).lower()
        text = text[: match.start()]
    return category, text.strip()


def _template(text: str) -> tuple[str, float | None]:
    values: list[float] = []

    def replace(match: re.Match) -> str:
        values.append(float(match.group(2)) * (-1 if match.group(1) == "-" else 1))
        return "+#" if match.group(1) else "#"

    template = _NUMBER.sub(replace, text)
    if len(values) >= 2 and _norm(template).startswith("adds # to #"):
        return template, (values[0] + values[1]) / 2
    return template, values[0] if values else None


def _prefers_local(key: str, local: bool | LocalScope | None) -> bool:
    if local == "armour":
        return _ARMOUR_LOCAL.search(key) is not None
    return local is True or local == "weapon"


def _round_down(value: float, tolerance: float) -> float | int:
    # WHY: the epsilon stops binary rounding (26 * 0.85 = 22.0999...) from dropping a step when rounding down.
    scaled = value * (1 - tolerance) + 1e-9
    return int(math.floor(scaled)) if float(value).is_integer() else math.floor(scaled * 10) / 10


def build_tables(data: dict) -> StatTables:
    """Index every stat entry's text, and every ``option.options[*]`` entry as the text with ``#`` filled in."""
    text: dict[str, dict[str, str]] = {category: {} for category in STAT_CATEGORIES}
    options: dict[str, dict[str, tuple[str, Any]]] = {category: {} for category in STAT_CATEGORIES}
    for group in data.get("result") or []:
        entries = group.get("entries") if isinstance(group, dict) else None
        for entry in [entry for entry in entries or [] if isinstance(entry, dict)]:
            stat_id, label = str(entry.get("id") or ""), entry.get("text")
            category = stat_id.split(".", 1)[0]
            if category not in text or not isinstance(label, str):
                continue
            text[category].setdefault(_norm(label), stat_id)
            option = entry.get("option")
            for choice in (option.get("options") if isinstance(option, dict) else None) or []:
                if isinstance(choice, dict) and choice.get("id") is not None and isinstance(choice.get("text"), str):
                    options[category].setdefault(_norm(label.replace("#", choice["text"])), (stat_id, choice["id"]))
    return StatTables(text, options)


def match_line(
    tables: StatTables, line: str, *, local: bool | LocalScope | None = False, category: str = "explicit"
) -> StatMatch | None:
    """Trade stat for a mod line, or None.

    PoB tags (``{crafted}``, ``{enchant}``, ``{fractured}``, ``{range:..}``, ...) and in-game suffixes pick the
    category; the line's category is tried first, then explicit, then enchant. Option stats (``Allocates <notable>``,
    ``Added Small Passive Skills grant: ...``, Impossible Escape, Thread of Hope) match the whole line. ``local`` True
    or ``"weapon"`` prefers ``(Local)`` stats; ``"armour"`` prefers them only for armour, evasion, energy shield, ward
    and block lines. "reduced"/"less" fall back to the "increased"/"more" stat with a negated value.
    """
    category, text = _split_category(line, category)
    categories = list(dict.fromkeys([category, "explicit", "enchant"]))
    plain = _norm(text)
    for name in categories:
        hit = (tables.options.get(name) or {}).get(plain)
        if hit:
            return StatMatch(hit[0], None, hit[1], True)
    template, value = _template(text)
    key = _norm(template)
    exact = _EXACT.match(key) is not None
    candidates = [(key, value)]
    for word, other in _SWAPS:
        if re.search(rf"\b{word}\b", key):
            candidates.append((re.sub(rf"\b{word}\b", other, key, count=1), -value if value is not None else None))
    for candidate, candidate_value in candidates:
        prefer = _prefers_local(candidate, local)
        for name in categories:
            table = tables.text.get(name) or {}
            for option in (candidate + " (local)", candidate) if prefer else (candidate, candidate + " (local)"):
                if option in table:
                    return StatMatch(table[option], candidate_value, None, exact)
    return None


def match_filter(hit: StatMatch, tolerance: float) -> dict:
    """The search filter for a matched item line: its option, its exact value, else ``value * (1 - tolerance)``."""
    if hit.option is not None:
        return _stat_filter(hit.id, None, None, hit.option)
    if hit.exact and hit.value is not None:
        return _stat_filter(hit.id, hit.value, hit.value)
    low = _round_down(hit.value, tolerance) if hit.value is not None and hit.value > 0 else None
    return _stat_filter(hit.id, low, None)
