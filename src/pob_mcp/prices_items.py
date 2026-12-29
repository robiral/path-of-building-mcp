"""Trade items as text: PoB paste text for fetched listings and parsing of PoB or in-game item text."""

from __future__ import annotations

import re
from typing import Any, Literal

from .prices_core import to_chaos

_NON_LOCAL = re.compile(
    r"\b(rings?|amulets?|belts?|vise|sash|obi|hoop|jewels?|talismans?|charms?|mycelium core|flasks?|quivers?"
    r"|tinctures?|\w*grafts?|viscera)\b",
    re.I,
)
_VISCERA = (
    "Scorched Arm", "Severed Rhoa Head", "Sea Witch's Tentacle", "Crustacean's Claw", "Totemic Visage",
    "Skeletal Archer's Arm", "Skeletal Warrior's Leg", "Warden's Arm", "Goatman's Horn", "Mariner's Tricorne",
    "Elemental Essence", "Galvanic Tentacle", "Siren's Tentacle", "Cutthroat's Head", "Golemic Stone",
    "Gargantuan Claws", "Hollowed Skull", "Bonestalker's Ribcage", "Templar Skull", "Arachnid Fangs",
    "Severed Stinger", "Bandit Rogue's Head", "Poacher's Leg", "Cobra Tail", "Bandit Witch's Head", "Arachnid Leg",
    "Vaal Appendage", "Bandit Warrior's Head", "Primate Foot", "Ursine Flesh", "Artificial Appendage",
    "Severed Scythe-hand", "Captain's Leg", "Spined Claws", "Molten Core", "Defaced Bust", "Spectral Hood",
    "Soldier's Head", "Flaming Ribbon", "Statue Leg", "Voidbearer's Leg", "Voltaic Apparatus", "General's Head",
    "Brute's Arm", "Thaumaturge's Head", "Spiked Carapace", "Skeletal Beast Leg", "Scholar's Arm",
    "Aristocrat's Torso", "Despot's Fist", "Vulture's Gut", "Templar Banner", "Pocked Leg", "Pocked Arm",
    "Flesh-fused Lantern", "Carved Haunches", "Blazing Skull", "Gladiator's Heart", "Swordmaster's Blade",
    "Chitinous Leg", "Engorged Eye", "Corrupted Carapace", "Vendigo Claws", "Overseer's Whip", "Justicar's Helm",
    "Flaming Furnace", "Adherent's Crown", "Heretical Tome", "Hallowed Descry", "Skeletal Tail", "Scholar's Leg",
    "Ravenous Skull", "Noble's Head", "Conjoined Hound Head", "Scout's Bow", "Ancestor's Club", "Skeleton Wheel",
    "Osseous Talon", "Flayed Visage", "Bear Head", "Boar Head", "Stag Head", "Arachnid Egg Sac", "Infested Torso",
    "King Crab's Claw", "Calcified Leg", "Wraith Claws", "Infected Leg", "Inquisitor's Claw", "Necromancer's Mask",
    "Ornate Torso", "Devourer's Antenna", "Blackened Lungs", "Construct's Head", "Spider Queen's Head",
    "Dessicated Head", "Hag's Stomach", "Ghostly Claw", "Terrifying Maw", "Armoured Leg", "Blackguard's Leg",
    "Champion's Banner", "Lunar Bow", "Golden Ankh", "Gemling Torso", "Scarecrow's Pitchfork", "Charred Leg",
    "Sun-bleached Breastplate", "Resplendent Sceptre", "Solar Shield", "Crescent Blade", "Smuggler's Hand",
    "Coagulated Essence", "Gelid Fangs", "Desert Sword", "Scorpion Stinger", "Lithic Haunches", "Chimeral Eye",
    "Chaos Golem's Core", "Desert Queen's Crown", "Voltaic Skull", "Flayed Arm", "Inquisitor's Head", "Witch's Head",
    "Hag's Head", "Diseased Wing", "Bloodied Arm", "Prosthetic Leg", "Distended Stomach", "Smouldering Leg",
    "Broken Bust", "Osseous Scythe", "Flaming Goat Hoof", "Maven's Orrery", "Sirus' Head",
    "Incarnation of Dread's Head", "Incarnation of Neglect's Cube", "Incarnation of Fear's Head",
    "Searing Exarch's Descry", "Eater of Worlds' Head", "Elder's Head", "Shaper's Head", "Venarius' Scripture",
    "Minotaur's Head", "Hydra's Head", "Chimera's Head", "Phoenix's Head", "Constrictor's Head", "Purifier's Head",
    "Enslaver's Head", "Eradicator's Head", "Baran's Head", "Veritania's Head", "Drox's Head", "Al-Hezmin's Head",
    "Pit Fighter's Helm", "Lion's Claws", "Bat's Wings", "Nightmarish Book of Depravity",
    "Nightmarish Head of Uhtred", "Nightmarish Core of the Unbreakable", "Nightmarish Wings of Lycia",
    "Nightmarish Wings of Catarina", "Coven Queen's Crown",
)
_VISCERA_NAME = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, _VISCERA)) + r")(?!\w)", re.I)
_ARMOUR = re.compile(
    r"\b(armours?|helmets?|helm|sallet|bascinet|burgonet|circlet|crown|tricorne|hood|pelt|mask|cage|cap|hat"
    r"|plate|chestplate|brigandine|doublet|jacket|coat|garb|vestment|robe|regalia|silks|raiment|vest|tunic|jerkin"
    r"|hauberk|lamellar|ringmail|chainmail|mail|wyrmscale|dragonscale|leather|wrap"
    r"|wyvernscale|mantle|gloves|mitts|gauntlets|gages|bracers|greaves|boots|slippers|shoes|treads|sollerets|sabatons"
    r"|caligae|coif|crest|wreath|shields?|buckler|bundle|golden flame)\b",
    re.I,
)
LocalScope = Literal["weapon", "armour"]
_MARKUP_SET = re.compile(r"<<set:[^>]*>>")
_MARKUP_PAIR = re.compile(r"\[([^\]|]*)\|([^\]]*)\]")
_MARKUP_ONE = re.compile(r"\[([^\]|]*)\]")
_IMPLICIT_CATEGORIES = ("enchant", "scourge", "implicit")
_MOD_KEYS = (
    ("enchantMods", "enchant"),
    ("scourgeMods", "scourge"),
    ("implicitMods", "implicit"),
    ("fracturedMods", "fractured"),
    ("explicitMods", "explicit"),
    ("craftedMods", "crafted"),
    ("crucibleMods", "crucible"),
    ("mutatedMods", "mutated"),
    ("veiledMods", "veiled"),
)
_FRAMES = {0: "Normal", 1: "Magic", 2: "Rare", 3: "Unique", 9: "Relic"}
_INFLUENCES = {
    "shaper": "Shaper Item",
    "elder": "Elder Item",
    "crusader": "Crusader Item",
    "redeemer": "Redeemer Item",
    "hunter": "Hunter Item",
    "warlord": "Warlord Item",
}
_META_KEY = re.compile(
    r"(item class|rarity|item level|quality|sockets|levelreq|level|implicits|unique id|requirements|str|dex|int"
    r"|armour|evasion|evasion rating|energy shield|ward|\w+basepercentile|(physical|elemental|chaos|fire|cold|lightning) damage"
    r"|critical strike chance|attacks per second|weapon range|chance to block|radius|limited to|prefix|suffix|note"
    r"|league|source|stack size|map tier|talisman tier|catalyst|catalystquality|crafted|unreleased|memory strands"
    r"|cluster jewel (skill|node count)|(has |selected )?(alt )?variant( group| two| three| four| five)?"
    r"|allow duplicate variants|(selected )?version|experience)"
)
_FLAGS = frozenset(
    {
        "corrupted", "mirrored", "unidentified", "split", "synthesised item", "fractured item", "searing exarch item", "foil unique",
        "eater of worlds item", *(label.lower() for label in _INFLUENCES.values()),
    }
)


