# Items: text format accepted by equip_item, slots, and crafting data

`equip_item` takes the same text as Path of Building's "Create custom" box or an in-game Ctrl+C copy.

## Minimal rare
```
Rarity: Rare
Storm Shell
Vaal Regalia
Item Level: 86
Quality: 20
Sockets: B-B-B-B-B-B
Implicits: 0
+102 to maximum Energy Shield
+95 to maximum Life
+46% to Lightning Resistance
+44% to Cold Resistance
{crafted}+30 to Intelligence
```
Rules:
1. Line 1 `Rarity: Normal|Magic|Rare|Unique|Relic`; then the item name; then the exact base type
   (`search_bases`). Magic/normal items may use a single line containing the base.
2. Optional headers: `Item Level: N`, `Quality: N`, `Sockets: R-G-B B` (`-` links, space breaks the group),
   `LevelReq: N`, influence lines (`Shaper Item`, `Elder Item`, `Crusader Item`, `Redeemer Item`,
   `Hunter Item`, `Warlord Item`, `Searing Exarch Item`, `Eater of Worlds Item`), `Corrupted`, `Mirrored`,
   `Fractured Item`, `Synthesised Item`.
3. `Implicits: N` followed by exactly N implicit lines, then explicit lines. Omitting it means 0 implicits
   unless the base has a fixed implicit PoB adds automatically.
4. Line prefixes: `{crafted}` bench mod, `{fractured}`, `{enchant}` (lab/anoint), `{scourge}`, `{crucible}`,
   `{exarch}`/`{eater}` eldritch implicits, `{custom}` free-form, `{range:0.5}` roll position within a
   `(min-max)` range (0 = min, 1 = max), `{tags:...}` informational.
5. Ranges: write `+(80-89) to maximum Life` with `{range:1}` for a max roll, or simply write the rolled number.
6. In-game copy format (with `--------` separators, "Requirements:", "Item Level:") is also parsed.

## Uniques
`equip_unique(name, variant, extra_mods)`; `search_uniques(detail=true)` shows variants and full text.
Ranges default to the middle of each roll unless you supply text. Corruptions/anoints go in `extra_mods`,
e.g. `Allocates Whispers of Doom` (anoint) or `{enchant}...`.

## Jewels
- Regular jewels: `Rarity: Rare`, name, `Cobalt Jewel` / `Crimson Jewel` / `Viridian Jewel` / `Prismatic Jewel`.
  Abyss jewels need an abyssal socket (on belts/abyss items) or a tree socket.
- Equip into a tree socket by giving `slot` as the socket node id or name (allocate the socket first:
  `search_passives(node_type="socket")`). Radius jewels (Thread of Hope, Timeless jewels) affect nodes around it.
- Cluster jewels: `craft_rare(base="Large Cluster Jewel", cluster="Fire Damage", passives=8, mods=["Burning Bright",
  "Smoking Remains", "Widespread Destruction"])` writes the enchant lines and takes only notables that roll with
  that enchant: Large 8-12 passives, 2 sockets, 3 notables (2 prefix + 1 suffix); Medium 4-6 passives, 1 socket,
  2 notables; Small 2-3 passives, no socket, 1 notable. Jewels allow 2 prefixes and 2 suffixes, and
  `"35% increased Effect"` needs item level 84. PoB orders Large notables by sort order and the middle one lands
  on the back slot, so put the notable you can skip there (`Smoking Remains` in this recipe; guide('gear')).
  `search_mods(base, cluster=...)` lists them. By hand the lines are `Adds 8 Passive Skills`,
  `2 Added Passive Skills are Jewel Sockets`, `Added Small Passive Skills grant: 12% increased Fire Damage`,
  `1 Added Passive Skill is <Notable>`. Socket into an outer jewel socket; PoB builds the subgraph, then
  allocate the generated nodes by name (`rank_passives` ranks them).
- Timeless jewels: `Glorious Vanity`, `Lethal Pride`, etc. with the seed/conqueror line from the item (e.g.
  `Commanded leadership over 10000 warriors under Kaom`, then `Passives in radius are Conquered by the Karui`);
  PoB transforms nodes in radius. `equip_unique` rolls the middle seed; write the item with `equip_item` for an
  exact seed. Also timeless: `Heroic Tragedy` (Kalguuran: Vorana, Uhtred, Medved) and the five Abyss jewels
  `Festering Vengeance`, `Extinguishing Grasp`, `Baleful Dominion`, `Destructive Aspiration` and
  `Reclaimed Malevolence` (`Subjugating 4050 souls in the thrall of Tecrod`).

