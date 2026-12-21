# Endgame: content stages, the numbers a build needs for each, and current-patch systems

PoB calculates a build's DPS and defences; this guide gives the targets to compare them with. The DPS and max-hit
ladders are community conventions (no official source): use them as ranges, not pass/fail lines. Patch facts
are from the official 3.27-3.30 patch notes (poedb `Version_3.30.0` etc.) unless marked otherwise.

## Stage ladder after the campaign
| Stage | Area level | Typical character level | What it asks of the build |
|---|---|---|---|
| White maps T1-5 | 68-72 | 68-76 | Fix campaign resistance holes; Merciless lab (6 ascendancy points) |
| Yellow maps T6-10 | 73-77 | 75-84 | Steady clear; Eternal lab at 75+ (8 points) |
| Red maps T11-16 | 78-83 | 82-92 | Real defences; voidstones turn the Atlas into T16 |
| Nightmare maps (replaced Tier 17 in 3.28) | ~84 | 90+ | Harsh rare-only mod pool; bosses drop uber fragments (community knowledge) |
| Pinnacle bosses: Searing Exarch, Eater of Worlds, Maven, Uber Elder, Sirus, Shaper, Elder, Incarnations | 84-85 | 88-95 | Single-target DPS and max hit |
| Uber pinnacle bosses | 85+ | 92+ | Top single target, max hit and recovery |
| Other: Delirium/Simulacrum, Legion, Breach, Expedition, Ultimatum, Sanctum, deep Delve | varies | varies | Legion/Breach/Delirium need clear AND single target |

Deaths in maps cost about 10% of the level's experience: past ~92 defences gate levelling more than damage.

## How PoB's numbers relate to content
- `enemyIsBoss` defaults to "Guardian/Pinnacle Boss" (higher enemy resistances, armour and evasion). That is the
  right setting for the DPS ladder below. "Uber Pinnacle Boss" adds 70% less damage taken, so its DPS is about
  0.3x the pinnacle number; "No" or "Standard Boss" give higher DPS that only applies to maps.
- Boss skill presets in the config (Shaper ball/slam/beam, Sirus meteor, Exarch ball, Eater beam, Maven fireball,
  Atziri Flameblast, Cortex degen) set enemy damage for max-hit checks (`BossSkills.lua`, default roll range 70):

| Preset | Type | Pinnacle | Uber | Notes |
|---|---|---|---|---|
| Shaper Slam | Physical | 13,710 | 23,980 | Uber: cannot be blocked, evaded or suppressed |
| Sirus Meteor | Phys + 75% ele/chaos | 31,261 | 49,866 | 25/25/25% chaos/fire/lightning |
| Maven Memory Game | Cold/Fire/Light | 28,923 | 30,615 | Cannot be blocked or suppressed |
| Atziri Flameblast | Fire | 77,374 | 81,200 | 8/10% fire pen; Pinnacle already counts as uber |
| Eater Beam | Lightning | 23,991 | 25,177 | |
| Maven Fireball | Fire | 16,615 | 35,349 | Uber: 30% fire pen |
| Exarch Ball | Fire | 16,557 | 17,375 | Cannot be blocked or suppressed |
| Shaper Ball | Cold | 12,944 | 13,584 | 25/40% cold pen |
- Check config before trusting a number: enemy shocked or exposed, curses, Wither, always-max charges, flasks,
  rage, "killed recently", Onslaught, shotgunning projectiles, maximum DoT stacks, assumed minion counts, Blood
  Shrine buffs, and Full DPS summing skills that cannot all run at once.
- Clear speed is not in PoB DPS: it comes from area, projectile count, chain/pierce/fork, on-kill effects and
  movement speed. Report it separately.

## DPS targets (PoB Full/Combined DPS against the pinnacle preset; community ranges)
| Content | Comfortable | Notes |
|---|---|---|
| White/yellow maps | 200k-500k | AoE matters more than the number |
| Early red maps T11-13 | 0.5-1M | |
| T16 and juiced red maps | 1.5-3M | |
| Normal pinnacle bosses | 3-5M | ~2M possible with good play |
| Nightmare maps and their bosses | 5-15M | 10M+ often called comfortable |
| Uber pinnacle bosses | ~10M minimum, 20-35M+ comfortable | ~3M minimum on the uber preset |

DoT and minion builds read `TotalDot` / `FullDPS`; ramp-up builds (poison stacks, totems, brands) need margin.

## Defence targets (community ranges at level 90+; floors before damage)
| Layer | Red maps | Pinnacle | Uber / Nightmare |
|---|---|---|---|
| Elemental resistances | 75% (cap) | 75%, +max res helps | 75%+, more max res |
| Chaos resistance | 0% or more | 30%+ | 50-75% (or CI) |
| Life (or ES for ES builds) | 5-6k (8-10k ES) | 6-7k | 7k+ (10k+ ES) |
| Physical max hit | 10k+ | 15-20k | 25-30k+ |
| Elemental max hit | 15-30k | 50k+ | 60-80k |
| Chaos max hit | 8k+ | 8-10k | 10-15k |

