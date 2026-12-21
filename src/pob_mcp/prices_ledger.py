"""Build items as price inputs (titles, links, paste text, poe.ninja variants) and the ledger of a build estimate.

No MCP imports and no network.
"""

from __future__ import annotations

import re
from typing import Any

from .prices_core import fold_name

VARIANT_LIST_LIMIT = 12
TAGGED_FLAGS = ("enchant", "crafted", "fractured")

_ANNOTATION = re.compile(r"\s*\[(?:NOT SUPPORTED BY POB|no calculation effect|applied to the passives).*\]$")
_FLAGS = re.compile(r"\s*\(((?:enchant|crafted|fractured|disabled)(?:, (?:enchant|crafted|fractured|disabled))*)\)$")


def seq(value: Any) -> list:
    """``value`` when it is a list, else an empty list."""
    return value if isinstance(value, list) else []


def _title(item: dict) -> str:
    name, base = str(item.get("name") or ""), str(item.get("base") or "")
    return name[: -len(base) - 2] if base and name.endswith(", " + base) else name


def _rarity(item: dict) -> str:
    return str(item.get("rarity") or "").upper()


def _links(sockets: Any) -> int:
    return max((len(group.split("-")) for group in str(sockets or "").split()), default=0)


def _mod_line(line: Any) -> str | None:
    text = _ANNOTATION.sub("", str(line or "")).strip()
    flags: list[str] = []
    if match := _FLAGS.search(text):
        flags = match.group(1).split(", ")
        text = text[: match.start()].rstrip()
    if not text or "disabled" in flags:
        return None
    tag = next((flag for flag in TAGGED_FLAGS if flag in flags), None)
    return (f"{{{tag}}}" if tag else "") + text


def item_paste(item: dict) -> str:
    """PoB paste text for an items_list(detail=True) item, built from its mod lists (never its raw text).

    Rares and uniques without a name use their base as the name line, so the paste keeps the two header lines.
    """
    implicits = [m for m in map(_mod_line, seq(item.get("enchants")) + seq(item.get("implicits"))) if m]
    explicits = [m for m in map(_mod_line, seq(item.get("explicits"))) if m]
    base = str(item.get("base") or "").strip()
    title = _title(item).strip() or base
    rarity = _rarity(item) if _rarity(item) in ("UNIQUE", "RELIC") else "RARE"
    lines = [f"Rarity: {rarity}"] + [line for line in (title, base) if line]
    if item.get("itemLevel"):
        lines.append(f"Item Level: {item['itemLevel']}")
    lines.append(f"Implicits: {len(implicits)}")
    return "\n".join(lines + implicits + explicits)


def rare_text(item: dict) -> str:
    """PoB paste text for an items_list(detail=True) rare (see ``item_paste``)."""
    return item_paste({**item, "rarity": "RARE"})


def tagged_lines(item: dict, *tags: str) -> list[str]:
    """The item's mod lines carrying one of the PoB ``tags`` (``crafted``, ``enchant``), without the tag."""
    lines = [m for m in map(_mod_line, [*seq(item.get("enchants")), *seq(item.get("implicits")), *seq(item.get("explicits"))]) if m]
    prefixes = tuple(f"{{{tag}}}" for tag in tags)
    return [line.split("}", 1)[1] for line in lines if line.startswith(prefixes)]


def _exact(rows: list[dict], name: str) -> list[dict]:
    wanted = fold_name(name).strip().lower()
    return [row for row in rows if fold_name(row.get("name")).strip().lower() == wanted]


def _closest_gem(rows: list[dict], level: int, quality: int) -> dict | None:
    def distance(row: dict) -> tuple:
        return (
            abs((row.get("gemLevel") or 0) - level),
            abs((row.get("gemQuality") or 0) - quality),
            bool(row.get("corrupted")),
            row["chaos"],
        )

    return min(rows, key=distance) if rows else None


def _norm(text: Any) -> str:
    return " ".join(fold_name(text).lower().split())


def _variant_text(item: dict) -> str:
    variants, selected = seq(item.get("variants")), item.get("selectedVariant")
    label = variants[selected - 1] if isinstance(selected, int) and 0 < selected <= len(variants) else ""
    lines = [label] + [str(line) for key in ("implicits", "explicits") for line in seq(item.get(key))]
    return _norm(" \n ".join(lines))


def _variant_parts(variant: Any) -> list[str]:
    return [part for part in (_norm(bit) for bit in str(variant or "").split(",")) if part]


def _mentions(text: str, part: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(part)}(?!\w)", text) is not None


