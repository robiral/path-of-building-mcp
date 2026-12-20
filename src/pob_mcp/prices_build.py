"""Build cost estimate and league report behind the price tools. No MCP imports: clients are passed in."""

from __future__ import annotations

import os
import re
import statistics
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

from . import net
from .gameinfo import same_league
from .prices import Ninja, Trade
from .prices_core import fold_name
from .prices_ninja import LEAGUE_ENV

RARE_TOLERANCE = 0.15
RARE_SAMPLE = 5
RARE_FETCH = 10
LOOKUP_LIMIT = 50
VARIANT_LIST_LIMIT = 12
UNIQUE_RARITIES = ("UNIQUE", "RELIC")
TAGGED_FLAGS = ("enchant", "crafted", "fractured")
LEAGUE_NOTES = (
    "Prices, trade searches and price_build use currentLeague unless a tool gets league=...",
    "Hardcore, Ruthless and Standard have separate economies; poe.ninja does not track Ruthless leagues.",
    "Solo Self-Found has no trade: plan gear from drops, crafting and vendor recipes (guide 'economy').",
    "Items and mechanics of a league (e.g. Viscera in Covens of Umbra) exist only in that league and"
    " Standard after it ends.",
)

_ANNOTATION = re.compile(r"\s*\[(?:NOT SUPPORTED BY POB|no calculation effect|applied to the passives).*\]$")
_FLAGS = re.compile(r"\s*\(((?:enchant|crafted|fractured|disabled)(?:, (?:enchant|crafted|fractured|disabled))*)\)$")


def seq(value: Any) -> list:
    """``value`` when it is a list, else an empty list."""
    return value if isinstance(value, list) else []


def with_warnings(result: dict, league_warning: str | None, *more: str | None) -> dict:
    """Add ``leagueUnverified`` and a top-level ``warning`` to a tool result when there is anything to say."""
    notes = [note for note in (league_warning, *more) if note]
    if league_warning:
        result["leagueUnverified"] = True
    if notes:
        result["warning"] = " ".join(notes)
    return result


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


def rare_text(item: dict) -> str:
    """PoB paste text for an items_list(detail=True) rare, built from its mod lists (never its raw text).

    A rare without a name uses its base as the name line, so the paste keeps the two header lines it needs.
    """
    implicits = [m for m in map(_mod_line, seq(item.get("enchants")) + seq(item.get("implicits"))) if m]
    explicits = [m for m in map(_mod_line, seq(item.get("explicits"))) if m]
    base = str(item.get("base") or "").strip()
    title = _title(item).strip() or base
    lines = ["Rarity: RARE"] + [line for line in (title, base) if line]
    if item.get("itemLevel"):
        lines.append(f"Item Level: {item['itemLevel']}")
    lines.append(f"Implicits: {len(implicits)}")
    return "\n".join(lines + implicits + explicits)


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


class Ledger:
    """Priced and unpriced entries of a build estimate, with totals per kind."""

    def __init__(self, per_divine: float):
        self.per_divine = per_divine
        self.priced: list[dict] = []
        self.unpriced: list[dict] = []
        self.uncertain: list[tuple[float, float]] = []

    def add(self, kind: str, where: str, name: str, chaos: float, **extra: Any) -> None:
        entry = {"kind": kind, "for": where, "name": name, "chaos": round(chaos, 2), "divine": round(chaos / self.per_divine, 3)}
        self.priced.append({**entry, **{key: value for key, value in extra.items() if value not in (None, [], "")}})

    def skip(self, where: str, name: str, reason: str, **extra: Any) -> None:
        self.unpriced.append({"for": where, "name": name, "reason": reason, **{k: v for k, v in extra.items() if v}})

    def ambiguous(self, where: str, name: str, rows: list[dict]) -> None:
        """A unique whose poe.ninja variant is unknown: a price range in unpriced, kept out of the totals."""
        low, high = min(row["chaos"] for row in rows), max(row["chaos"] for row in rows)
        self.uncertain.append((low, high))
        variants = sorted({str(row.get("variant")) for row in rows if row.get("variant")})
        self.unpriced.append({
            "for": where, "name": name, "variantUncertain": True,
            "reason": "several poe.ninja variants match this unique; the range is not counted in the total",
            "chaosMin": round(low, 2), "chaosMax": round(high, 2),
            "divineMin": round(low / self.per_divine, 3), "divineMax": round(high / self.per_divine, 3),
            "variants": variants[:VARIANT_LIST_LIMIT],
        })

    def summary(self) -> dict:
        total = sum(entry["chaos"] for entry in self.priced)
        by_kind: dict[str, float] = {}
        for entry in self.priced:
            by_kind[entry["kind"]] = round(by_kind.get(entry["kind"], 0.0) + entry["chaos"], 2)
        out = {
            "total": {"chaos": round(total, 1), "divine": round(total / self.per_divine, 2)},
            "byKind": by_kind,
            "priced": self.priced,
            "unpriced": self.unpriced,
        }
        if self.uncertain:
            low, high = sum(pair[0] for pair in self.uncertain), sum(pair[1] for pair in self.uncertain)
            out["uncertainRange"] = {
                "chaosMin": round(low, 1), "chaosMax": round(high, 1),
                "divineMin": round(low / self.per_divine, 2), "divineMax": round(high / self.per_divine, 2),
            }
        return out