- Read max hits with `get_stats(query="MaximumHitTaken")` with guard skills and flasks off.
- Spell suppression prevents 40% of suppressed spell damage; Dex/evasion builds usually aim for 100% chance.
  Block and spell block cap at 75%.
- Ailments: freeze protection is the first must-have (`Purity of Elements`, `Arctic Armour`, upgraded Brine King,
  freeze-immunity flask, or Charge Mastery), then chill, shock,
  ignite, bleed/Corrupted Blood and poison handling, and curse effect reduction. See `guide('layering')` for full
  ailment, crit, stun, reservation and physical-taken-as recipes.
- Recovery: leech, regeneration, recoup or life on block; the build needs one that works on its usual map mods.

## Map mods that can stop a build
No regeneration, no leech, less recovery rate, reduced maximum resistances, elemental weakness or vulnerability,
temporal chains, enfeeble, monsters avoid ailments, reduced flask charges, less cooldown recovery, extra damage as an
element, penetration and crit. Since 3.29 the patch notes replace percentage reflect with Thorns (rare monsters
deal fixed retaliation damage your defences mitigate; the notes give 800 physical and 1500 elemental for red
maps). Those Thorns figures are patch-note values, not PoB data: PoB's `ModMap.lua` still models the old
"Monsters reflect 13/15/18% of Physical/Elemental Damage" prefixes by Map Tier, and `unsupported_mechanics`
estimates reflect from them. Note which of these mods the build cannot run; map-mod configuration and boss
presets are in `guide('bossing')`.

## Current-patch systems (3.27-3.30) that change build plans
Full detail, tables and MCP workflows: `guide('covens')`.
- **Bloodlines** (base game since 3.27): secondary ascendancies unlocked per character by defeating specific
  endgame bosses. They share the 8 ascendancy points, so points in a Bloodline come out of the main Ascendancy.
  Select first with `set_character(secondary_ascendancy=...)` (display name such as "Velka Bloodline" or internal
  ID such as "Brinerot"), then `allocate_passives`; `list_classes` lists them. Plan them as an endgame stage.
- **Wickerman and Viscera** (3.30 Covens of Umbra league): Viscera go into four Wickerman slots (`Head`, `Body`,
  `Arm`, `Leg`) with real build power (e.g. "more maximum Life" or "more maximum Lightning Damage"). Equip them
  with `equip_item` text (name, base, `Implicits: 1`, the line); they need the 3.30 tree or PoB silently ignores
  them. `search_viscera` lists them and `equip_viscera` equips one at a chosen roll. Treat them as late,
  league-only upgrades.
- **3.30** also: scarabs replaced by Threads, Atlas tree rebuilt (150 points), Item Tier rares from Act 6, Arcane Link and
  Fireball of Radiation gems. PoB 2.68 added Baleful Dominion, a Kurgal Hypnotic Eye timeless jewel from Zorath,
  Vile Assembled that grants the Reconstructed Essence keystone, and Blood Shrine buffs, whose config options only
  appear and apply with Waxen Soul.
- **3.29**: any gem fits any socket colour; new 3.29 keystones Bitter Frost, Roiling Tempest and Voracious Flame,
  plus the Occultist notable Unhallowed Rite; non-spectre minions no longer pause to attack (big minion DPS gain);
  Assassin Mystical Infusion now Bifurcates spell crits; Hierophant Ritual of Awakening is 3% more per totem; skill
  cost reductions on the passive tree became Cost Efficiency.
- **3.28**: Grafts removed (do not suggest them); Tier 17 maps became Nightmare Maps; Guardian gained Marshal of
  Divinity.

## Pantheon
Unlocked during the campaign. Upgrades need the souls of specific map bosses: since 3.30, a Divine Vessel used on
a map makes it Deified, and certain bosses killed there drop a filled vessel.
- Major: `TheBrineKing` (stun protection only if stunned in the past 2 s; upgraded Belcer gives 100% avoid
  freeze; default mapping pick when freeze is not covered), `Arakaali` (damage over time, chaos), `Solaris`
  (single-target physical and crit damage; bossing), `Lunaris` (physical reduction and movement among many
  enemies; mapping).
- Minor: `Gruthkul` (physical), `Garukhan` (60% reduced shock effect), `Abberath` (60% less ignite duration,
  not immunity), `Shakari` (50% less poison duration; immune at 3+ poisons), `Ralakesh` (25% reduced phys DoT
  while moving, no extra moving bleed damage, Corrupted Blood immunity only at 5+ stacks — not bleed immunity),
  `Yugul` (base soul: you and your minions prevent +50% of reflected damage, 50% chance to reflect hexes; the
  Varhesh upgrade adds 30% reduced effect of curses on you), `Ryslatha` (life flasks), `Tukohama` (stationary).
- Set them with `set_character(pantheon_major=..., pantheon_minor=...)` using exactly these values (other
  spellings are accepted silently and do nothing); check `statChanges`.
