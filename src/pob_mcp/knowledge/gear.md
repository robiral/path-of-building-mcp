# Gear: crafting requests, flasks, tinctures, cluster and unique jewels, anoints and slot-by-slot rares

Checked against PoB 3.30 data (PoB Community v2.69.1). Item text format is in guide('items'), jewel sockets and
radius rules in guide('tree'), prices in guide('economy').

## How craft_rare matches requests
- Parameters: `base`, `mods`, `item_level` (default 84), `influences`, `roll` (0-1), `tier` (1 = best tier at the
  item level), `rarity` (`"rare"` or `"magic"`), `quality`, `name`, `enchants` (a list), `cluster`, `passives`,
  `equip`, `slot`, `sockets` (e.g. `"B-B-B-B-B-B"`), `eldritch` (`"exarch: words"`, `"eater 5: words"`) and
  `corrupted_implicits`. There is no implicits parameter for other lines: synthesis implicits go into
  `equip_item` text (see the last section).
- `modify_item(slot=...)` edits an equipped item in place: `anoint`, `quality`, `sockets`, `eldritch`,
  `crafted_mod`, `corrupted_implicits`, `foulborn`, `seed` or `remove_lines`; corrupted items accept only
  `remove_lines`. `equip_unique` takes `seed`, `foulborn`, `vestigial`, `anoint`, `sockets` and
  `corrupted_implicits` on the way in.
- Each word of a request must appear in the mod text (numbers read as `#`) or its group; when several mods match,
  the shortest wording wins. Affix names never match: `Alchemist's`, `Flagellant's` or `of the Owl` find nothing.
  Ask with mod text such as `"reduced Duration"`, `"Charges when you are Hit"`, `"reduced Effect of Curses"`.
- Shortest-match trap: `"increased effect"` on a utility flask picks the suffix `(56-60)% increased Armour during
  Effect`; ask for `"reduced Duration"` to get the prefix `(23-27)% reduced Duration / 25% increased effect`.
  Always read `picks` and `skipped`.
- A number in the request (`"+40% to Fire Resistance"`) pins the best tier whose range reaches it and the roll.
  `crafted:`, `essence:`, `veiled:` and `beastcraft:` choose the mod source (`beastcraft: Aspect of the Cat` or a
  Pantheon Aspect such as `beastcraft: Aspect of Arakaali`; `craftCheck` accepts both).
- Mods with spawn weight 0 are refused ("no natural mod ... matches"); `search_mods(base=..., source="natural")`
  shows `weight`. `craftCheck` validates explicit mods on non-cluster rare and magic items (implicits and
  enchants never make an item illegal; cluster jewels are not checked by `craftCheck`).

## Flasks (magic only)
Flasks and tinctures need `rarity="magic"` (one prefix, one suffix). `ModMaster` has no flask or tincture bench
crafts, so `crafted:` always fails on them. Quality defaults to 20.

| Utility base | Effect while active | Notes |
|---|---|---|
| Granite / Jade | +1500 Armour / +1500 Evasion Rating | 6s |
| Basalt / Stibnite | 20% more Armour / 20% more Evasion Rating | 8s; taunt / Smoke Cloud on use |
| Quartz | +10% chance to Suppress Spell Damage, Phasing | 6s |
| Quicksilver / Silver | 40% increased Movement Speed / Onslaught | 6s |
| Diamond | 100% increased Global Critical Strike Chance | 6s, 20 of 40 charges |
| Amethyst | +35% Chaos Resistance | 6.5s |
| Ruby / Sapphire / Topaz | +40% to that resistance and +5% to its maximum | 8s |
| Bismuth | +35% all Elemental Resistances | 8.5s |
| Sulphur | 40% increased Damage | Consecrated Ground on use |
| Corundum / Iron | Stun Threshold and stun immunity after a stun / +200 Ward | Iron restores Ward on use |

Life flasks: `Divine Life Flask` (2400 over 3.5s, level 60) and `Eternal Life Flask` (2080 over 2s, level 65).

Request words that work (top tier at item level 84):
- Utility prefixes: `"reduced Duration"` (25% increased effect), `"increased Duration"` (36-40)%, `"reduced
  Charges per use"` (26-28)%, `"Charges when you are Hit"` (3 charges), `"Charge Recovery"` (46-50)%,
  `"Maximum Charges"` +(32-35).