def _non_local(text: str) -> bool:
    return bool(_NON_LOCAL.search(text) or _VISCERA_NAME.search(text))


def local_scope(text: str | None) -> LocalScope | None:
    """``"armour"`` for a helmet, body armour, gloves, boots or shield base (or item class), ``"weapon"`` for any other
    non-jewellery base, None for jewellery, belts, jewels, charms, flasks, quivers, tinctures, grafts, Wickerman viscera
    or no base."""
    if not (text and text.strip()) or _non_local(str(text)):
        return None
    return "armour" if _ARMOUR.search(str(text)) else "weapon"


def local_base(text: str | None) -> bool:
    """True when ``text`` (a base type or item class) names a weapon, armour or shield, whose mods are local."""
    return local_scope(text) is not None


def _clean(text: Any) -> str:
    text = _MARKUP_SET.sub("", str(text or ""))
    return _MARKUP_ONE.sub(r"\1", _MARKUP_PAIR.sub(r"\2", text)).strip()


def item_mods(item: dict) -> list[tuple[str, str]]:
    """``(category, line)`` for every mod line of a trade API item, implicit-like categories first."""
    mods = []
    for key, category in _MOD_KEYS:
        for mod in item.get(key) or []:
            text = mod if isinstance(mod, str) else mod.get("description") if isinstance(mod, dict) else None
            mods += [(category, _clean(line)) for line in str(text or "").split("\n") if line.strip()]
    return mods


def _sockets(item: dict) -> str:
    sockets = [socket for socket in item.get("sockets") or [] if isinstance(socket, dict)]
    out = ""
    for index, socket in enumerate(sockets):
        out += str(socket.get("sColour") or "W")[:1]
        if index + 1 < len(sockets):
            out += "-" if sockets[index + 1].get("group") == socket.get("group") else " "
    return out


def _links(item: dict) -> int:
    groups: dict = {}
    for socket in item.get("sockets") or []:
        if isinstance(socket, dict):
            groups[socket.get("group")] = groups.get(socket.get("group"), 0) + 1
    return max(groups.values(), default=0)


