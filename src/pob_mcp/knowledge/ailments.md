# Ailments and damage over time (CalcOffence.lua, Data.lua constants)

Verified against Path of Building Community v2.69.1 (patch 3.30). Inspect with `explain_stat` on `IgniteDPS`,
`BleedDPS`, `PoisonDPS`, `IgniteChance`, `PoisonChance`, `BleedChance`, `ShockChance`, `ShockEffectMod`,
`FreezeDurationMod`, and `get_stats(query="Ignite")` etc.

## Damaging ailments (base values from `data.misc`)
| Ailment | Base damage per second | Base duration | Stacking |
|---|---|---|---|
| Ignite | 90% of the hit's fire damage (eligible types) | 4 s | only the strongest applies (unless "can inflict an additional Ignite") |
| Bleed | 70% of the hit's physical damage | 5 s | strongest only; Crimson Dance allows 8 stacks (no moving bonus, less damage) |
| Poison | 30% of the hit's physical + chaos damage | 2 s | unlimited stacks |

- Ailment base damage comes from the hit **before** enemy resistances and penetration, using modifiers that
  apply to that ailment: generic `Damage`, type damage, "with Ailments"/"over time", the ailment's own
  modifiers (e.g. "increased Burning Damage" for ignite) and the DoT multiplier (`DotMultiplier`,
  `FireDotMultiplier`, `PhysicalDotMultiplier`, `ChaosDotMultiplier`...). "With Hits" modifiers do not apply.
- Conversion lets other damage types contribute (e.g. phys→fire scales ignite); "can ignite with lightning"
  style mods add eligible types.
- Effective DPS against the enemy applies the enemy's resistance for the ailment's damage type (no
  penetration) and "damage taken over time" modifiers.
- Faster ailments ("damage faster") raise DPS and shorten duration; longer duration matters for poison
  stacks (stacks ≈ hits/s × chance × duration) and for maintaining the strongest ignite/bleed.

## Critical strikes and ailments
Crit multiplier does **not** scale ailments. PoB computes the ailment from the hit's damage without the crit
multiplier, then gives ailments from crits a flat +50% damage over time multiplier (`DotMultiplier` with the
`CriticalStrike` condition; minions get +30%). Each ailment is a crit/non-crit weighted average of the two.
- `Perfect Agony` (3.25+ text): damage over time multiplier for ailments is equal to critical strike
  multiplier (it replaces the flat +50%), critical strikes do not deal extra damage, and non-critical strikes
  cannot inflict ailments. Only with it does crit multiplier scale ailments.
- `Critical Strike Affliction` Support: +98% DoT multiplier for ailments from crits at level 20, +0.5% per
  quality (+108% at 20/20). `Haemorrhage` (Bleed cluster notable): +10% DoT multiplier for ailments from crits
  and 30% increased critical strike chance.
- `Elemental Overload`: ailments never count as from crits; with Perfect Agony it disables ailment
  application entirely.

## Bleed, aggravation and multi-stack keystones
- Bleed against a moving enemy deals 200% more (config `conditionEnemyMoving`).
- `Crimson Dance`: you can inflict Bleeding up to 8 times; your Bleeding does not deal extra damage while the
  enemy is moving and cannot be Aggravated; 50% less damage with Bleeding.
- Aggravated bleeding always deals the moving-enemy damage. PoB does **not** parse Gladiator's
  `Jagged Technique` ("Bleeding you inflict is Aggravated") or "chance to Aggravate Bleeding" lines; model
  aggravation by enabling `conditionEnemyMoving`.
- `Voracious Flame` (3.29 keystone): you can inflict an additional Ignite on each enemy, base ignite duration
  is 1 second, 25% less damage with Ignite, and you cannot deal non-fire damage.

