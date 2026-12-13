# Modifier names: how item/passive text maps to PoB's internal mods

Use these names with `mod_sources(mod_name=[...])`. `parse_mod` converts any line for you; the table below
was produced by PoB's parser.

| Text | Internal mod |
|---|---|
| +50 to maximum Life / 10% increased maximum Life | `Life` BASE / INC |
| maximum Energy Shield, maximum Mana, Armour, Evasion Rating | `EnergyShield`, `Mana`, `Armour`, `Evasion` |
| increased Damage | `Damage` INC (no flags) |
| increased Spell / Attack Damage / Damage over Time | `Damage` INC with ModFlag `Spell` / `Attack` / `Dot` |
| increased Physical / Elemental / Lightning Damage | `PhysicalDamage`, `ElementalDamage`, `LightningDamage` INC |
| increased Burning Damage | `FireDamage` INC with `FireDot` keyword |
| +% to (Fire) Damage over Time Multiplier | `DotMultiplier` / `FireDotMultiplier` BASE |
| increased Critical Strike Chance / +% Critical Strike Multiplier | `CritChance` INC / `CritMultiplier` BASE |
| Attack Speed / Cast Speed / Attack and Cast Speed | `Speed` INC with `Attack` / `Cast` / none |
| Accuracy Rating | `Accuracy` |
| +% to Fire Resistance / all Elemental Resistances / maximum Fire Resistance | `FireResist` / `ElementalResist` / `FireResistMax` |
| Chaos Resistance | `ChaosResist` |
| additional Physical Damage Reduction | `PhysicalDamageReduction` |
| Chance to Block Attack / Spell Damage | `BlockChance` / `SpellBlockChance` |
| chance to Suppress Spell Damage | `SpellSuppressionChance` |
| reduced Damage taken | `DamageTaken` INC (negative) |
| Regenerate X Life / X% of Life per second | `LifeRegen` / `LifeRegenPercent` |
| Area of Effect, Skill Effect Duration, Movement Speed | `AreaOfEffect`, `Duration`, `MovementSpeed` |
| additional Projectile | `ProjectileCount` BASE |
| Effect of Non-Curse Auras / Curses | `AuraEffect` / `CurseEffect` |
| Mana Reservation Efficiency / Mana Cost | `ManaReservationEfficiency` / `ManaCost` |
| Physical Attack Damage Leeched as Life | `PhysicalDamageLifeLeech` BASE (Attack) |
| Penetrates X% Elemental / Lightning Resistance | `ElementalPenetration` / `LightningPenetration` |
| Adds X to Y Fire Damage to Attacks | `FireMin` + `FireMax` BASE (Attack) |
| X% of Physical Damage Converted to Fire | `PhysicalDamageConvertToFire` |
| Gain X% of Physical Damage as Extra Fire | `PhysicalDamageGainAsFire` |
| chance to Ignite / Ignite Duration | `EnemyIgniteChance` / `EnemyIgniteDuration` |
| Maximum Power Charges | `PowerChargesMax` |
| X% more Damage | `Damage` MORE |
| Minions deal / have ... | `MinionModifier` LIST (wraps a minion mod; inspect with actor="minion") |
| Nearby Enemies have ... | `EnemyModifier` LIST (applies to the enemy; mod_sources enemy=true) |
| +1 to Level of ... Gems | `GemProperty` LIST |

## Types and flags
- Types: `BASE` (flat, summed), `INC` (summed into one multiplier), `MORE` (each multiplies), `FLAG`,
  `OVERRIDE`, `LIST` (structured values).
- ModFlags restrict by what is being calculated: `Attack`, `Spell`, `Hit`, `Dot`, `Ailment`, `Melee`, `Area`,
  `Projectile`, `Cast`, weapon types (`Sword`, `Bow`, `Wand`...), `Weapon1H`, `Unarmed`...
- KeywordFlags restrict by skill keywords: `Aura`, `Curse`, `Warcry`, `Movement`, `Totem`, `Trap`, `Mine`,
  `Brand`, `Minion`, damage keywords (`Fire`, `Lightning`...), `FireDot`, `Bleed`, `Poison`, `Ignite`, `Hit`.
- Tags make mods conditional: `Condition` (e.g. "while on Full Life"), `Multiplier` ("per Power Charge"),
  `PerStat` ("per 10 Strength"), `StatThreshold`, `SkillType`, `SkillName`, `ActorCondition` (enemy state),
  `SlotNumber`, `Limit`. The "Notes" column in breakdown tables shows the tag in words.

## Where mods come from
`Source` in breakdowns: `Base` (character), `Tree` (passive node), `Item` (with slot), `Skill` (gem/aura/buff),
`Config` (Configuration tab), `Custom` (custom mods), `Pantheon`, `Bandit`, `Spectre`.