- Utility suffixes: `"Armour during Effect"` / `"Evasion Rating during Effect"` (56-60)%, `"Movement Speed during
  Effect"`, `"Critical Strike Chance during Effect"` (50-55)%, `"reduced Effect of Curses"` (60-65)%, and the
  immunity family `"Immunity to Bleeding"` (Iguana), `"Immunity to Freeze"` (Penguin), `"Immunity to Shock"`
  (Eel), `"Immunity to Ignite"` (Starfish, removes Burning), `"Immunity to Poison"` (Opossum); each costs
  (35-39)% less Duration.
- Life prefixes: `"Instant Recovery"` (Seething), `"Recovery when on Low Life"` (Panicked), `"increased Recovery
  rate"` (Catalysed). Life suffixes: `"Immunity to Bleeding"` (Assuaging), `"Immunity to Freeze"` (Thawing),
  `"Removes Curses"` (Warding).
- Weight-0 legacy suffixes cannot roll in 3.30: Attack Speed and Cast Speed during Effect, `of Staunching`,
  `of Heat`, `of Dousing`, `of Grounding`, `of Curing`, `of Gluttony`. Use `Assuaging` on life flasks and
  `Iguana`/`Penguin`/`Eel`/`Starfish`/`Opossum` on utility flasks instead.

Enchants go in `enchants`. Instilling: `"Used when Charges reach full"`, `"Used when an adjacent Flask is used"`,
`"Reused at the end of this Flask's effect"`, `"Used when you Hit a Rare or Unique Enemy, if not already in
effect"` and others. Enkindling takes two entries, the bonus and its drawback, e.g.
`enchants=["25% reduced Charges per use", "Gains no Charges during Effect"]`. PoB parses neither enchant kind
nor "Charges when Hit": model uptime with `set_flask_active`.

```
craft_rare(base="Granite Flask", rarity="magic", mods=["reduced Duration", "Immunity to Bleeding"], enchants=["Used when Charges reach full"])
craft_rare(base="Divine Life Flask", rarity="magic", mods=["Instant Recovery", "Immunity to Bleeding"])
craft_rare(base="Quicksilver Flask", rarity="magic", mods=["Charges when you are Hit", "Movement Speed during Effect"])
craft_rare(base="Quartz Flask", rarity="magic", mods=["increased Duration", "reduced Effect of Curses"])
craft_rare(base="Silver Flask", rarity="magic", mods=["reduced Charges per use", "Immunity to Shock"])
```

Unique flasks (current variants): `Progenesis` (Amethyst, Uber Maven: 25% of life loss from hits during effect
taken over 4 seconds), `Taste of Hate` (Sapphire v5: (20-30)% of Fire and Lightning Damage from Hits taken as Cold,
Physical as Extra Cold), `Bottled Faith` (Sulphur: consecrated ground with damage taken and crit chance),
`Dying Sun` (Ruby: 2 additional Projectiles, area), `Oriath's End` (Bismuth, Uber Sirus), `Rumi's Concoction`
(Granite: attack and spell block), `Wine of the Prophet` (Gold: random Divination buff), `Cinderswallow Urn`
(Silver: ignited enemies take increased damage), `Atziri's Promise` (Amethyst: extra chaos, chaos leech),
`Sin's Rebirth` (Stibnite: Unholy Might), `Kiara's Determination` (Silver: freeze, chill, curse and stun
immunity). Belt synergies: `The Tides of Time` (Uber Shaper; flasks applied to you have 25% increased Effect,
100% increased flask recovery) and `Mageblood` (leftmost 2-4 magic utility flasks always active).

Archetype sets: armour/life melee Granite + Basalt + Quicksilver + life flask (Seething/Assuaging) + Jade or
Quartz; evasion/suppress Jade + Quartz + Stibnite + Quicksilver; ES/caster Quicksilver + Quartz + Amethyst + the
resistance flasks your gaps need; crit adds Diamond. Put the immunity suffix you need on the flask with the best
uptime.

