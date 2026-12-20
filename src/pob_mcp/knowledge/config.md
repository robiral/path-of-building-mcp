# Configuration tab: conditions that change the calculation

PoB only counts conditional modifiers ("while you have Onslaught", "against Shocked enemies",
"if you've killed recently") when the matching config option is set. `search_config(only_relevant=true)`
lists options that some modifier in the build actually uses — set those to realistic values.
`set_config` warns when an option has no effect. Unrealistic config is the #1 source of inflated DPS.

## Frequently used options (var names)
| Var | Type | Meaning |
|---|---|---|
| `usePowerCharges`, `useFrenzyCharges`, `useEnduranceCharges` | check | count your maximum charges as active |
| `overridePowerCharges` (and Frenzy/Endurance) | count | use a specific number instead of maximum |
| `enemyIsBoss` | list None/Boss/Pinnacle/Uber | enemy resistances, armour/evasion, damage and penetration presets |
| `enemyLevel` | count | default 83 for normal/standard boss (capped by your level); 84 for pinnacle and 85 for uber (uncapped) |
| `conditionEnemyShocked` + `conditionShockEffect` | check + count | shock and its % effect |
| `conditionEnemyChilled`, `conditionEnemyFrozen`, `conditionEnemyIgnited` | check | elemental ailment conditions |
| `conditionEnemyBleeding`, `conditionEnemyPoisoned`, `multiplierPoisonOnEnemy` | check/count | physical/chaos ailments |
| `conditionEnemyCursed`, `conditionEnemyBlinded`, `conditionEnemyMaimed`, `conditionEnemyIntimidated`, `conditionEnemyUnnerved`, `conditionEnemyCoveredInAsh` | check | debuffs on the enemy |
| `multiplierWitheredStackCount` | count | Wither stacks (6% increased chaos damage taken each, max 15) |
| `buffOnslaught`, `buffUnholyMight`, `buffArcaneSurge`, `buffTailwind`, `buffElusive`, `buffAdrenaline`, `buffDivinity`, `buffFortification` | check | buffs on you |
| `conditionFullLife`, `conditionLowLife`, `conditionStationary`, `conditionMoving` | check | your state |
| `conditionKilledRecently`, `conditionCritRecently`, `conditionUsedSkillRecently`, `conditionUsingFlask`, `conditionLeeching` | check | "recently" conditions |
| `conditionOnConsecratedGround`, `conditionEnemyOnShockedGround` | check | ground effects |
| `multiplierNearbyEnemies` | count | for "per nearby enemy" mods |
| `meleeDistance`, `projectileDistance` | count | distance-based modifiers (Point Blank, Far Shot) |
| `enemyFireResist`... `enemyPhysicalReduction` | count | override enemy defences |
| `presetBossSkills`, `enemyDamageRollRange`, `enemyDamageType` | list/count | boss-slam preset, roll range (default 70) and damage type |
| `enemyPhysicalDamage`, `enemyPhysicalOverwhelm`, `enemyCritDamage` | count | custom enemy hit damage, phys overwhelm and crit extra damage |
| `conditionSuppressedRecently`, `multiplierHitsSuppressedRecently`, `buffPhasing` | check/count | suppression mastery and phasing conditions |
| `conditionBlockedRecently`, `conditionBeenHitRecently`, `conditionStunnedRecently` | check | block, hit and stun "recently" triggers |
| `conditionInsane`, `LostNonVaalBuffRecently`, `MoltenShellDamageMitigated` | check/count | `Doppelgänger Guise`, `Veteran's Awareness` and `Molten Shell` tracking |
| `conditionUnbrokenWard`, `DisableEHPGainOnBlock` | check | ward state; turn off EHP gain-on-block inflation |
| `conditionEnemyRareOrUnique`, `enemyMultiplierEnemyPresenceSeconds` | check/count | drives Eldritch "in Presence of" implicits |
| `bandit`, `pantheonMajorGod`, `pantheonMinorGod` | list | character choices (also via set_character) |
| `resistancePenalty` | list 0/−30/−60 | campaign resistance penalty (default Act 10, −60) |

Values: checkboxes true/false, counts numbers, lists accept the value or its label. `null` resets.

## Custom modifiers
`custom_mods(text="10% more Damage\n+20% to all Elemental Resistances")` adds lines in item-mod wording
for effects PoB does not model (party buffs, temporary league mechanics). The response lists lines PoB
cannot parse. Blocks can be toggled/removed by index.

## Enemy defaults
When `enemyIsBoss` is unset PoB uses Guardian/Pinnacle (its default list entry). None: 0% resists. Standard Boss: +40% elemental / +25% chaos resist. Guardian/Pinnacle and Uber Pinnacle:
+50% elemental / +30% chaos resist, higher armour/evasion, more damage and penetration for EHP calcs.
