# Minions, spectres and Animate Guardian

Verified against Path of Building Community v2.69.1 (`Data/Spectres.lua`, `CalcPerform.lua`, `CalcActiveSkill.lua`)
and `add_spectre` lookup logic. Always inspect minion stats with `get_stats(actor="minion")` and
`explain_stat(..., actor="minion")`.

## Adding spectres (`add_spectre`)
- Lookup checks an exact ID first, then case-insensitive name or ID. `Data/Spectres.lua` has 1,858 entries and
  **196 duplicate names**; an ambiguous name fails and prints the candidate IDs, so pass the exact ID below.
- Spectre buffs and curses default to on (`raiseSpectreEnableBuffs`, `raiseSpectreEnableCurses`).

### Verified utility spectres
| Name | Exact ID | Modelled in PoB? |
|---|---|---|
| Carnage Chieftain | `Metadata/Monsters/BloodChieftain/MonkeyChiefBloodEnrage` | Mass Frenzy **not** modelled; set `minionsUseFrenzyCharges` / `useFrenzyCharges` |
| Host Chieftain | `Metadata/Monsters/BloodChieftain/MonkeyChiefBloodParasite` | Mass Power **not** modelled; set `minionsUsePowerCharges` / `usePowerCharges` |
| Arena Master | `Metadata/Monsters/AtlasExiles/AdjudicatorInfluenceMonsters/AdjudicatorGrandMasterSpectre` | Presence buff modelled (damage, attack/cast/move speed) |
| Spectral Leader | `Metadata/Monsters/WarHero/WarHeroCasterAtlasUber` | Action-speed aura **not** in PoB (`custom_mods`) |
| Ruins Hellion | `Metadata/Monsters/Hellion/Hellion3Spectre` | HellionRallyingCry |
| Wild Bristle Matron | `Metadata/Monsters/LeagueHarvest/Red/HarvestBeastT3Spectre` or `Metadata/Monsters/LeagueHarvest/Red/HarvestBeastT3MemoryLine_` | Duplicate name; roar **not** in PoB |
| Pale Seraphim | `Metadata/Monsters/LeagueHellscape/PaleFaction/HellscapePaleElite2Spectre` | Damage only |
| Demon Harpy | `Metadata/Monsters/LeagueHellscape/DemonFaction/HellscapeDemonElite1Spectre` | Damage only |

### Verified Ritual ("Perfect") corpse spectres
| Name | Exact ID | Effect |
|---|---|---|
| Perfect Forest Tiger | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/TigerHigh` | Haste aura (modelled) |
| Perfect Spirit of Fortune | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/KudukuHigh` | Wrath aura (modelled) |
| Perfect Hulking Miscreation | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/RobotArgusHigh__` | Phys-as-extra-light/overcharge **not** in PoB |
| Perfect Warlord | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/OakHigh` | Vitality modelled; Enduring Cry not |
| Perfect Guardian Turtle | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/TurtleHigh` | Determination (modelled) |
| Perfect Judgemental Spirit | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/GoddessHigh` | Discipline (modelled) |
| Perfect Naval Officer | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/AdmiralHigh_` | Precision (modelled) |
| Perfect Dark Marionette | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/Mannequin/MannequinHigh_` | Explode |
| Perfect Blasphemer | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/GeofriHigh` | Vulnerability / Enfeeble / Temporal Chains |
| Perfect Primal Thunderbird | `Metadata/Monsters/LeagueAzmeri/SpecialCorpses/HarvestBirdHigh` | Grace + Lightning Exposure (modelled) |

### Verified damage spectres
- `Wretched Defiler`: `Metadata/Monsters/Revenant/RevenantMapBossStandalone_AtlasUber`
- `Forged Frostbearer`: `Metadata/Monsters/LeagueCrucible/Cold/Pyromaniac`
- `Syndicate Operative`: `Metadata/Monsters/LeagueBetrayal/BetrayalSecretPolice2Spectre_`
- `Frost Auto-Scout` (duplicate name — use ID):
  `Metadata/Monsters/LeagueHeist/Robot/RobotClockworkGolemColdSpectre` or
  `Metadata/Monsters/LeagueHeist/Robot/RobotClockworkGolemColdAtlasUber`

## Animate Guardian in PoB 2.69
- In PoB 2.69, `Animate Guardian` applies its item mods, `ExtraAura` (to you and minions), enemy debuffs and
  Scorch even when it is **not** the main skill.
- PoB reads the guardian's gear from its assigned item set, which defaults to item set 1 (usually your own gear).
  Character imports build an `"Animate Guardian"` item set automatically. Otherwise give the guardian its own set
  with `minion_item_set(action="create", name="Guardian", unique="Kaom's Heart", group=N)`, add gear with
  `minion_item_set(action="equip", ...)`, and point a group at a set with `set_main_skill(minion_item_set=...)`;
  `build_audit` flags a guardian still wearing your own set and `price_build(item_set="Guardian")` adds its gear to
  the build's cost.

| Item | PoB effect | Verdict |
|---|---|---|
| `Leer Cast` | +50% inc damage to you and allies (`ExtraAura`) | Budget and endgame staple |
| `Dying Breath` | Allies +18% inc damage; enemies +18% curse effect | Strong budget option |
| `Kingmaker` | Allies +50% crit multi, Culling Strike, +10 Fortification | Endgame staple |
| `Crown of the Tyrant` | Enemies −10% ele and chaos res; flat damage per socket colour | Good (verify socket count via `what_if`) |
| `Garb of the Ephemeral` | Enemies cannot crit (modelled); action-speed floor unsupported | Partly modelled defensive pick |
| `Legacy of Fury` | Enemies Scorched (base 10) | Strong offence |
| `Gravebind` | Kills count as yours: unsupported | Not modelled |
| `Windscream` | Additional curse applies to the guardian, not you | Does not help your curses |
| `Southbound`, `Asenath's Gentle Touch`, `Gruthkul's Pelt`, `Doppelgänger Guise`, `Mask of the Stitched Demon` | Self-only mods, no ally/enemy aura | Survival only or not an AG pick |

## Minion essentials and MCP gotchas
- **Accuracy:** `Command of the Pit` is **outdated** as a minion accuracy source (3.27+ grants 25% Unholy Might on
  spell hit). Get minion accuracy from Ghastly Eye suffixes (+95 to +250), minion accuracy passives, and
  `Precision`. Verify `HitChance` with `get_stats(actor="minion")`.
- **Gear bases:** `Bone Ring` implicit gives minions +10–15% all elemental resistances; `Convoking Wand` implicit
  gives minions +26–30% increased damage (ilvl 72).
- **Survivability & utility gems:** `Meat Shield`, `Elemental Army`, `Minion Life`, `Convocation`,
  `Bone Offering`, and `Carrion` / `Chaos` / `Stone` Golems.
- **Key minion configs:** `feedingFrenzyFeedingFrenzyActive` (10% more minion damage, 10% attack/cast/move speed);
  `minionbuffUnholyMight` (3.30: 100% phys converted to chaos + 25% chance to Wither on hit).
- **Full DPS counting:** pass gem `count` in `add_skill_group` (e.g. `count=3` for 3 spectres) so `full_dps`
  multiplies that skill's contribution — PoB does not infer active minion count automatically.