def _unique_rows(rows: list[dict], item: dict, links: int) -> tuple[list[dict], bool]:
    """poe.ninja rows for this unique's links and variant, and whether that variant is certain."""
    wanted = links if links >= 5 else 0
    pool = [row for row in rows if (row.get("links") or 0) == wanted] or rows
    variants = {row.get("variant") for row in pool}
    if len(variants) <= 1:
        return pool, True
    text = _variant_text(item)
    scores = {v: len(parts) for v in variants if (parts := _variant_parts(v)) and all(_mentions(text, p) for p in parts)}
    if scores:
        best = [v for v, score in scores.items() if score == max(scores.values())]
        return [row for row in pool if row.get("variant") in best], len(best) == 1
    labels = seq(item.get("variants"))
    selected = item.get("selectedVariant")
    current = not labels or (isinstance(selected, int) and 0 < selected <= len(labels)
                             and _norm(labels[selected - 1]).startswith("current"))
    if None in variants and current:
        return [row for row in pool if row.get("variant") is None], True
    return pool, False


def _total(entries: list[dict], per_divine: float) -> dict:
    total = sum(entry["chaos"] for entry in entries)
    return {"chaos": round(total, 1), "divine": round(total / per_divine, 2)}


class Ledger:
    """Priced and unpriced entries of a build estimate, with totals per kind.

    Entries for ``side_slots`` (weapon swap, hidden grafts) are reported under ``excludedSlots``, outside the total.
    """

    def __init__(self, per_divine: float, side_slots: set[str] | None = None):
        self.per_divine = per_divine
        self.priced: list[dict] = []
        self.unpriced: list[dict] = []
        self.uncertain: list[tuple[float, float]] = []
        self.side_slots = set(side_slots or ())
        self.failures: list[str] = []
        self.failed_kinds: set[str] = set()

    def add(self, kind: str, where: str, name: str, chaos: float, **extra: Any) -> None:
        entry = {"kind": kind, "for": where, "name": name, "chaos": round(chaos, 2), "divine": round(chaos / self.per_divine, 3)}
        self.priced.append({**entry, **{key: value for key, value in extra.items() if value not in (None, [], "")}})

    def skip(self, where: str, name: str, reason: str, **extra: Any) -> None:
        self.unpriced.append({"for": where, "name": name, "reason": reason, **{k: v for k, v in extra.items() if v}})

    def fail(self, kind: str, message: str) -> None:
        """A whole section (``unique``, ``gem`` ...) that could not be priced."""
        self.failed_kinds.add(kind)
        self.failures.append(message)

    def ambiguous(self, where: str, name: str, rows: list[dict], **extra: Any) -> None:
        """A unique whose poe.ninja variant is unknown: a price range in unpriced, kept out of the totals."""
        low, high = min(row["chaos"] for row in rows), max(row["chaos"] for row in rows)
        self.uncertain.append((low, high))
        variants = sorted({str(row.get("variant")) for row in rows if row.get("variant")})
        self.unpriced.append({
            "for": where, "name": name, "variantUncertain": True,
            "reason": "several poe.ninja variants match this unique; the range is not counted in the total",
            "chaosMin": round(low, 2), "chaosMax": round(high, 2),
            "divineMin": round(low / self.per_divine, 3), "divineMax": round(high / self.per_divine, 3),
            "variants": variants[:VARIANT_LIST_LIMIT], **{k: v for k, v in extra.items() if v},
        })

    def summary(self) -> dict:
        priced = [entry for entry in self.priced if entry["for"] not in self.side_slots]
        unpriced = [entry for entry in self.unpriced if entry["for"] not in self.side_slots]
        by_kind: dict[str, float] = {}
        for entry in priced:
            by_kind[entry["kind"]] = round(by_kind.get(entry["kind"], 0.0) + entry["chaos"], 2)
        kinds = {str(entry["kind"]) for entry in unpriced if entry.get("kind")} | self.failed_kinds
        out = {
            "total": _total(priced, self.per_divine),
            "byKind": by_kind,
            "priced": priced,
            "unpriced": unpriced,
            "coverage": {"priced": len(priced), "unpriced": len(unpriced), "excludedKinds": sorted(kinds)},
            "complete": not unpriced and not self.failures,
        }
        if self.uncertain:
            low, high = sum(pair[0] for pair in self.uncertain), sum(pair[1] for pair in self.uncertain)
            out["uncertainRange"] = {
                "chaosMin": round(low, 1), "chaosMax": round(high, 1),
                "divineMin": round(low / self.per_divine, 2), "divineMax": round(high / self.per_divine, 2),
            }
        side = [entry for entry in self.priced if entry["for"] in self.side_slots]
        side_unpriced = [entry for entry in self.unpriced if entry["for"] in self.side_slots]
        if side or side_unpriced:
            out["excludedSlots"] = {"total": _total(side, self.per_divine), "priced": side, "unpriced": side_unpriced}
        return out
