# Progression: planning a build from level 1 to endgame, stage by stage

A finished level-90 build cannot be played at level 12: gem level requirements, passive and ascendancy points,
links, uniques and money all arrive over time. A complete build answer says what to play and wear at each stage
and when to switch. Game facts below come from PoB's own data (quest points, lab levels, gem and item level
requirements) and the official patch notes; leveling-skill advice is community practice.

## Stage ladder
| Stage | Character level | Passive points | Ascendancy points | Resistance penalty | Typical links | Milestones |
|---|---|---|---|---|---|---|
| Acts 1-3 | 1-~33 | level-1 plus 2 quest points by Act 2, 4 by Act 3, +1 for killing all bandits | 0, then 2 after Normal lab (area 33) | none | 3, a lucky 4 | Siosa (Act 3 Library) sells every Act 1-3 gem |
| Acts 4-5 | ~33-45 | +6 by Act 4, +7 by Act 5 | 2 | -30% after Act 5 Kitava | 4 | Normal lab if skipped |
| Acts 6-10 | ~45-68 | +9 / 12 / 15 / 18 / 20 by Acts 6-10 | 4 after Cruel lab (area 55) | -60% after Act 10 Kitava | 4, sometimes 5 | Lilly Roth (Act 6) sells nearly every gem; 3.30 Item Tier rares drop from Act 6 |
| Early maps | 68-80 | 23 quest points total | 6 after Merciless lab (area 68), 8 after Eternal lab (area 75) | -60% | 5, then 6 | Cap resistances, swap to final skill if not done |
| Red maps and pinnacles | 80-95 | level-1 + 23 + bandit | 8; a Bloodline shares these points | -60% | 6 | Guide `endgame` for targets |

- Resistance penalties also hit chaos resistance. After Act 10 the character sheet needs 135% elemental resistance
  for 75%. PoB's `resistancePenalty` config defaults to the Act 10 value; set the Act 5 value or none for early stages.
- Typical end-of-act levels for a normal player: A1 12-14, A2 22-24, A3 31-33, A4 40-42, A5 ~45, A6 50-52,
  A7 55-57, A8 60-62, A9 64-66, A10 67-70.
- 3.30 Covens of Umbra league: disrupting coven rites lets you add Fates to an area's boss (harder, more
  rewards); optional.

## Quest points, bandits and labyrinths (PoB `Build.lua` and `CalcSetup.lua`)
| Act reached | Suggested level | Cumulative quest points |
|---|---|---|
| Act 1 | 1 | 0 |
| Act 2 | 12 | 2 |
| Act 3 | 22 | 4 |
| Act 4 | 32 | 6 |
| Act 5 | 40 | 7 |
| Act 6 | 44 | 9 |
| Act 7 | 50 | 12 |
| Act 8 | 54 | 15 |
| Act 9 | 60 | 18 |
| Act 10 | 64 | 20 |
| After Act 10 | 67 | 23 |
- Usable passive points = (level − 1) + quest points + 1 if all bandits are killed, so 99 + 23 + 1 = 123 at
  level 100 before tree or league extras.
- Bandits (Act 2): Alira +15% to all elemental resistances, Kraityn +8% increased movement speed, Oak +40 maximum
  life, Kill all +1 passive point. Set it with `set_character`.
- Labyrinth levels PoB suggests: Normal 33, Cruel 55, Merciless 68, Eternal (Uber) 75, two ascendancy points each.

## Gem availability
- Acts 1-3: quest rewards and vendors offer class-restricted choices; Siosa then sells all of them to any class.
  Lilly Roth (Act 6) sells almost every normal skill and support gem at level 1.
- Never sold: Enlighten, Empower, Enhance, Exceptional gems (endgame drops since 3.28) and transfigured gems.
  Exceptional gems include the four active Pact spells; Awakened Empower, Enlighten and Enhance are Exceptional,
  while the other Awakened supports are legacy. Exceptional gems cannot be imbued (`guide('covens')`).
  Transfigured gems come from drops, trade, or the Divine Font after any labyrinth.
- Level requirements gate gems at level 1 of the gem. The milestones in PoB's gem data are 1, 4, 8, 10, 12, 16,
  18, 24, 28, 31, 34 and 38 (a few late gems need 72):

  | Level | Examples |
  |---|---|
  | 1 | Raise Zombie, Freezing Pulse, Spark |
  | 4 | Summon Raging Spirit |
  | 8 | Added Fire, Faster Attacks, Minion Damage, Infernal Legion, Unbound Ailments, Void Manipulation |
  | 10 | Wither |
  | 12 | Arc, Toxic Rain, Essence Drain |
  | 16 | Righteous Fire |
  | 18 | Elemental Focus, Controlled Destruction, Melee Physical Damage, Deadly Ailments |
  | 24 | Alchemist's Mark, Despair |
  | 28 | Boneshatter |
  | 31 | Inspiration, Swift Affliction, Burning Damage, Critical Strike Affliction |
  | 38 | Spell Echo, Multistrike, Brutality, Greater Multiple Projectiles, Unleash, Ignite Proliferation, Bonechill |

  `gem_info` shows the gem's requirement at each level.