## Tinctures (melee weapon attacks only)
Every tincture stat says "with Melee Weapons": bows, spells, unarmed and minions gain nothing. Bases: `Prismatic`
(elemental damage), `Rosethorn` (crit chance), `Ironwood` (stun), `Ashbark` (ignite), `Borealwood` (freeze/chill),
`Fulgurite` (shock), `Poisonberry` (poison), `Blood Sap` (bleed), `Oakbranch` (rage), `Sporebloom` (blind), each
with a mana burn per second and a cooldown. Prefixes: `"increased effect"` (Horticultural (20-22)% needs item level
85), `"reduced Mana Burn"` (24-26)%, Cooldown Recovery. Suffixes: `"Penetrates"` elemental resistances,
`"Critical Strike Multiplier"`, attack speed, damage over time multiplier, chance to ignore physical damage
reduction. Uniques: `The Battle Within`, `Grasping Nightshade`, `Mightblood Ire`, `Sap of the Seasons`,
`Wildfire Phloem`.

```
craft_rare(base="Prismatic Tincture", rarity="magic", mods=["increased effect", "Penetrates"])
```

## Cluster jewels
| Size | Passives | Sockets | Notables | Notes |
|---|---|---|---|---|
| Large | 8-12 | 2 | 3 (two prefix notables + one suffix notable) | jewel affix limit 2 prefixes / 2 suffixes |
| Medium | 4-6 | 1 | 2 (prefixes) | both notables sit at the front |
| Small | 2-3 | 0 | 1 | no socket |

- `"35% increased Effect"` (small passives) needs item level 84; 25% is the lower tier. Take 8-passive Large and
  4-passive Medium unless the small passives scale the build (minion damage, attributes).
- Back-notable rule: PoB sorts the notables by their sort order and fills Large slots 2, 6 and 10; slot 6 is at the
  back. The notable with the middle sort value lands there, so make it the one you can skip. `Martial Prowess` +
  `Fuel the Fight` + `Feed the Fury` puts `Fuel the Fight` at the back; `Widespread Destruction` +
  `Smoking Remains` + `Burning Bright` puts `Smoking Remains` there.
- Large enchants: `Attack Damage`, weapon enchants (`Axe and Sword Damage`, `Bow Damage`, ...),
  `Physical Damage`, `Fire Damage`, `Cold Damage`, `Lightning Damage`, `Chaos Damage`, `Spell Damage`,
  `Elemental Damage`, `Minion Damage`. Top notables: attack `Feed the Fury`, `Fuel the Fight`, `Drive the Destruction`,
  `Martial Prowess`, `Heavy Hitter`; physical `Iron Breaker`, `Master the Fundamentals`, `Force Multiplier`;
  elemental `Prismatic Heart`, `Widespread Destruction`, `Burning Bright`, `Smoking Remains`, `Deep Chill`,
  `Storm Drinker`, `Thunderstruck`; chaos `Dark Ideation`, `Overwhelming Malice`, `Unholy Grace`; spell
  `Practiced Caster`, `Arcane Heroism`, `Thaumophage`; minion `Renewal`, `Vicious Bite`.
- Medium enchants: `Damage over Time` (`Wasting Affliction`, `Haemorrhage`), `Fire Damage over Time`
  (`Burning Bright`, `Cooked Alive`), `Critical Chance` (`Pressure Points`, `Quick Getaway`),
  `Damage while you have a Herald` (`Endbringer`, `Agent of Destruction`), plus Projectile, Area, Exerted Attack, Totem, Trap and
  Mine, Brand, Channelling Skill and Flask Duration enchants. Avoid the `Aura Effect (Legacy)` and `Curse Effect
  (Legacy)` enchants.
- Small enchants: `Life` (`Fettle`), `Chance to Suppress Spell Damage` (`Untouchable`, `Aerialist`), `Armour`
  (`Prismatic Carapace`), `Energy Shield` (`Will Shaper`), `Chaos Resistance` (`Born of Chaos`),
  `Chance to Block Attack Damage` (`Rote Reinforcement`), `Reservation Efficiency` (`Introspection`),
  `Curse Effect` (`Evil Eye`).
  Strength/Dexterity/Intelligence enchants are unique-only.

