# Ailments and damage over time (CalcOffence.lua, Data.lua constants)

Inspect with `explain_stat` on `IgniteDPS`, `BleedDPS`, `PoisonDPS`, `IgniteChance`, `PoisonChance`,
`BleedChance`, `ShockChance`, `ShockEffectMod`, `FreezeDurationMod`, and `get_stats(query="Ignite")` etc.

## Damaging ailments
| Ailment | Base damage per second | Base duration | Stacking |
|---|---|---|---|
| Ignite | 90% of the hit's fire damage (eligible types) | 4 s | only the strongest applies (unless "can inflict an additional Ignite") |
| Bleed | 70% of the hit's physical damage | 5 s | strongest only; Crimson Dance allows 8 stacks (no moving bonus, less damage) |
| Poison | 30% of the hit's physical + chaos damage | 2 s | unlimited stacks |

- Ailment base damage comes from the hit **before** enemy resistances and penetration, using modifiers that
  apply to that ailment: generic `Damage`, type damage, "with Ailments"/"over time", the ailment's own
  modifiers (e.g. "increased Burning Damage" for ignite) and the DoT multiplier (`DotMultiplier`,
  `FireDotMultiplier`, `PhysicalDotMultiplier`, `ChaosDotMultiplier`...). "With Hits" modifiers do not apply.
- Crits: the ailment's source damage is crit-weighted; crit multiplier matters only for the crit portion.
  Elemental Overload: ailments never count as from crits.
- Conversion lets other damage types contribute (e.g. phys→fire scales ignite); "can ignite with lightning"
  style mods add eligible types.
- Effective DPS against the enemy applies the enemy's resistance for the ailment's damage type (no
  penetration) and "damage taken over time" modifiers.
- Faster ailments ("damage faster") raise DPS and shorten duration; longer duration matters for poison
  stacks (stacks ≈ hits/s × chance × duration) and for maintaining the strongest ignite/bleed.
- Bleed against a moving enemy deals 200% more (config `conditionEnemyMoving`); Crimson Dance disables this.

## Non-damaging ailments
| Ailment | Default effect in PoB | Range | Duration |
|---|---|---|---|
| Shock | 15% increased damage taken | 5–50% | 2 s |
| Chill | 10% reduced action speed | 5–30% | 2 s |
| Freeze | — | 0.3–3 s duration | — |
| Scorch | −10% elemental resistances | 0–30% | 4 s |
| Brittle | +2% crit chance against | 0–6% | 4 s |
| Sap | 6% less damage dealt | 0–20% | 4 s |

Magnitude scales with hit damage relative to the enemy's ailment threshold; bosses have higher thresholds.
In the config: `conditionEnemyShocked` + `conditionShockEffect`, `conditionEnemyChilled`, `conditionEnemyFrozen`,
`conditionEnemyIgnited`, `conditionEnemyBleeding`, `conditionEnemyPoisoned`, `multiplierPoisonOnEnemy`.

## Avoiding ailments on yourself
PoB tracks `ShockAvoidChance`, `FreezeAvoidChance`, `IgniteAvoidChance`, `BleedAvoidChance`, `PoisonAvoidChance` and their
durations (`SelfShockDuration`...); check `get_stats(query="Avoid")`. Common sources: flask suffixes (of the Heat, of Grounding...),
Pantheon (Brine King for freeze), "Unaffected by" auras with Purity skills, keystones.