def _quality(item: dict) -> int | None:
    for prop in item.get("properties") or []:
        if isinstance(prop, dict) and prop.get("name") == "Quality" and prop.get("values"):
            digits = re.search(r"\d+", str(prop["values"][0][0]))
            return int(digits.group(0)) if digits else None
    return None


def item_text(item: dict) -> str:
    """A trade API item as Path of Building paste text (for equip_item / compare_items)."""
    rarity = str(item.get("rarity") or _FRAMES.get(item.get("frameType"), "Normal"))
    lines = [f"Rarity: {rarity.upper()}"]
    if _clean(item.get("name")):
        lines.append(_clean(item.get("name")))
    lines.append(_clean(item.get("typeLine")))
    if item.get("identified") is False:
        lines.append("Unidentified")
    influences = item.get("influences") or {}
    lines += [label for key, label in _INFLUENCES.items() if influences.get(key)]
    quality = _quality(item)
    if quality:
        lines.append(f"Quality: {quality}")
    sockets = _sockets(item)
    if sockets:
        lines.append(f"Sockets: {sockets}")
    if item.get("ilvl"):
        lines.append(f"Item Level: {item['ilvl']}")
    mods = item_mods(item)
    implicits = [(category, text) for category, text in mods if category in _IMPLICIT_CATEGORIES]
    lines.append(f"Implicits: {len(implicits)}")
    for category, text in implicits + [(c, t) for c, t in mods if c not in _IMPLICIT_CATEGORIES]:
        lines.append((f"{{{category}}}" if category not in ("implicit", "explicit") else "") + text)
    if item.get("corrupted"):
        lines.append("Corrupted")
    return "\n".join(lines)


def listing_summary(entry: dict, rates: dict | None) -> dict:
    """One fetched trade result; never copies ``listing.account`` or ``listing.whisper`` (character names)."""
    listing = entry.get("listing") or {}
    item = entry.get("item") or {}
    price = listing.get("price") or {}
    chaos = to_chaos(price.get("amount"), price.get("currency"), rates)
    per_divine = (rates or {}).get("chaosPerDivine")
    return {
        "price": {"amount": price.get("amount"), "currency": price.get("currency")},
        "chaos": round(chaos, 2) if chaos is not None else None,
        "divine": round(chaos / per_divine, 3) if chaos is not None and per_divine else None,
        "name": _clean(item.get("name")) or None,
        "base": _clean(item.get("typeLine")),
        "itemLevel": item.get("ilvl"),
        "corrupted": bool(item.get("corrupted")),
        "fractured": bool(item.get("fractured")),
        "synthesised": bool(item.get("synthesised")),
        "links": _links(item),
        "influences": sorted(key for key, value in (item.get("influences") or {}).items() if value),
        "listedAt": listing.get("indexed"),
        "mods": [text + ("" if category == "explicit" else f" ({category})") for category, text in item_mods(item)],
        "itemText": item_text(item),
    }


def parse_item_text(text: str) -> dict:
    """Split PoB or in-game item text into rarity, name, base, ``local`` (weapon/armour), ``localScope`` (see
    ``local_scope``) and ``(category, line)`` mods."""
    rarity, item_class, header, mods = None, "", [], []
    implicits_left = 0
    lines = text.replace("\r", "").split("\n")
    for index, raw in enumerate(lines):
        line = raw.strip()
        if not line or line.startswith("--------") or line.startswith("("):
            continue
        key = line.split(":", 1)[0].strip().lower() if ":" in line else None
        if key == "rarity":
            rarity = line.split(":", 1)[1].strip().upper()
        elif key == "item class":
            item_class = line.split(":", 1)[1].strip()
        elif key == "implicits":
            digits = re.search(r"\d+", line)
            implicits_left = int(digits.group(0)) if digits else 0
        elif (key is not None and _META_KEY.fullmatch(key)) or line.lower() in _FLAGS or line.startswith("Requires "):
            continue
        elif rarity and not mods and len(header) < (2 if rarity in ("RARE", "UNIQUE", "RELIC") else 1):
            header.append(line)
        elif (rarity == "MAGIC" and len(header) == 1 and not mods and lines[index - 1].strip() == header[0]
              and index + 1 < len(lines) and (lines[index + 1].strip().lower().startswith("item level:")
                                             or lines[index + 1].strip() in _INFLUENCES.values())):
            header.append(line)
        else:
            mods.append(("implicit" if implicits_left > 0 else "explicit", line))
            implicits_left = max(0, implicits_left - 1)
    two_lines = len(header) == 2
    local = not _non_local(" ".join(header + [item_class]))
    return {
        "rarity": rarity,
        "name": header[0] if two_lines else None,
        "base": header[1] if two_lines else (header[0] if rarity == "NORMAL" and header else None),
        "local": local,
        "localScope": (local_scope(" ".join(header[-1:] + [item_class])) or "weapon") if local else None,
        "mods": mods,
    }
