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

## Resistances
- Elemental max resistance 75% (raise with "+X% to maximum Fire Resistance"), hard cap 90%. Chaos max 75%.
- Act 10 penalty −60% applies to all (config `resistancePenalty`). Over-cap is shown as `FireResistOverCap`.
- Missing resist to cap: `MissingFireResist` etc. Damage taken multiplier per type: `FireResistTakenHitMulti`.
- Enemies' penetration reduces your resist for their hits (Pinnacle/Uber boss configs add penetration).

## Armour (physical hit mitigation)
`Reduction = Armour / (Armour + 5 × RawHit)`, capped at 90% total physical damage reduction. Big hits are
mitigated far less than small hits, so check `PhysicalMaximumHitTaken`. Armour can apply to elemental hits
via "X% of Armour applies to Fire Damage taken from Hits".

## Evasion (attack avoidance)
Enemy hit chance = `125 × Acc / (Acc + (Evasion/5)^0.9)`, clamped 5–100%; evade chance cap 95%.
PoE uses entropy (deterministic accumulation) for evasion; PoB reports the average (`AverageEvadeChance`).
Acrobatics/"chance to avoid" mods are separate `Avoid*Chance` stats.

## Block and spell suppression
- Attack block (`BlockChance`) and spell block (`SpellBlockChance`) base cap 75%, absolute cap 90%
  (`BlockChanceMax`). Blocked hits deal 0 (or `DamageTakenOnBlock` with Glancing Blows).
- Spell suppression: `SpellSuppressionChance` up to 100%; suppressed spell hits deal 40% less
  (`SpellSuppressionEffect`, base 40).

## Other mitigation layers
- Damage taken modifiers (`DamageTaken`, `PhysicalDamageTaken`...), "less damage taken" (Fortification
  +1% less hit damage per stack, max 20 by default), damage taken as another type (`PhysicalDamageTakenAsFire`...),
  Mind over Matter (part of damage taken from mana before life), Petrified Blood/low life effects,
  Energy shield bypass (chaos damage bypasses ES unless "Chaos damage does not bypass ES").
- Guard skills, Endurance charges (+4% physical reduction and +4% elemental resist each), Determination,
  Grace, Purity auras.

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
- Leech: each instance recovers 2%/s of the pool (`LeechRateBase`), capped by max leech rate (20% of max/s base).
- Recoup, life on hit, life gain on block, flasks (`LifeFlaskRecovery`), ES recharge.
- Check sustain against costs: `ManaPerSecondCost` vs mana regen/leech.
