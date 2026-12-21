# Passive tree: points, node types, masteries, jewels and ascendancies

## Points
- Passive points: (level − 1) from levels, plus quest rewards (cumulative by level in PoB's act table: 2 at
  12, 4 at 22, 6 at 32, 7 at 40, 9 at 44, 12 at 50, 15 at 54, 18 at 60, 20 at 64, 23 at 67+), plus
  `ExtraPoints` (bandit "None"/kill all = +1, some items/anoints grant more). At level 100: 99 + 23 + 1 = 123.
  `build_info.passivePoints` shows used vs available; PoB warns when over budget.
- Ascendancy points: 2/4/6/8 after Normal/Cruel/Merciless/Eternal labyrinth (PoB suggests levels 33/55/68/75).
- Bloodline / secondary ascendancies share the 8 normal ascendancy points (selected per passive spec via set_character(secondary_ascendancy=...)). See `guide('covens')`.

## Node types
`Normal` (small), `Notable`, `Keystone` (rule-changing), `Mastery` (choose one effect; each effect can be used
once per tree), `Socket` (jewel socket), `ClassStart`, `AscendClassStart`, ascendancy nodes.
`passive_info` shows stats, links, the path from the current tree (`path`), and `removingAlsoRemoves`.

## Allocation rules
- Nodes must connect to your class start. `allocate_passives` takes the shortest path automatically and
  reports `pointsSpent`; `pointsToAllocate` in search results is the path length.
- Masteries are allocated with an effect: `allocate_passives([{node: "Life Mastery", effect: "..."}])` or
  `set_mastery`. A mastery is available once any notable in its cluster is allocated (it is then adjacent).
- Deallocating a node also removes nodes that would be disconnected.
- Intuitive Leap / Thread of Hope / Impossible Escape allow nodes in a jewel radius without connection.

## What PoB does not calculate
About 96% of passive lines, 89% of ascendancy lines and 76% of mastery lines are modelled. The rest (mostly
"chance to gain a charge on X", "on kill" triggers, utility effects) are dropped entirely: `passive_info` lists
them in `notCalculatedByPoB`, and `unsupported_mechanics(scope="tree", query=...)` searches them all.
Model their steady-state effect yourself: each finding's `model.config` names the Configuration options for
the same mechanic (e.g. Vanquisher's Crush -> `conditionEnemyCrushed`) and `model.customMod` the condition-free
line PoB parses. Every parsed modifier of every node reaches the calculation (tested by allocating the whole tree).

## Jewels on the tree
- Socket a jewel by equipping it with `slot` = the socket node id/name after allocating the socket.
- Cluster jewels in outer sockets generate new nodes; allocate them by name afterwards.
- Timeless jewels (Glorious Vanity, Lethal Pride, Brutal Restraint, Militant Faith, Elegant Hubris, Heroic Tragedy
  from the Kalguuran, and the five Abyss timeless jewels Festering Vengeance, Extinguishing Grasp, Baleful Dominion,
  Destructive Aspiration and Reclaimed Malevolence) transform notables/keystones within radius according to seed
  and conqueror; `passive_info` shows each conquered node's `conqueredBy` (conqueror, seed) and its new stats, and
  `search_passives` finds them.
- Thread of Hope, Impossible Escape and Intuitive Leap let you take passives in their radius unconnected: those cost
  1 point (`pointsToAllocate`, `rank_passives` and `allocate_passives` count only the passive itself).
- Passives granted by items (Forbidden Flame + Flesh pairs, anoints) are not allocated nodes; `allocated_passives`
  lists them under `grantedByItems`.

## Anoints
Amulets (and some other items with Blight enchants) can "Allocate <Notable>": add the line to the item or use
`equip_unique(..., extra_mods="Allocates Notable Name")`. `search_anoints` gives the oil recipe. Keystones cannot be
anointed. 3.30 adds Prismatic Oil, used in 33 recipes (e.g. Tranquility, Force of Darkness, Aspect of Stone).
`Putrid Seed` grows four random passives when anointed, shaped by the oils used. Oil tiers and anoints by
budget: guide('gear').

## Finding good nodes
- `rank_passives(stat=...)` evaluates every reachable node (within `max_distance`) with PoB's calculator:
  `gain` (node alone), `pathGain` (including path nodes), `perPoint` (pathGain / points needed).
- `rank_passives(mode="remove")` finds the least valuable allocated nodes to refund.
- Defensive notables rarely show DPS gain; rank them with `stat="TotalEHP"`, `"Life"`, `"EnergyShield"`,
  `"SpellSuppressionChance"`, or `"BlockChance"` as appropriate.
- Tree URLs: `export_tree_url` / `import_tree_url` (official pathofexile.com format).