## Flasks and tinctures
Slots `Flask 1`..`Flask 5`. Use `set_flask_active` to decide whether their effects count (PoB's
"use flask" checkboxes). Utility flask suffixes/prefixes come from `search_mods(base="Quicksilver Flask")`.
- Craft them with `rarity="magic"`; there are no flask or tincture bench crafts. Requests match mod text, not
  affix names: `"Immunity to Bleeding"` finds the Iguana suffix, `"Iguana"` finds nothing.
- Legacy suffixes have weight 0 and cannot roll (attack or cast speed during effect, `of Staunching`, `of Heat`,
  `of Dousing`, `of Grounding`, `of Curing`).
- Instilling (`"Used when Charges reach full"`) and Enkindling enchants go in `enchants`; Enkindling takes two
  entries, the bonus and `"Gains no Charges during Effect"`. PoB does not parse either kind: use `set_flask_active`.
- Tinctures work with melee weapon attacks only. Bases, request words and recipes: guide('gear').

## Slots
`Weapon 1`, `Weapon 2` (offhand/shield/quiver), `Weapon 1 Swap`, `Weapon 2 Swap`, `Helmet`, `Body Armour`,
`Gloves`, `Boots`, `Amulet`, `Ring 1`, `Ring 2`, `Ring 3` (some trees), `Belt`, flasks, tree jewel sockets,
abyssal sockets on items. `list_items(include_empty=true)` shows what exists.

## Realistic crafting
- `craft_rare(base, mods=[...], item_level=84)` writes a rare from requests such as "maximum Life",
  "+40% to Fire Resistance" (a number picks the tier and roll reaching it) or "crafted: Cold Resistance":
  each takes the best tier at the item level (`tier=2` for the next, `roll` 0-1 for the position in the range),
  within the affix limits, one mod per group, one essence mod and the bench-craft limit. `skipped` says why a
  request did not fit and lists other wordings; `equip=true` equips it. `rarity="magic"` makes a magic item
  (one prefix, one suffix, one bench craft): the only kind for flasks and tinctures. `enchants=["Allocates
  Constitution"]` adds anoints or lab enchants and counts them in `Implicits:`.
- Requests match words of the mod text (numbers as `#`) and the shortest matching mod wins; affix names such as
  `Alchemist's` never match. 3.30 life tiers top at +(100-114) on rings up to +(175-189) on body armour.
- `craft_rare` has no implicits parameter. Eldritch implicits go into `equip_item` text as `{exarch}` / `{eater}`
  lines counted in `Implicits:`, e.g. `{exarch}+1% to all maximum Resistances` and
  `{eater}+(15-16)% to all Elemental Resistances` on a body armour; `craftCheck` ignores implicits.
  Slot-by-slot tiers and budgets: guide('gear').
- `rank_item_mods(slot, stat="TotalEHP")` adds each mod family the slot's rare (or `base`) can still get at its best
  tier and ranks them by the stat change PoB calculates; `fits` says whether a prefix/suffix of that kind is free
  and `request` goes straight into `craft_rare`. `source="crafted"` ranks bench crafts.
- `search_mods(base, source="natural")` lists prefixes/suffixes that can roll on the base, with `level`
  (minimum item level) and `weight` (0 = impossible). Rares have at most 3 prefixes and 3 suffixes,
  only one mod per `group`.
- `source="crafted"` = crafting bench options (count toward the affix limit, one bench craft unless
  "can have multiple crafted modifiers"); `source="essence"` = guaranteed essence mods; `source="veiled"`
  = Betrayal unveils. Influences unlock influenced mods: pass `influences=["Shaper"]`.
- `equip_item` and `get_item` return `craftCheck` for rare and magic items: whether the explicit lines fit
  mods the base can have (natural for its influences and item level, essence, veiled, bench crafts), the
  prefix/suffix counts against the limits (jewels 2/2, magic 1/1), the group each line was read as, and
  `issues` such as a value outside every tier, a fourth prefix, two mods of one group or two bench crafts.
  Repeated lines are summed as the game shows them; without `Item Level:` every tier counts.
- `search_enchantments(slot="Helmet")` lists lab enchants; `search_anoints` lists amulet anoints.
- Lines that PoB cannot parse show `[NOT SUPPORTED BY POB]` and do nothing in calculations, even when only part
  of the line is unrecognised; `parse_mod` shows exactly how a line is interpreted and
  `unsupported_mechanics(query="<unique>")` lists a unique's ignored lines before you equip it.

## Comparing
`compare_items(candidates=[{text}, {unique}], slot=...)` evaluates each candidate in place of the equipped
item with PoB's calculator, without changing the build, and reports stat changes.