```
craft_rare(base="Large Cluster Jewel", cluster="Attack Damage", passives=8, mods=["Feed the Fury", "Fuel the Fight", "Martial Prowess"])
craft_rare(base="Large Cluster Jewel", cluster="Fire Damage", passives=8, mods=["Burning Bright", "Smoking Remains", "Widespread Destruction"])
craft_rare(base="Large Cluster Jewel", cluster="Chaos Damage", passives=8, mods=["Dark Ideation", "Overwhelming Malice", "Unholy Grace"])
craft_rare(base="Large Cluster Jewel", cluster="Minion Damage", passives=12, mods=["35% increased Effect", "Renewal", "Vicious Bite"])
craft_rare(base="Medium Cluster Jewel", cluster="Critical Chance", passives=4, mods=["Pressure Points", "Quick Getaway"])
craft_rare(base="Small Cluster Jewel", cluster="Life", passives=2, mods=["Fettle"])
```

## Timeless and unique jewels
`equip_unique` rolls a timeless seed at the middle of its range; pass `equip_unique(name=..., seed=12345,
conqueror=...)` or `modify_item(seed=...)` for an exact seed, or write the jewel with `equip_item` (e.g.
`Commanded leadership over 12345 warriors under Kaom`).

| Jewel | Seeds | Conquerors (keystone) |
|---|---|---|
| Lethal Pride (Karui) | 10000-18000 | Kaom, Rakiata, Akoya |
| Brutal Restraint (Maraketh) | 500-8000 | Asenath, Nasima, Balbala |
| Glorious Vanity (Vaal) | 100-8000 | Doryani, Xibaqua, Mazcotl |
| Elegant Hubris (Eternal) | 2000-160000 | Cadiro, Victario, Caspiro |
| Militant Faith (Templar) | 2000-10000 | Avarius, Dominus, Maxarius |
| Heroic Tragedy (Kalguuran) | 100-8000 | Vorana (Black Scythe Training), Uhtred (Celestial Mathematics), Medved (The Unbreaking Circle) |
| Abyss timeless jewels | 100-8000 | `Festering Vengeance` Tecrod (Overwhelming Hate), `Extinguishing Grasp` Ulaman (Weighted Exchange), `Baleful Dominion` Kurgal (Reconstructed Essence), `Destructive Aspiration` Amanamu (The Loyal Few), `Reclaimed Malevolence` Zorath (vendor recipe) |

Build-defining uniques (exact PoB names):
- `Watcher's Eye`: `variant` picks one aura mod; add the second and third with `extra_mods`. Key lines: Precision
  crit multiplier, Anger/Hatred/Wrath penetration, Malevolence damage over time multiplier, Zealotry crit
  penetration, Grace/Haste suppression, Determination physical damage reduction, Discipline spell block,
  Clarity mana as extra energy shield.
- `Forbidden Flame` + `Forbidden Flesh`: matching variants `(Class) Notable` allocate an ascendancy notable.
- `Impossible Escape` (keystone variant), `Thread of Hope` (ring size variants), `Intuitive Leap`,
  `Unnatural Instinct`: radius allocation without connection.
- `The Light of Meaning` (one stat added to every passive in radius) and `That Which Was Taken`.
- `Stormshroud` and `Firesong` (ailment avoidance rules), `Ancestral Vision` (suppression also avoids elemental
  ailments), `Bloodnotch` + `Immutable Force` (stun-recovery builds), `Rational Doctrine`,
  `The Balance of Terror` (curse-cast mods), `Megalomaniac` (Medium cluster with chosen notables), `Emperor's Might`,
  `Emperor's Wit`, `Emperor's Cunning`, `Emperor's Mastery`, `Putrid Seed` (grows four random passives when
  anointed, shaped by the oils).
- Ghastly Eye and other Abyss jewels: life prefix up to +(36-40), single resistances +(12-15)%, minion attack
  and cast speed.

## Anoints
`search_anoints` returns notables with a recipe; keystones cannot be anointed. Oils from cheap to dear: Clear,
Sepia, Amber, Verdant, Teal, Azure, Indigo, Violet, Crimson, Black, Opalescent, Silver, Golden; the 3.30 Prismatic
Oil appears in 33 recipes.
- Cheap (Azure or lower): `Cloth and Chain` (Clear, Clear, Azure), `Instinct` (Sepia, Sepia, Azure), `Quickstep`
  (Amber, Amber, Verdant), `Arsonist`, `Executioner`, `Martial Experience`, `Elemental Focus`, `Robust`.
