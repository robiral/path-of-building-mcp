# Crafting: corrupted, synthesised, essence, veiled, bench, Delve and Incursion mods

Rare gear gets its best lines from sources outside normal prefixes and suffixes. This guide lists the ones that
matter for builds, with values from PoB's mod data (`ModCorrupted.lua`, `ModSynthesis.lua`, `ModVeiled.lua`,
`ModMaster.lua`, `ModDelve.lua`, `ModItemExclusive.lua`, essence data). Only mods that can still roll (positive
weight) are listed. `guide('gear')` covers rare tiers, flasks and jewels; `guide('layering')` shows which of
these lines finish a defensive layer.

## How to put them on an item
- `search_mods` searches four sources: natural, crafted (bench), essence and veiled. Use `source` to filter, and
  `base`, `affix_type` and `influences` to see what a base can roll.
- `craft_rare` takes the bench (`crafted:`), `essence:`, `veiled:` and `beastcraft:` sources in `mods`, plus
  `sockets`, `eldritch` and `corrupted_implicits`; `modify_item` adds the same to an equipped item (and
  `crafted_mod`, `anoint`, `quality`, `remove_lines`), and `equip_unique` takes `seed`, `foulborn`, `vestigial` and
  `anoint` for uniques.
- Synthesised implicits, Delve and Incursion lines are not in `search_mods`: write them into the item text you
  pass to `equip_item` (one line per mod; implicits go above the separator, see `guide('items')`).
- Check every pasted line afterwards with `unsupported_mechanics`; a line PoB cannot parse is silently ignored.

## Corrupted implicits (Vaal Orb)
| Slot | Notable implicit |
|---|---|
| Amulet, body armour, shield | +1% to all maximum Resistances (ilvl 80) |
| Boots / gloves / helmet, and rings | +1 to Maximum Endurance / Frenzy / Power Charges (ilvl 75) |
| Amulet | You can apply an additional Curse (ilvl 60) |
| Amulet | (20-30)% increased Aura Effect of one aura (Wrath, Anger, Hatred, Determination, Discipline, Grace, Malevolence, Zealotry, Pride, Purity of Elements) |
| Ring | (20-30)% increased Mana Reservation Efficiency of one of those auras; (20-25)% increased Mana Cost Efficiency; +(15-20)% Global Critical Strike Multiplier |
| Ring, belt | Bleeding cannot be inflicted on you; Cannot be Ignited; Cannot be Poisoned |
| Boots, gloves, body armour, shield | +1 to Level of Socketed Gems |
| Any armour | +2 to Level of Socketed Aura / Curse / Minion / AoE / Projectile / Duration / Warcry / Trap or Mine Gems; (4-6)% increased maximum Life or Energy Shield |
| Helmet | Socketed Skill Gems get a 90% Cost & Reservation Multiplier; +2 to Level of Socketed Fire / Cold / Lightning / Physical / Chaos Gems |
| Boots / gloves / helmet, shield | +2% to maximum Fire / Cold / Lightning Resistance |
| Body armour | You take 50% reduced Extra Damage from Critical Strikes |
| Shield | Glancing Blows; Versatile Combatant; +1% to maximum Chance to Block Attack Damage |
| Gloves | Curse Enemies with (a curse) on Hit; +(0.5-0.8)% to Spell or Attack Critical Strike Chance |
| Belt | (6-10)% increased maximum Life; (8-10)% increased maximum Energy Shield; crit chance and multiplier during any Flask Effect |

Corrupted jewels: regular jewels can roll Corrupted Blood, Hinder, Maim and Silence immunity, (5-7)% increased
effect of non-damaging ailments, (4-5)% increased area of effect, (8-10)% increased critical strike chance,
(4-5)% increased damage, 2% increased reservation efficiency, 1% penetration, (10-15)% chance to ignore enemy
physical damage reduction, (20-25)% reduced duration or effect of ailments on you and (20-25)% reduced effect of
curses on you. Abyss jewels add (20-25)% chance to avoid ignite, freeze, shock, poison, bleeding or stun. No
corrupted jewel rolls shock avoidance on a regular jewel.