## Non-damaging ailments (`data.nonDamagingAilment`)
| Ailment | Default effect in PoB | Range | Duration |
|---|---|---|---|
| Shock | 15% increased damage taken | 5–50% | 2 s |
| Chill | 10% reduced action speed | 5–30% | 2 s |
| Freeze | — | 0.3–3 s duration | — |
| Scorch | −10% elemental resistances | 0–30% | 4 s |
| Brittle | +2% crit chance against | 0–6% | 4 s |
| Sap | 6% less damage dealt | 0–20% | 4 s |

Magnitude scales with hit damage relative to the enemy's ailment threshold; the boss presets raise it (Standard
Boss 488% more, Pinnacle and Uber 404% more; see `guide('bossing')`). In the config: `conditionEnemyShocked` +
`conditionShockEffect`, `conditionEnemyChilled`, `conditionEnemyFrozen`, `conditionEnemyIgnited`,
`conditionEnemyBleeding`, `conditionEnemyPoisoned`, `multiplierPoisonOnEnemy`, `conditionEnemyMoving`, and
`multiplierWitheredStackCount` (6% increased chaos damage taken per stack, 15 stacks, needs a Wither source).

## Supports and curses at level 20 (Data/Skills)
| Gem | Level 20 effect | Gem level requirement |
|---|---|---|
| Deadly Ailments | 44% more damage with ailments, 80% less hit damage | 18 |
| Unbound Ailments | 19% more ailment damage, +54% ailment duration, 54% increased non-damaging ailment effect | 8 |
| Swift Affliction | 39% more damage over time, 25% less skill effect and damaging ailment duration | 31 |
| Burning Damage | 34% more burning damage | 31 |
| Void Manipulation | 34% more chaos damage, deals no elemental damage | 8 |
| Withering Touch | 29% of physical as extra chaos, 25% chance to Wither on hit (2 s) | 38 |
| Ignite Proliferation | ignites spread (radius 20), 24% more ignite damage | 38 |
| Bonechill | 44% increased chill effect, 14% more cold damage, chills add cold damage taken | 38 |
| Rupture | crits that bleed also Rupture: 29% more bleeding damage taken, bleeds expire 25% faster | 38 |
| Critical Strike Affliction | +98% DoT multiplier for ailments from crits | 31 |
| Alchemist's Mark (curse) | Burning Ground at 26% of ignite DPS, Caustic Ground at 79% of poison DPS | 24 |
| Despair (curse) | −30% chaos resistance | 24 |
| Wither (channelled) | 6% increased chaos damage taken per Withered stack | 10 |

## Keystones and ascendancies that change ailments
`Perfect Agony`, `Elemental Overload`, `Crimson Dance`, `Voracious Flame`; Elementalist (Shaper of Flames,
Bringer of Ruin), Occultist (Withering Presence), Pathfinder (Master Toxicist: "poisons you inflict during any
flask effect have 20% chance to deal 100% more damage" is parsed as an average), Assassin (Infused Toxins),
Gladiator (Jagged Technique, unparsed). Read node text with `search_passives` before relying on it.

## Spreading lines PoB leaves unparsed
"Ignites you inflict spread to other Enemies within X metres", "Freezes you inflict spread...", "Shocks you
inflict spread...", and Master Toxicist's "When you kill a Poisoned Enemy during any Flask Effect, Enemies
within 1.5 metres are Poisoned" are cached unparsed in `ModCache.lua`. Run `unsupported_mechanics(scope="build")`
and judge them per pack, not in single-target numbers.

## Avoiding ailments on yourself
PoB tracks `ShockAvoidChance`, `FreezeAvoidChance`, `IgniteAvoidChance`, `BleedAvoidChance`, `PoisonAvoidChance` and their
durations (`SelfShockDuration`...); check `get_stats(query="Avoid")`. Common sources: flask suffixes (of the Heat, of Grounding...),
Pantheon (Brine King for freeze), "Unaffected by" auras with Purity skills, keystones. Item sources and
immunity recipes: `guide('layering')`.
