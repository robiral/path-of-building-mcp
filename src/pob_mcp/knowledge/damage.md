# Damage: how Path of Building calculates hits and DPS (CalcOffence.lua)

Use `explain_stat` on `AverageHit`, `TotalDPS`, `CritChance`, `Speed`, `PhysicalMin`... to see these steps
with the build's real numbers, and `mod_sources` to list every modifier involved.

## Modifier types (ModStore)
- BASE: summed flat values (added damage, base crit, penetration %, conversion %).
- INC: all increased/reduced of matching names are summed into one additive multiplier `(1 + ΣINC/100)`.
- MORE: each more/less multiplies separately: `Π(1 + MORE_i/100)`.
- FLAG: boolean (keystones, "Condition:X"). OVERRIDE: replaces the value.
- A modifier only applies if its ModFlags (Attack, Spell, Hit, Ailment, Melee, Projectile, Area, weapon types...)
  and KeywordFlags (Aura, Curse, Totem, Trap, Mine, Minion, Brand, Warcry...) match the skill, and its tags
  (Condition, Multiplier, PerStat, SkillType...) are satisfied. Config inputs set many conditions.
- Generic names stack: a fire hit is scaled by `Damage`, `ElementalDamage`, `FireDamage` (plus "with Hits",
  spell/attack-specific, weapon-specific variants that carry ModFlags).

## Base damage
- Spells: gem level table gives base min/max per type. Added flat damage is multiplied by the gem's
  "Effectiveness of Added Damage" (`gem_info`).
- Attacks: weapon local damage (after local inc/added, quality) is the base; skill `Damage Effectiveness`
  and "Deals X% of Base Attack Damage" multiply the combined base and added damage.
- Minions/totems/traps/mines use their own actor or flags; minion stats are under actor "minion".

## Conversion and gain (calcDamage)
Order is fixed: Physical → Lightning → Cold → Fire → Chaos. Damage can only convert "down" the list.
- Skill conversion is applied first; if global conversion from a type exceeds 100% it is scaled down.
- "Gain X% of A as extra B" adds to B without removing A (based on pre-conversion A).
- Converted damage is scaled by modifiers of every type it passed through (a phys→fire hit benefits from
  physical AND fire increases), and only the final type's resist applies.
- `explain_stat("PhysicalMin")` / the damage-type table in breakdowns shows Base, Inc/red, More/less,
  Converted Damage, Total, Conversion and Gain columns. See `guide('scaling')` for conversion-priority rules
  and keystone traps (`Avatar of Fire`, `Brutality Support`, `Original Sin`).

## Hit damage per type
`TypeDamage = (Base + Added×Effectiveness) × (1 + ΣINC/100) × ΠMORE`, then the "effective DPS modifier"
against the enemy (see Enemy). Min and max are computed separately; average = (min + max) / 2.

## Critical strikes
- Crit chance = `(base crit + flat BASE crit) × (1 + ΣINC crit chance) × ΠMORE`, capped at 100%, then
  multiplied by hit chance for attacks (so crit attack DPS scales with `HitChance²`).
- Base crit multiplier is +150% total (50% extra from Base). Elemental Overload sets "crits deal no extra
  damage"; Resolute Technique means never crit. `CritEffect = 1 + crit% × (CritMultiplier − 1)`.
- Lucky crit chance rolls twice. Non-crit damage is weighted `(1 − crit)`, crit `crit × CritMultiplier`.
- Crit multiplier does not scale ailments: a crit adds a flat +50% damage over time multiplier to the ailment
  it inflicts (+30% for minions and monsters, whose base crit multiplier is 130%). `guide('ailments')` covers
  Perfect Agony and Critical Strike Affliction, the exceptions.

## Charges and delivery limits (character constants)
| Source | Base | Per unit |
|---|---|---|
| Frenzy Charges | max 3 | 4% increased attack and cast speed, 4% more damage |
| Power Charges | max 3 | 50% increased critical strike chance |
| Endurance Charges | max 3 | 4% physical and 4% elemental damage reduction |
| Rage | max 30 | per-Rage bonuses come from the granting source |
| Totems / traps / mines / brands | 1 / 15 / 15 / 3 | each counts as its own source; set counts in config |
| Curses on an enemy | 1 | extra curses come from "additional curse" lines (`guide('crafting')`) |
Charges only apply while the config says they are up (`useFrenzyCharges` ...; see `guide('buffs')`).
"Count as having maximum" and charge-stacking uniques are in `guide('stacking')`.

## Speed, hit chance and DPS
- `Speed` = 1 / (base time / ((1 + ΣINC speed) × ΠMORE speed)), capped by cooldowns and `30.3 × Repeats`
  per second for non-channelling skills (channelling is exempt). See `guide('triggers')` for CDR breakpoints.
  Action speed (chill on you, Tailwind...) multiplies it.
- Attacks: `HitChance` from accuracy vs enemy evasion: `125 × acc / (acc + (eva/5)^0.9)`, clamped 5–100%,
  times (1 − enemy block chance).
- `AverageHit` (crit-weighted), `AverageDamage = AverageHit × HitChance`.
- `TotalDPS = AverageDamage × Speed × DPS multipliers` (projectiles that hit the same target, multiple
  totems/traps/mines/minions counted via config and skill options such as "count", "stages", "#projectiles").
- `CombinedDPS` = hit DPS + damage-over-time and ailment DPS (bleed, ignite, poison, impale, decay, burning
  ground...), respecting stack limits. `FullDPS` sums every socket group flagged include_in_full_dps.

## Damage over time
- Skill DoTs (`TotalDot`) use DoT base damage × (1 + ΣINC including "damage over time" and type) × MORE ×
  enemy DoT taken and resistance; DoT is not affected by "with hits" or crit multiplier (except via
  "damage over time multiplier": `DotMultiplier`, type-specific `FireDotMultiplier`...).
- DoT DPS is capped at 35,791,394 (int overflow guard).

## Enemy: resistances, penetration, damage taken
For each type the effective multiplier is
`(1 + ΣINC damage taken/100) × ΠMORE taken × (1 − (resist − penetration)/100)`.
- Resist comes from config (`enemyIsBoss`, default Guardian/Pinnacle when unset): None = 0, Standard Boss =
  +40% ele/+25% chaos, Pinnacle/Uber = +50% ele/+30% chaos. Curses, exposure (−X% resist), Elemental Equilibrium, and Wither (+6% chaos taken
  per stack, 15 max) modify it; resists are capped by the enemy's max resistance.
- Penetration only applies to hits, not DoT/ailments. Physical uses armour-based reduction instead
  (`armour / (armour + 5 × hit)`), plus `enemyPhysicalReduction`.
- Shock: increased damage taken (base 15% at the threshold, up to 50%); set `conditionEnemyShocked`
  and `conditionShockEffect`, or rely on a guaranteed source PoB detects.
- "Intimidated" (+10% attack damage taken), "Unnerved" (+10% spell damage taken), Covered in Ash
  (+20% fire taken), Withered, exposure and curses all appear in `mod_sources(..., enemy=true)`.

## Practical scaling priorities
More multipliers and conversion stacking beat additional generic increased damage once ΣINC is high.
Check marginal value with `rank_passives`, `compare_items`, or `what_if` instead of guessing:
a new 20% increased damage is worth `20 / (100 + current ΣINC)` of a 20% more multiplier.