## Synthesised implicits
Synthesis implicits stack by memory count: maximum life (5-6% / 7-8%), maximum energy shield %, physical
damage taken as elemental (7-10%) or chaos (5-8%), (6-10)% mana reservation efficiency, ailment avoidance and
(12-14)% increased spell damage per 500 maximum mana. They are pasted as implicits.

## Deafening essences
Essences force one mod; Deafening is the highest tier. The essence list in PoB: Anger, Anguish, Contempt,
Delirium, Doubt, Dread, Envy, Fear, Greed, Hatred, Horror, Hysteria, Insanity, Loathing, Misery, Rage, Scorn,
Sorrow, Spite, Suffering, Torment, Trickery, Woe, Wrath, Zeal (there is no Essence of Desolation). Delirium,
Horror, Hysteria, Insanity and Trickery have no Deafening tier; the other 20 do.
- Torment: belt or boots (56-60)% chance to avoid being shocked; body armour (9-10)% chance to avoid lightning
  hits.
- Suffering: freeze avoidance; Anguish: ignite avoidance (same 56-60% band).
- Loathing: boots (31-35)% chance to avoid elemental ailments; body armour (9-10)% mana reservation efficiency.
- Scorn: boots (31-44)% chance to avoid being stunned.
Use `search_mods(source="essence")` for the rest.

## Veiled mods (Betrayal, unveiled at Jun)
- "Chosen" ring and amulet prefix: +(51-55) to maximum mana with (13-15)% Mana Cost Efficiency, regeneration or
  recoup.
- Elreon's prefix: non-channelling skills have −(10-9) to total mana cost, channelling −4.
- "of the Order" suffixes: minimum charges on rings and amulets; (7-8)% attack and cast speed on amulets and
  quivers.
- Gloves (30-35)% physical damage converted to an element; helmets +2 to Level of Socketed AoE, Projectile or
  Melee Gems; boots (25-30)% movement speed with a second stat; weapon damage over time multiplier +(44-48)
  two-handed or +(24-28) one-handed.
- Veiled Gravicius' and Korell's lines have weight 0, as do the corrupted physical-damage-taken-as implicits:
  do not plan around them.

## Bench crafts
- Non-channelling skills −(7-6) total mana cost (ilvl 81), channelling −3.
- +(31-35) maximum mana with (8-9)% Mana Cost Efficiency (ilvl 72).
- Resistances, attributes and life for open affixes: `search_mods(source="crafted")` lists what each base takes.

## Delve and Incursion (drop-only, paste as text)
PoB stores these affixes with weight 0 (they come from fossils and Incursion temple items, not normal rolls),
so `search_mods` will not offer them; paste them into `equip_item` text.

| Source | Affix | Line |
|---|---|---|
| Delve (Subterranean prefix) | `ModDelve.lua` | You can apply an additional Curse |
| Delve (Subterranean prefix) | `ModDelve.lua` | +1 to maximum number of Spectres |
| Delve (Subterranean prefix) | `ModDelve.lua` | 10% increased Life Reservation Efficiency of Skills |
| Delve (of the Underground suffix) | `ModDelve.lua` | Chaos Resistance is Zero |
| Delve (of the Underground suffix) | `ModDelve.lua` | Corrupted Blood cannot be inflicted on you |
| Delve (of the Underground suffix) | `ModDelve.lua` | +2 to Level of Socketed Aura Gems |
| Delve (of the Underground suffix) | `ModDelve.lua` | 10% chance to deal Double Damage |
| Delve (of the Underground suffix) | `ModDelve.lua` | (15-25)% increased Effect of your Marks |
| Incursion (Xopec's prefix) | `ModExplicit.lua` | +(74-78) to maximum Mana; Non-Channelling Skills have −(8-6) to Total Mana Cost |
| Incursion (of Puhuarte suffix) | `ModExplicit.lua` | +(46-48)% to Fire, Cold or Lightning Resistance; (3-5)% of Physical Damage from Hits taken as that element |
