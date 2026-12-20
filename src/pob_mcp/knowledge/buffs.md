# Buffs, charges, curses and exposure (CalcSetup.lua, CalcPerform.lua, ConfigOptions.lua)

PoB only counts a temporary buff when the build grants it *and* the config says it is up. Enable the
condition with `set_config`, then confirm the effect with `mod_sources` or `explain_stat`.

## Charges
Base maximum 3 of each. Enable with `useFrenzyCharges` / `usePowerCharges` / `useEnduranceCharges`
(counts default to the maximum; override with `overrideFrenzyCharges` etc.).
| Charge | Effect per charge |
|---|---|
| Power | 50% increased critical strike chance |
| Frenzy | 4% increased attack speed, 4% increased cast speed, 4% more damage |
| Endurance | 4% physical damage reduction, 4% elemental damage reduction |
Minions have their own switches (`minionsUsePowerCharges` ...).

## Self buffs (config var -> base effect)
| Buff | Var | Effect |
|---|---|---|
| Onslaught | `buffOnslaught` | 20% increased attack, cast and movement speed (x Onslaught effect, floored) |
| Arcane Surge | `buffArcaneSurge` | 30% increased mana regeneration, 20% increased cast speed (x Arcane Surge effect); some sources add more spell damage |
| Tailwind | `buffTailwind` | 8% increased action speed |
| Adrenaline | `buffAdrenaline` | 100% increased damage, 25% increased attack/cast/movement speed, 10% physical damage reduction |
| Fortification | `buffFortification`, `overrideFortification` | 20 stacks max by default; each stack is 1% less damage taken from hits; base duration 6 s |
| Unholy Might | `buffUnholyMight` | 100% of physical damage converted to chaos; enables Wither sources (the config tooltip's Wither chance is not applied, so set `multiplierWitheredStackCount` yourself) |
| Elusive | `buffElusive`, `overrideBuffElusive` | 15% chance to avoid all damage from hits, 30% increased movement speed; decays over time, so PoB uses an average effect unless overridden |
| Fanaticism | `buffFanaticism` | 75% more cast speed, 75% less skill cost and 75% increased area of effect for self-cast skills (x buff effect on self, floored) |
"Buff effect on self" increases scale these. Flask-granted buffs follow the flask switches (`set_flask_active`).

## Curses and debuffs on the enemy
- An enemy has a curse limit of 1 by default; items and passives raise it. Extra curses beyond the limit
  are dropped by PoB's priority order, so check `list_skills`/`mod_sources` for the curse that applies.
- Curse magnitude = base x (1 + increased curse effect + enemy "curse effect on self") x more multipliers;
  e.g. an enemy on Profane Ground (config) takes 10% increased curse effect.
- Wither: 6% increased chaos damage taken per stack, 15 stacks max (`multiplierWitheredStackCount`, needs a
  Wither source).
- Temporal Chains at level 20: 29% reduced action speed on normal and magic enemies, 18% on rare and unique
  enemies, and their buffs expire 25% slower. PoB caps the slow at 75% however much curse effect you add.
- More curse and support numbers at level 20 are in `guide('ailments')`; boss curse-effect reductions are in
  `guide('bossing')`.
- Common enemy conditions: `conditionEnemyIntimidated` (+10% attack damage taken), `conditionEnemyUnnerved`
  (+10% spell damage taken), `conditionEnemyMaimed`, `conditionEnemyHindered`, `conditionEnemyBlinded`,
  `conditionEnemyCoveredInAsh`.

## Exposure
Only the strongest exposure of each element applies. "Extra exposure" mods (e.g. Mastermind of Discord's
extra -25%) add to it, then "increased effect of exposure" scales the total. The enemy must be hit by that
element. Manual switches: `conditionEnemyFireExposure`, `conditionEnemyColdExposure`,
`conditionEnemyLightningExposure`.

## Auras, heralds and reservation
Aura effect scales every number an aura grants; reservation must fit in your unreserved life/mana
(`build_info` warns when it does not). Check `Unreserved Mana` on the sidebar after adding auras. See
`guide('layering')` for reservation efficiency math, aura stacks, cost sustain and utility socket packages.

## Life/mana states
`conditionFullLife`, `conditionLowLife` (enemy and minion variants exist), `conditionLeeching`,
`conditionUsingFlask`. Low life is 50% of maximum life or less.

Search everything else with `search_config(query=..., only_relevant=true)`.