def price_uniques(ledger: Ledger, ninja: Ninja, league: str, uniques: list[tuple[str, dict]]) -> None:
    found = ninja.lookup(sorted({_title(item) for _, item in uniques}), league, limit=LOOKUP_LIMIT) if uniques else {}
    for slot, item in uniques:
        title = _title(item)
        rows, certain = _unique_rows(_exact(found.get(title) or [], title), item, _links(item.get("sockets")))
        if not rows:
            ledger.skip(slot, title, "not listed on poe.ninja")
            continue
        if not certain:
            ledger.ambiguous(slot, title, rows)
            continue
        row = min(rows, key=lambda candidate: candidate["chaos"])
        ledger.add("unique", slot, title, row["chaos"], source="poe.ninja", links=row.get("links"),
                   variant=row.get("variant"), lowConfidence=row.get("lowConfidence") or None)


def price_viscera(ledger: Ledger, ninja: Ninja, league: str, viscera: list[tuple[str, dict]]) -> None:
    names = sorted({name for _, item in viscera for name in (_title(item), str(item.get("base") or "")) if name})
    found = ninja.lookup(names, league, item_type="Viscera", limit=LOOKUP_LIMIT) if names else {}
    for slot, item in viscera:
        title, base = _title(item), str(item.get("base") or "")
        rows = _exact(found.get(title) or [], title) or _exact(found.get(base) or [], base)
        if not rows:
            ledger.skip(slot, title, "not listed on poe.ninja")
            continue
        ledger.add("viscera", slot, title, min(row["chaos"] for row in rows), source="poe.ninja")


def _build_gems(skills: dict) -> list[tuple[str, dict]]:
    gems = []
    for group in seq(skills.get("groups")):
        if not isinstance(group, dict) or group.get("source") or group.get("enabled") is False:
            continue
        label = group.get("label") or group.get("displayLabel") or f"group {group.get('index')}"
        gems += [(str(label), gem) for gem in seq(group.get("gems")) if isinstance(gem, dict) and gem.get("enabled") is not False]
    return gems


def _gem_names(gem: dict) -> tuple[str, ...]:
    name = str(gem.get("name") or "")
    return (f"{name} Support", name) if gem.get("support") and not name.endswith(" Support") else (name,)


def price_gems(ledger: Ledger, ninja: Ninja, league: str, skills: dict) -> None:
    gems = _build_gems(skills)
    names = sorted({name for _, gem in gems for name in _gem_names(gem)})
    found = ninja.lookup(names, league, item_type="SkillGem", limit=LOOKUP_LIMIT) if names else {}
    for label, gem in gems:
        level, quality = int(gem.get("level") or 1), int(gem.get("quality") or 0)
        rows = next((hits for name in _gem_names(gem) if (hits := _exact(found.get(name) or [], name))), [])
        row = _closest_gem(rows, level, quality)
        if row is None:
            ledger.skip(label, str(gem.get("name")), "not listed on poe.ninja")
            continue
        exact = row.get("gemLevel") == level and (row.get("gemQuality") or 0) == quality
        ledger.add("gem", label, row["name"], row["chaos"], source="poe.ninja", level=level, quality=quality,
                   matchedVariant=None if exact else row.get("variant") or f"{row.get('gemLevel')}/{row.get('gemQuality') or 0}")


