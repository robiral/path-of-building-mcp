# Stacking: attributes, mana, defences, Ward and charges

A stacking build turns one large stat into damage or defence through a few uniques that read it "per X". The
lines below are copied from PoB's unique data (`Data/Uniques`, current variants). PoB evaluates each one from the
build's real totals, so equip the item with `equip_unique` and read the result with `explain_stat` instead of
estimating it. Legacy items marked "no longer obtainable" still work in PoB but cannot drop.

## How to judge a stacker
- Find the payoff first (the "per X" line), then count how much of the stat the build can reach. `explain_stat`
  on `Str`, `Dex`, `Int`, `Mana`, `Armour`, `Evasion` or `Ward` shows the total and every source.
- "Increased Strength/Dexterity/Intelligence" multiplies all flat attributes, so it is worth more the more flat
  attributes the build has. Compare with `what_if` or `compare_items`, not by hand.
- Attribute stackers still get the base bonuses (Strength: life and melee physical damage, unless The Iron
  Fortress changes it; Dexterity: accuracy and evasion; Intelligence: mana and energy shield). `explain_stat`
  shows them on the matching stat.
- Cluster jewels, Timeless keystones and anoints often carry the payoff; `guide('gear')` covers them and
  `guide('archetypes')` places stacking among build families.

## Strength
| Unique | Payoff line |
|---|---|
| Brutus' Lead Sprinkler (Ritual Sceptre) | Adds 4 to 7 Fire Damage to Attacks with this Weapon per 10 Strength |
| Replica Alberon's Warpath (boots) | (15-18)% increased Strength; Adds 1 to 80 Chaos Damage to Attacks per 80 Strength; Cannot deal non-Chaos Damage |
| The Iron Fortress (body) | +(60-120) to Strength; +1% Chance to Block Attack Damage per 50 Strength; Strength's Damage Bonus instead grants 3% increased Melee Physical Damage per 10 Strength |
| Iron Heart (body, no longer obtainable) | the same Strength's Damage Bonus line |
| Abberath's Hooves (boots) | 1% increased Fire Damage per 20 Strength |
| Geofri's Sanctuary (body) | +2 maximum Energy Shield per 5 Strength |
| Xoph's Blood (amulet) | 10% increased Strength |
| Astramentis (amulet) | +(80-100) to all Attributes |

## Dexterity
| Unique | Payoff line |
|---|---|
| Garukhan's Flight (boots) | +(30-40) to Dexterity; +2 to Maximum Life per 10 Dexterity; 30% increased Movement Speed |
| Fractal Thoughts (helmet) | 15% increased Dexterity if Strength is higher than Intelligence; crit multiplier if Dexterity is higher than Intelligence; 1% increased Elemental Damage per 10 Dexterity; +2 to Maximum Life per 10 Intelligence |
| Wildwrap (body, no longer obtainable) | 15% increased Dexterity; 1% increased Damage per 15 Dexterity |
| Willowgift (amulet) | 15% increased Dexterity |
| Hand of Wisdom and Action (claw) | (8-12)% increased Dexterity and Intelligence; 1% increased Attack Speed per 25 Dexterity |
| Hand of Thought and Motion (claw) | Adds 1 to 12 Lightning Damage to Attacks with this Weapon per 10 Dexterity; 5% increased Critical Strike Chance per 25 Intelligence |

## Intelligence
| Unique | Payoff line |
|---|---|
| Hand of Wisdom and Action (claw) | Adds 1 to 12 Lightning Damage to Attacks with this Weapon per 10 Intelligence |
| Mask of the Stitched Demon (helmet) | +1 to Maximum Life per 2 Intelligence; Strength gives no life; cannot gain Energy Shield |
| Shaper's Touch (gloves) | +2 Accuracy Rating per 2 Intelligence; +1 Life per 4 Dexterity; +1 Mana per 4 Strength; 1% increased Energy Shield per 10 Strength |
| Inya's Epiphany (boots) | (5-8)% increased Intelligence; 5% increased Damage per Power Charge |

Hand of Thought and Motion is a Dexterity and Intelligence hybrid: its added lightning reads Dexterity, while
Hand of Wisdom and Action reads Intelligence. Read the line before choosing the claw.

## Mana
| Source | Payoff line |
|---|---|
| Indigon (helmet) | (6-10)% increased maximum Mana; (20-25)% increased Spell Damage for each 200 total Mana you have Spent Recently, up to 2000%; skills cost (50-60)% more per 200 mana spent |
| Archmage Support | lightning damage equal to 14% of maximum unreserved mana at level 20, costing 5% of unreserved mana |
| Whispers of Infinity (amulet) | (5-10) to (20-25) Added Attack Chaos Damage per 100 Maximum Mana; (40-60)% reduced maximum Mana; Skills Cost Energy Shield instead of Mana or Life |
| Mindspiral (helmet) | Gain (10-15)% of Maximum Mana as Extra Maximum Energy Shield |
| Omeyocan (boots) | 20% increased Evasion Rating per 500 Maximum Mana |
| Power of Purpose (Timeless keystone) | 80% of maximum mana converted to twice as much armour |
Indigon's ramp depends on "mana spent recently": set it in config (`search_config(query="Mana Spent")`).

## Armour and Evasion
| Unique | Payoff line |
|---|---|
| Dreamfeather (sword) | 1% increased Attack Damage per 450 Evasion Rating |
| Replica Dreamfeather (sword) | 1% increased Attack Damage per 450 Armour |
| Queen of the Forest (body) | 25% reduced Movement Speed; 1% increased Movement Speed per 600 Evasion Rating, up to 75% |
| Transcendence (Timeless keystone) | armour applies to elemental hits instead of physical; −15% maximum elemental resistances |
`guide('defences')` explains how these keystones change EHP.

## Ward
| Unique | Payoff line |
|---|---|
| Ynda's Stand (belt) | Gain Ward instead of 50% of Armour and Evasion Rating from Equipped Body Armour |
| Nightgrip (gloves) | (33-48)% increased Ward; Gain Added Chaos Damage equal to 10% of Ward; 75% of Damage taken bypasses Ward |
| Olroth's Charge (boots) | (50-80)% increased Ward |
| Medved's Challenge (gloves) | (30-50)% increased Ward |
| Faithguard (helmet) | (25-35)% increased Ward; (40-60)% faster Restoration of Ward |
Ward absorbs hits before life and comes back 2 s after it breaks; most bases with Ward are Expedition items.

## Charges
| Unique | Payoff line |
|---|---|
| Ralakesh's Impatience (boots) | choose Endurance, Frenzy or Power: −1 to that maximum and Count as having maximum number of those Charges; Corrupted Blood cannot be inflicted on you; (15-25)% increased Movement Speed |
| Badge of the Brotherhood (amulet) | Your Maximum Frenzy Charges is equal to your Maximum Power Charges; (7-10)% increased Cooldown Recovery Rate of Travel Skills per Frenzy Charge; (7-10)% increased Effect of Elusive per Power Charge |
| Kaom's Way (ring, no longer obtainable) | +1 to Maximum Endurance Charges |
| Inner Conviction (Timeless keystone) | Power Charges instead of Frenzy Charges; 3% more spell damage per Power Charge |
Base maximums are 3 of each; "count as having maximum" lines need no config, while normal charges need
`useFrenzyCharges` and the other charge switches (`guide('buffs')`, `guide('damage')`).
