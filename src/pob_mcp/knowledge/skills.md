# Skills, supports, reservation and Full DPS

## Socket groups
A socket group is a set of linked gems: usually one active skill plus supports. `add_skill_group` creates one;
`slot` ties it to an item so "+1 to level of socketed gems" or "socketed gems are supported by" mods apply.
Supports only affect active skills in the same group whose skill types match (PoB reports mismatches in
`list_skills` → `errors`, and each active skill lists `supportedBy`).

- `rank_supports(group, stat="CombinedDPS")` adds each support that can apply to the group and ranks them by PoB's
  calculated stat change, as PoB's gem list sorts by DPS; `needsWeapon` marks supports the weapon disables,
  `replace=<gem>` ranks swaps for a full group, `include_legacy=true` adds legacy gems. `trigger=true` marks
  trigger supports (Cast when Stunned, ...), rated as if their condition came as often as the cooldown allows.
- Gem level defaults to the gem's natural max (20 for most, 5 for awakened), quality to 20.
  Level 21 / quality 23 (corrupted) are allowed. Transfigured gems: use the full name ("Arc of Surging").
- Vaal gems grant both the base and the Vaal skill.
- `set_main_skill` chooses the group/skill/part shown in the sidebar. Many skills have parts
  (e.g. "Single Projectile" vs "All Projectiles"), stages (Blade Flurry, Scourge Arrow), or minion choices.
- `include_in_full_dps=true` adds the group to `FullDPS` (`full_dps` tool), PoB's sum across skills —
  use it for builds with multiple damage sources (e.g. main skill + Herald + totem + minions).

## Gem data
`gem_info` renders PoB's gem tooltip: tags, mana/life cost, reservation, cast/attack time or attack speed
multiplier, crit, Effectiveness of Added Damage, level-scaled stats and quality bonus. `search_gems` filters by
tag (`spell`, `attack`, `aura`, `curse`, `minion`, `totem`, `trap`, `mine`, `brand`, `channelling`, `projectile`,
`area`, `duration`, `fire`, `cold`, `lightning`, `chaos`, `physical`, `movement`, `guard`, `warcry`, `herald`).

## Reservation
Auras/heralds/banners/blessings reserve mana or life. PoB (`CalcPerform.lua`) truncates each step:
`base = floor(baseReservation × supportMult)`, apply `ΣINC` and `MORE` with `floor`, then
`reserved = round(mod / (1 + Σefficiency/100) / efficiencyMore)`. Top sources include Mana Mastery (12% MRE,
not Reservation Mastery), `Charisma` (16%), `Sovereignty` (12%) and Eater helm/amulet implicits. For skill
costs, 3.29+ uses Cost Efficiency (`round(chainedMult / (1 + costEfficiency)) + totalCost`) alongside flat
reductions. Flat cost sources: the Elreon bench craft (non-channelling skills −(7–6) total mana cost, ilvl 81;
channelling −3), the unveiled Elreon veiled prefix (non-channelling −(10–9), channelling −4) and Praxis
(−(8–4)). Cost Efficiency sources: the corrupted ring implicit (20–25)% Mana Cost Efficiency and the veiled
"Chosen" ring/amulet mod (13–15%). Paste corrupted implicits as `equip_item` text, since `search_mods` sources
are natural, crafted, essence and veiled only (`guide('crafting')`). Over-reservation appears in
`build_info.warnings`.
`explain_stat("ManaUnreserved")` and the reservations table in `explain_stat("Mana")` show each skill. See
`guide('layering')` for aura stacks and cost-sustain patterns.

## Delivery mechanics
- Totems, traps, mines and brands are separate KeywordFlags: "totem damage" etc. only apply to them, and
  you do not get "damage with hits from you" style conditions. Config: active totem/trap/mine counts.
- Base limits in PoB's character constants: 1 totem, 15 traps, 15 mines, 3 active brands, 1 curse, 30 maximum
  Rage, and 3 maximum Frenzy, Endurance and Power Charges each. Every "+1 to maximum" line adds to these;
  `guide('damage')` lists what each charge grants.
- Triggered skills (`Cast On Critical Strike`, `Cast when Damage Taken` L20 threshold 3,272, `Arcanist Brand`,
  `Mjölner`, `Cospri's Malice`...) use PoB's trigger-rate calculation (`get_stats(query="Trigger")`); speed is
  the trigger rate, not cast speed. `Automation` is an **active** gem (0.6 s CD, 150% mult) for instant
  non-reservation spells such as guard skills. Read `guide('triggers')` for exact CDR breakpoints.
- Minions are a separate actor: use `actor="minion"` in `get_stats`/`explain_stat`, minion supports
  in the group, `set_main_skill(minion=..., minion_skill=...)`. Spectres need `add_spectre` first (pass exact
  IDs for duplicate names) and pass gem `count` in `add_skill_group` for `full_dps`. Read `guide('minions')`
  for verified Spectre IDs and Animate Guardian rules.
- Channelling skills have stages/ramp configured in the skill options section of the config.

## Common support choices (check numbers with what_if)
- Spells: Spell Echo / Unleash (repeat), Controlled Destruction, Elemental Focus, Penetration supports,
  Inspiration, Increased Critical Strikes/Damage, Arcane Surge.
- Attacks: Elemental Damage with Attacks, Multistrike / Fortify, Melee Physical Damage, Brutality,
  Impale, Ruthless, Close Combat, Greater Multiple Projectiles / Barrage / Volley for projectile attacks.
- DoT: Burning Damage, Swift Affliction, Efficacy, Deadly Ailments, Unbound Ailments, Void Manipulation.
- Minions: Minion Damage, Predator / Feeding Frenzy, Elemental Army, Melee Splash, Brutality.
Use `rank`-style comparison: `what_if([{tool:'update_skill_group', args:{index:1, gems:[...]}}])` per support.