def price_rares(ledger: Ledger, trade: Trade, league: str, rares: list[tuple[str, dict]], include: bool, limit: int) -> None:
    searched = 0
    for slot, item in rares:
        title = _title(item)
        if not include:
            ledger.skip(slot, title, "rare: pass include_rares=true to price it from trade listings")
            continue
        if searched >= limit:
            ledger.skip(slot, title, "rare: rare_limit reached")
            continue
        searched += 1
        try:
            result = trade.search_item_text(league, rare_text(item), RARE_TOLERANCE, RARE_FETCH)
        except Exception as exc:  # noqa: BLE001 - one bad rare must not fail the whole estimate
            ledger.skip(slot, title, f"trade search failed: {exc}")
            continue
        prices = sorted(entry["chaos"] for entry in seq(result.get("listings")) if entry.get("chaos") is not None)[:RARE_SAMPLE]
        if not prices:
            ledger.skip(slot, title, "no trade listings priced in a currency poe.ninja knows", url=result.get("url"))
            continue
        ledger.add("rare", slot, title, statistics.median(prices), source="trade (median of the cheapest listings)",
                   listings=len(prices), url=result.get("url"), unmatched=result.get("unmatched"))


def price_build(ninja: Ninja, trade: Trade, items: dict, skills: dict, league: str | None, include_rares: bool,
                rare_limit: int) -> dict:
    """Price the equipped items and gems of an items_list(detail=True) / skills_list pair."""
    name, warning = ninja.resolve_league_or_unverified(league)
    per_divine = float(ninja.rates(name)["chaosPerDivine"])
    ledger = Ledger(per_divine)
    equipped = [
        (str(entry.get("slot")), entry["item"])
        for entry in seq(items.get("equipped"))
        if isinstance(entry, dict) and isinstance(entry.get("item"), dict)
    ]
    viscera = [(slot, item) for slot, item in equipped if item.get("type") == "Viscera"]
    rest = [(slot, item) for slot, item in equipped if item.get("type") != "Viscera"]
    price_uniques(ledger, ninja, name, [(slot, item) for slot, item in rest if _rarity(item) in UNIQUE_RARITIES])
    price_viscera(ledger, ninja, name, viscera)
    price_gems(ledger, ninja, name, skills)
    price_rares(ledger, trade, name, [(slot, item) for slot, item in rest if _rarity(item) == "RARE"], include_rares, rare_limit)
    for slot, item in rest:
        if _rarity(item) not in UNIQUE_RARITIES + ("RARE",):
            ledger.skip(slot, _title(item), f"{_rarity(item).lower() or 'unknown'} item: price it with trade_search if it matters")
    result = {
        "league": name,
        "pricedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chaosPerDivine": round(per_divine, 2),
        **ledger.summary(),
    }
    return with_warnings(result, warning)


def league_report(ninja: Ninja, pob: dict) -> dict:
    """What league prices default to, which leagues exist, and whether PoB's data matches the live league."""
    override = os.environ.get(LEAGUE_ENV) or None
    report: dict = {
        "currentLeague": None,
        "challengeLeague": None,
        "override": override,
        "tradeLeagues": [],
        "tradeUrl": None,
        "pob": pob,
        "notes": list(LEAGUE_NOTES),
        "warnings": [],
    }
    try:
        report["challengeLeague"] = challenge = ninja.challenge_league()
        report["currentLeague"] = ninja.current_league()
        report["tradeLeagues"] = ninja.trade_leagues()
    except net.NetError as exc:
        challenge = None
        report["currentLeague"] = override.strip() if override else None
        if override:
            report["leagueUnverified"] = True
        report["warnings"].append(
            f"The trade site is unreachable ({exc}), so the live leagues are unknown"
            + ("; POB_MCP_LEAGUE is used as given." if override else "; pass league=... to price tools.")
            + f" This Path of Building models patch {pob.get('patch')} ({pob.get('league')})."
        )
    if report["currentLeague"]:
        report["tradeUrl"] = f"https://www.pathofexile.com/trade/search/{quote(report['currentLeague'])}"
    if challenge == "Standard":
        report["warnings"].append("No challenge league is running on the trade site; prices default to Standard.")
    elif challenge and not same_league(challenge, pob.get("league")):
        report["warnings"].append(
            f"The live challenge league is '{challenge}' but this Path of Building models patch {pob.get('patch')}"
            f" ({pob.get('league')}): new skills, items, tree changes and balance from the new patch are missing."
            " Upgrade pob-mcp or run pob-mcp setup --ref <tag> (untested) and tell the user PoB's numbers may be out"
            " of date."
        )
    return report
