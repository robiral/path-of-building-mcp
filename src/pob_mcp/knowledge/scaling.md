# Damage conversion, multiplier buckets and scaling traps

Verified against Path of Building Community v2.69.1 (`CalcOffence.lua`, `Modules/Data.lua`, `TreeData/3_30`).
Read alongside `guide('damage')` when planning conversion chains, crit vs non-crit, DoT, impale or delivery-capped
archetypes.

## Strict conversion chain
- Order is fixed: **Physical → Lightning → Cold → Fire → Chaos**. Damage never converts backwards.
- Skill conversion takes priority. If a skill's own conversion from a type reaches or exceeds 100%, PoB scales it
  to 100% and sets all gear and tree conversion from that type to **zero**. Otherwise gear and tree conversion
  fill only the remaining share. Each destination percentage rounds to a whole number.
- "Gained as extra" multiplies the source's full pre-conversion value at every step. Multi-step chains compound:
  physical converted to lightning and then cold triggers "phys as extra", "lightning as extra" and "cold as extra"
  along the way.
- Converted damage keeps every type tag it passed through, so it is scaled by modifiers to all of them, while only
  the final type faces enemy resistance/penetration.

## Keystones, uniques and supports that break naive setups
| Item / Keystone | Verified 3.30 rule | Common trap |
|---|---|---|
| `Avatar of Fire` | 50% of Phys/Cold/Light converted to Fire; deal **no** non-fire damage | Zeroes out chaos gains (such as Unholy Might) and leftover elemental damage |
| `Brutality Support` | Deal no elemental or chaos damage | Zeroes Hatred, heralds, flasks, elemental weapons and phys-as-extra |
| `Original Sin` (unique ring) | All elemental damage converted to chaos; nearby enemies have 0% chaos res | Wastes elemental penetration, exposure and negative chaos-res scaling |
| `Elemental Overload` | 40% more elemental damage after dealing a Critical Strike in the past 8 seconds; crits deal no extra damage; ailments never count as crit | Wastes crit multiplier gear and crit-based ailment scaling |
| `Resolute Technique` | Hits can't be evaded; never crits | Turns off CoC, crit multi and Nightblade/Elusive-on-crit |
| `Precise Technique` | 40% more attack damage if accuracy > max life; never crits | Fails silently once life passes accuracy — recheck after life upgrades |

## Crit and the accuracy double-roll
- `CritChance = (base crit + flat added crit) × (1 + ΣINC) × ΠMORE`, capped at 100%.
- For attacks, PoB multiplies effective crit chance by `HitChance`, and `AverageDamage` multiplies by `HitChance`
  again — so **crit attack DPS scales with `HitChance²`**.
- Enemy hit chance: `125 × acc / (acc + (eva / 5)^0.9)`, rounded and clamped to 5–100%.
- Cap attack accuracy at 100% before spending heavily on crit multiplier.

## DoT cap and Impale
- **DoT DPS cap:** `35,791,394` (`(2^31 − 1) / 60`, `DotDpsCap` in `Modules/Data.lua`). PoB clamps bleed, poison,
  ignite, burning ground, `TotalDot`, `TotalDotDPS` and Full DoT to this ceiling — past it, shift investment to
  survivability, clear or hit damage.
- **Impale:** stores 10% of physical hit damage per hit for 5 base stacks.
  `ImpaleDPS ≈ stored × (1 + incEffect) × more × stacks × critWeightedImpaleChance × damageTaken`, mitigated by
  enemy armour computed on the stored hit.

## Delivery limits and specialist mechanics
- Base limits: **1** totem, **15** placed traps or mines, **3** attached brands. Trap throwing and mine laying
  speed cap at `30.3/s` (server tick rate).
- **Warcries:** `warcryMode` switches between Average and Max Hit in config. `Autoexertion` is an **active**
  skill (triggered warcries have zero cast time); `Overexertion` is a support.
- **Triggers:** read `guide('triggers')` before stacking attack speed above your CDR breakpoint.

## Multiplier bucket checklist
When scaling stalls, inspect `explain_stat` and `mod_sources` to find whichever bucket is thinnest:
1. Base / flat added damage (gem level for spells, weapon local DPS for attacks, added damage effectiveness).
2. Additive `% increased` damage (suffers diminishing returns once high).
3. Multiplicative `% more` damage (supports, keystones, ascendancy nodes, skill stages).
4. Speed / effective trigger rate (respect tick caps and CDR breakpoints).
5. Crit chance × crit multi (hits) or DoT multiplier (DoT).
6. Enemy resistance, penetration, exposure, curses and Elemental Equilibrium (hits only for penetration).
7. Enemy `% increased damage taken` (Shock, Wither, Intimidate, Unnerve, Covered in Ash).