- Mid (Violet to Opalescent): `Vampirism` (Amber, Teal, Violet), `Freedom of Movement`, `Practical Application`,
  `Divine Fury`, `Annihilation`, `Corruption`, `Holy Dominion`, `Melding`, `Tireless` (Opalescent x3).
- Endgame (Silver/Golden): `Whispers of Doom` (Golden x3), `Constitution` (Teal, Violet, Golden),
  `Heart of the Warrior`, `Discipline and Training`, `Thick Skin`, `Cruel Preparation`, `Sovereignty` (Silver x3),
  `Influence`, `Charisma`, `Malicious Intent` (+1 curse), `Measured Fury`, `Fervour`.
- Prismatic: `Tranquility`, `Tenacity`, `Crusader`, `Heart of Darkness` (Prismatic, Violet, Violet),
  `Force of Darkness`, `Cleansed Thoughts`, `Aspect of Stone`, `Legacy of the Wilds`.

## Slot-by-slot rares and eldritch implicits
3.30 life tiers are far higher than older guides: Ring Virile +(100-114), Amulet/Gloves/Boots Athlete's
+(115-129), Helmet/Belt/Quiver Fecund +(130-144), Shield Vigorous +(145-159), Body Armour Prime +(175-189), each
the best tier at item level 86. Resistances top at +(46-48)% (item level 84); chaos at +(31-35)%.
- Helmet: life, %ES, resistances; essences of Greed (life) or Horror/Delirium for gem mods.
- Body Armour: life, resistances; bench 3% additional physical damage reduction or suppression.
- Gloves: attack speed (14-16)%, accuracy; Zeal essence for attack speed.
- Boots: movement speed 35% (item level 86), suppression; bench (20-24)% movement speed.
- Belt: life, armour, flask effect (10-12)%; Ring: life, all resistances, cast or attack speed.
- Amulet: +1 to Level of all Skill Gems, crit or damage over time multiplier, attributes, then an anoint.

| Budget | `craft_rare` settings | Content |
|---|---|---|
| League start | `item_level=68-75`, `tier=3`, `roll=0.3` | life + two resistances + one bench craft |
| Low | `item_level=84`, `tier=2` | essence mod + life + resistances |
| Medium | `tier=1` or `2` | one build mod (movement speed, suppression, +1 gems), lesser/greater eldritch implicits |
| High | `item_level=86`, `tier=1` | fractured/influenced bases, exceptional eldritch implicits |

```
craft_rare(base="Leather Belt", mods=["maximum Life", "+40% to Fire Resistance", "Cold Resistance", "crafted: Lightning Resistance"], item_level=75, tier=3, roll=0.3)
```

Eldritch implicits come from `craft_rare(eldritch=[...])` or `modify_item(eldritch=[...])`, or as item text:
write `{exarch}` / `{eater}` lines under `Implicits:` and pass the text to `equip_item` (or `compare_items`):
```
Implicits: 2
{exarch}+1% to all maximum Resistances
{eater}+(15-16)% to all Elemental Resistances
```
Lesser to Exceptional ranges by slot:
- Helmet: exarch cast speed 8-13%, damage taken recouped as life, +1-2% maximum Lightning Resistance, area;
  eater penetration 4-6%, mana reservation efficiency 7-12%, spell or attack damage.
- Body Armour: exarch +1-2% all maximum resistances or +1-3% one, flasks applied to you 6-17% effect, aura
  effect, charges every 15-10 seconds; eater +5-16% all elemental resistances, block 5-10%, aura effect.
- Gloves: exarch attack speed 8-13%, damage over time multipliers, Strike skills target more enemies; eater
  +5-10% suppression, exposure, conversion, chance to ignore physical damage reduction.
- Boots: exarch movement speed 5-10%, action speed 4-6%, single resistances; eater physical as extra element
  4-6%, elemental ailment avoidance, cooldown recovery.
