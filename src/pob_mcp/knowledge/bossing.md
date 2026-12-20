# Bossing: boss presets, boss skills, Delirium and map mods (ConfigOptions.lua, Bosses.lua, BossSkills.lua)

A build that clears maps can still fail a pinnacle boss: bosses resist more, shrug off ailments and hit far
harder. PoB models this through the enemy configuration, so set it before you judge DPS or EHP. Use
`set_config` with the keys below, then read `get_stats` and `explain_stat`.

## Boss presets (`enemyIsBoss`)
PoB defaults to Guardian/Pinnacle when the key is unset. Resistances, armour and evasion come from the means of
PoB's boss table (22 bosses), so they are placeholders you can override per boss.

| Preset | Enemy resistances | Ailment threshold | Level | Penetration | Damage | Other |
|---|---|---|---|---|---|---|
| None | 0 | normal monster | 83 | — | 1.5 × monster damage table, physical only | — |
| Standard Boss | +40% elemental, +25% chaos | 488% more | config | — | 4/4.4 of monster damage per type | — |
| Guardian/Pinnacle | +50% elemental, +30% chaos | 404% more | 84 | 3% to your fire, cold and lightning resistances | 8/4.4 per type | 150% armour, 124% evasion of a normal monster |
| Uber Pinnacle | +50% elemental, +30% chaos | 404% more | 85 | 8% | 10/4.25 per type | 125% armour, 116% evasion; 70% less damage taken |

- Every boss preset sets Warcry Power to 20 and marks the enemy rare or unique, so "against rare or unique
  enemies" lines apply.
- Single bosses vary a lot. As a percentage of a normal monster's armour and evasion, PoB's boss table gives
  Sirus 100% and 0%, the Shaper and the Elder 0% and 33%, the Eater of Worlds 0% and 0%. Override `enemyArmour`
  or `enemyEvasion` for a named fight.
- The higher ailment threshold shrinks non-damaging ailments: a hit that shocks a white monster for 30% may
  shock a pinnacle boss for the 5% minimum. `guide('ailments')` gives the bounds.

## Boss skills (`presetBossSkills`)
A preset replaces the generic enemy hit with a real boss attack for max-hit and EHP checks.
`enemyDamageRollRange` (default 70) picks where in the roll the hit lands.

| Skill | Pinnacle (level 84) | Uber (level 85) | Notes |
|---|---|---|---|
| Atziri Flameblast | 77,374 | 81,200 | fire; 8% (10% Uber) fire penetration |
| Sirus Meteor | 31,261 | 49,866 | physical with 25% each converted to chaos, fire and lightning |
| Maven Memory Game | 28,923 | 30,615 | three hits, fully cold, fire and lightning; cannot be blocked, dodged or suppressed |
| Eater Beam | 23,991 | 25,177 | — |
| Shaper Slam | 13,710 | 23,980 | Uber cannot be blocked, dodged, evaded or suppressed |
| Exarch Ball | 16,557 | 17,375 | cannot be blocked, dodged or suppressed |
| Maven Fireball | 16,615 | 35,349 | 30% fire penetration on Uber |
| Shaper Ball | 12,944 | 13,584 | 25% (40% Uber) cold penetration |

Damage is `monster damage table[level] × (base multiplier + roll × range) × Uber multiplier`; the table gives
821.73 at level 84 and 862.36 at level 85. Read `PhysicalMaximumHitTaken`, `FireMaximumHitTaken` ... against
these numbers: if the max hit is below the boss hit, the build needs more pools or mitigation
(`guide('defences')`, `guide('layering')`).

## Delirium (`deliriousPercentage`)
| Delirium | Enemy damage taken | Enemy damage |
|---|---|---|
| 20% | 16% less | 6% increased |
| 40% | 32% less | 12% increased |
| 60% | 48% less | 18% increased |
| 80% | 64% less | 24% increased |
| 100% | 80% less | 30% increased |

## Map mods
- `multiplierMapModTier` picks the tier (Red, Yellow, White); `MapPrefix1`..`MapPrefix4` and
  `MapSuffix1`..`MapSuffix4` pick mods; `multiplierMapModEffect` adds increased effect of map mods.
- Curse suffixes use the `playerCursedWith...` keys: the Elemental Weakness, Enfeeble, Temporal Chains and
  Vulnerability suffixes apply level 10 curses in Yellow maps and level 15 in Red maps.
- Common bricks by tier (White / Yellow / Red):

| Mod | Effect |
|---|---|
| Hexwarded | 25 / 40 / 60% less effect of curses on monsters |
| Resistant | +20/15, +30/20, +40/25% monster elemental / chaos resistance |
| Armoured | +20 / 30 / 40% monster physical damage reduction |
| Impervious | monsters have 20 / 35 / 50% chance to avoid poison, impale and bleeding |
| Exposure | −0 / −5 to −8 / −9 to −12% to your maximum resistances |
| Smothering | 20 / 40 / 60% less recovery rate of life and energy shield |
| Drought | 30 / 40 / 50% reduced flask charges gained by players |
| Doubt | 25 / 40 / 60% reduced effect of non-curse auras from skills |
| Fatigue | 20 / 30 / 40% less cooldown recovery rate |
| Imprecision | 15 / 20 / 25% less accuracy rating |
| Deadliness | monsters get (360–400)% increased crit chance and +(41–45)% crit multiplier in Red maps |
| Stasis / Congealment | no regeneration / no leech |

- Reflect: PoB still has the legacy Punishing (physical) and Mirrored (elemental) prefixes at 13 / 15 / 18%,
  which `unsupported_mechanics` uses to estimate reflected damage. The 3.29 Thorns replacement values are patch
  notes, not PoB data; see `guide('endgame')`.
- Pantheon soul choices and their upgrades for boss fights are in `guide('endgame')`; Pantheon power changes
  curse and ailment numbers, so set it with `set_character` before judging a fight.
