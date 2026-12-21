# Defences: pools, mitigation, avoidance, recovery and EHP (CalcDefence.lua)

Inspect with `explain_stat` on `Life`, `EnergyShield`, `Mana`, `Armour`, `Evasion`, `FireResist`,
`BlockChance`, `SpellSuppressionChance`, `TotalEHP`, `PhysicalMaximumHitTaken`, and `get_stats(query=...)`.

## Pools
- Life: `(base 38 + 12/level + 0.5 per Strength + flat) × (1 + ΣINC Life) × MORE`. Reserved life
  (Blood Magic/Petrified Blood style auras) reduces `LifeUnreserved`.
- Energy Shield: item ES (local % applies on the item) + flat, scaled by global `ΣINC ES` (Intelligence gives
  +1% per 5 Int). Recharge starts 2 s after damage (`EnergyShieldRechargeDelay`), base rate 33.3% of max/s.
- Mana: 34 + 6/level + 0.5 per Int; regen base 1.75% of max per second (`ManaRegen`).
- Ward: flat absorption restored after the ward delay (2 s).
- Low life threshold is 50% (`LowPoolThreshold`).

## Caps at a glance (character constants and `data.misc`)
| Layer | Base | Hard cap |
|---|---|---|
| Elemental and chaos resistance | 75% maximum | 90% maximum resistance |
| Physical damage reduction | — | 90% (monsters 75%; 50% per type with `Imbalanced Guard`) |
| Attack and spell block | 75% maximum | 90% |
| Evade chance | — | 95% |
| Spell suppression | 40% prevented | 100% chance |
| Avoid damage / avoid ailment chance | — | 75% |
| Fortification | 20 stacks, 6 s base duration | 1% less hit damage per stack |
| Leech | 2%/s of the pool per instance | 10% of the pool per instance; 20%/s life and mana, 10%/s ES total |
| ES recharge | 33.3% of maximum per second after 2 s | — |

## Resistances
- Elemental max resistance 75% (raise with "+X% to maximum Fire Resistance"), hard cap 90%. Chaos max 75%.
- Act 10 penalty −60% applies to all (config `resistancePenalty`). Over-cap is shown as `FireResistOverCap`.
- Missing resist to cap: `MissingFireResist` etc. Damage taken multiplier per type: `FireResistTakenHitMulti`.
- Enemies' penetration reduces your resist for their hits (Pinnacle/Uber boss configs add penetration).

## Armour (physical hit mitigation)
`Reduction = Armour / (Armour + 5 × RawHit)`, summed with flat physical reduction and capped at 90% (50% with
`Imbalanced Guard`, whose full text is "100% chance to Defend with 200% of Armour; Maximum Damage Reduction for
any Damage Type is 50%"). Step order: "taken as" conversion splits the hit first, resistance multiplies each
converted share, and armour applies only to the remaining physical damage; enemy overwhelm subtracts after the
cap. Big hits are mitigated far less than small hits, so check `PhysicalMaximumHitTaken`. Armour can apply to
elemental hits via "X% of Armour applies to Fire Damage taken from Hits".

## Evasion (attack avoidance)
Enemy hit chance = `125 × Acc / (Acc + (Evasion/5)^0.9)`, clamped 5–100%; evade chance cap 95%.
PoE uses entropy (deterministic accumulation) for evasion; PoB reports the average (`AverageEvadeChance`).
Acrobatics/"chance to avoid" mods are separate `Avoid*Chance` stats.

## Block and spell suppression
- Attack block (`BlockChance`) and spell block (`SpellBlockChance`) base cap 75%, absolute cap 90%
  (`BlockChanceMax`). Blocked hits deal 0 (or 65% via `DamageTakenOnBlock` with `Glancing Blows`).
  `Versatile Combatant` sets −10% to both maximums and grants +2% spell block per 1% overcapped attack block.
- Spell suppression: `SpellSuppressionChance` up to 100%; suppressed spell hits deal 40% less
  (`SpellSuppressionEffect`, base 40). Suppression Masteries offer Lucky suppression and +3% prevented.

## Other mitigation layers
- Damage taken modifiers (`DamageTaken`, `PhysicalDamageTaken`...), "less damage taken" (Fortification
  +1% less hit damage per stack, max 20 by default), damage taken as another type (`PhysicalDamageTakenAsFire`...),
  Mind over Matter (part of damage taken from mana before life), Petrified Blood/low life effects,
  Energy shield bypass (chaos damage bypasses ES unless "Chaos damage does not bypass ES"). Avoid-damage chance
  is capped at 75%.
- Guard skills (`Molten Shell`, `Steelskin`, `Immortal Call`, `Arcane Cloak`; `Veteran's Awareness` (cluster-jewel
  keystone) adds +10% elemental res/max res and 20% phys DR while a non-Vaal guard is active, at +20% more taken
  if lost recently),
  Endurance charges (+4% physical damage reduction and +4% elemental damage reduction each), Determination, Grace,
  Purity auras. See `guide('layering')` for practical recipes, ailment/stun/curse immunity and utility packages.
- Timeless jewel keystones rewrite a layer, so model them through the jewel before trusting EHP: `Divine Flesh`
  (all damage bypasses ES, 50% of elemental damage taken as chaos, +5% maximum chaos resistance),
  `Corrupted Soul` (50% of non-chaos damage bypasses ES, 15% of life as extra ES), `Transcendence` (armour
  applies to elemental hits instead of physical, −15% maximum elemental resistances), `Inner Conviction`
  (Power Charges instead of Frenzy Charges, 3% more spell damage per Power Charge) and `Power of Purpose`
  (80% of maximum mana converted to twice as much armour). See `guide('stacking')` for builds around them.

## EHP and max hit
PoB simulates enemy hits using the configured enemy damage (config "Enemy Stats": `enemyIsBoss` sets boss
damage multipliers and penetration) and reports:
- `TotalEHP`: total raw damage needed to kill you, accounting for every layer (pools, mitigation, avoidance,
  block/suppression as averages).
- `PhysicalMaximumHitTaken`, `FireMaximumHitTaken`... : the largest single hit you survive from full pools.
- `EHPSurvivalTime`: seconds survived against the configured enemy's DPS.
Increase max hit with pools + resist/armour; increase EHP with avoidance/block/suppression too.

## Recovery
- Regen: `LifeRegenRecovery`, `ManaRegenRecovery`, `EnergyShieldRegenRecovery` (after degen: `NetLifeRegen`).
- Leech: each instance recovers 2%/s of the pool (`LeechRateBase`, capped at 10% of the pool per instance),
  capped by max leech rate (20%/s life/mana, 10%/s ES base).
- Recoup, life on hit, life gain on block, flasks (`LifeFlaskRecovery`), ES recharge.
- Check sustain against costs: `ManaPerSecondCost` vs mana regen/leech.