- Since 3.29 any gem fits any socket colour, so socket colours no longer limit leveling links. A gem whose colour
  (R, G or B) matches its socket gets +10% quality; PoB needs `add_skill_group(slot=...)` and the gem order to match
  the socket colours. White sockets give no bonus unless the item says it always grants the socket colour bonus.

## Leveling skills and the switch to the final skill
- Hit spells: Freezing Pulse, Spark, Rolling Magma, Arc, Holy Flame Totem early; switch when the final spell's key
  supports (often level 18-38) and a 4-link exist, usually Acts 3-6.
- Attacks: Splitting Steel, Ground Slam/Sunder, Perforate, Caustic Arrow, Galvanic or Lightning Arrow early;
  Boneshatter requires level 28, so it is an Act 3+ switch, not an Act 1-2 starter. Replace the weapon every 5-10
  levels; damage follows the weapon.
- Minions: Summon Raging Spirit (Infernal Legion at 8), Raise Zombie, Absolution (Templar).
- DoT: Caustic Arrow / Toxic Rain, Essence Drain + Contagion, Righteous Fire once life and regeneration allow.
- Rule: switch when the gems are available by level, the build has a 4-link, mana cost is sustainable, and any
  required unique is affordable. Builds that need a specific unique wait until maps.

## Leveling gear
| Item | Level | Use |
|---|---|---|
| Tabula Rasa | 1 | Six linked sockets, no defences |
| Goldrim | 1 | All resistances on a helmet |
| Wanderlust | 1 | Movement speed, freeze immunity |
| Lifesprig / Axiom Perpetuum | 1 / 10 | Caster weapons with +level or spell damage |
| Redbeak, Silverbranch, Quill Rain | 1, 1, 5 | Early attack weapons |
| Karui Ward | 5 | Projectile damage and movement speed |
| Praxis / Le Heup of All | 22 / 24 | Mana cost / damage and resistances |

Common map-stage uniques and their requirements: Headhunter 40, Mageblood 44, Nimis 48, Ynda's Stand 52,
Ashes of the Stars 60, Badge of the Brotherhood 60. Tabula Rasa and Goldrim have no level
requirement. `guide('stacking')` covers the attribute and charge uniques.

- Priorities: movement-speed boots, life on every slot, resistances (bench-craft the gaps), a current weapon or a
  +gem-level caster weapon.
- Vendor recipes (community practice, not PoB data; check them in game): movement-speed boots from boots and a
  Quicksilver Flask, added elemental damage weapons from a weapon and an elemental flask, and increased physical
  damage weapons from a weapon and a Rustic Sash.

## Building the stages with the tools
Each stage is a PoB loadout (a passive tree, item set, skill set and config set sharing one name, as in the
desktop app's Loadouts dropdown), so one build code carries every stage:
1. Build the endgame version first (the goal), then `manage_loadouts(action="rename", name="Default",
   new_name="Endgame")` (a new build starts with one loadout named "Default").
2. For each earlier stage, from the latest back: `manage_loadouts(action="create", name="Act 4-10 (33-68)",
   copy_from=<next stage>)` copies that loadout and switches to it (`blank=true` starts from an empty Scion tree
   instead). Level, bandit and pantheon are shared by all loadouts, so `set_character(level=N)` before judging a
   stage. In the stage: `set_config` the matching `resistancePenalty`; trim the tree to
   `build_info.passivePoints.availableAtLevel` (`rank_passives(mode="remove")`, then re-add with `mode="add"`); keep
   ascendancy points to the stage's count (`build_info.ascendancyPoints`); set gem levels the character can have
   and drop gems whose requirement is above level N; equip leveling or budget items (`equip_unique`, `craft_rare`
   with low tiers, `item_level` near the stage); check `build_audit`.
3. `manage_loadouts(action="switch", name=...)` moves between stages; `manage_loadouts()` lists them. Each
   loadout's tree, gems, items and config change on their own, and `remove_item` keeps items still equipped in
   other loadouts (only deleting from inventory when unused elsewhere). `undo` reverts loadout changes too.
4. Before `export_build`, switch to the loadout you present first and restore the final level
   (`set_character(level=...)`); loadouts are saved in the code. `price_build(loadout=...)` prices each stage.
5. Write the plan into `notes`: per stage the skill, links, key passives in order, gear, ascendancy order, and the
   switch points.
6. Passive order: take life and the damage nodes nearest the start for the leveling skill first, path toward the
   final skill's clusters, and leave late-value nodes (cluster jewel sockets, big defensive wheels) for maps.
