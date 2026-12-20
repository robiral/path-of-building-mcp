# Defence layering, ailments, reservation and utility packages

Verified against Path of Building Community v2.69.1 (patch 3.30). Use this guide when building defensive layers,
checking ailment/stun/curse immunity, fitting auras, solving skill costs or filling utility sockets. Cross-check
formulas with `guide('defences')`, `guide('buffs')` and `guide('skills')`.

## Armour and physical-hit mitigation
- Formula (`CalcDefence.lua`): `DR% = A / (A + 5 × Hit)`, summed with flat physical reduction (such as Endurance
  charges) and capped at 90% (50% with `Imbalanced Guard`). Enemy overwhelm subtracts after the cap.
- Step order: "taken as" conversion splits the hit first, resistance multiplies each converted share, and armour
  applies only to the remaining physical damage. Conversion helps twice: it shrinks the physical hit and makes
  armour much stronger against what remains.
- Armour needed: `A = 5 × Hit × d / (1 − d)`. Against Pinnacle Shaper Slam (13,710 phys), 50% DR needs ~68,550
  armour; against Uber Shaper Slam (23,980 phys), 50% DR needs ~119,900 armour (75% needs ~359,700). Converting
  50–60% of physical damage taken into an element is the standard solution.

### Verified physical-taken-as sources (3.30)
| Source | Conversion and notes |
|---|---|
| Eater helmet implicit (ilvl 75) | 6–8% phys as fire/cold/light/chaos (10% unique presence, 12% pinnacle presence) |
| Eater body implicit (ilvl 75) | 10–12% phys as fire/cold/light/chaos (16% unique presence, 20% pinnacle presence) |
| Lightning Coil | 50% phys from hits as lightning; −60% lightning res |
| Cloak of Flame | 40% phys as fire (not "from hits", so it mitigates phys DoT too) |
| Dawnbreaker | 10–20% phys, cold and lightning as fire; +20–25% block |
| Influenced body prefix (Warlord, Crusader, Redeemer, Hunter) | 8–12% / 13–15% phys as fire, lightning, cold or chaos; Elevated 16–18% (with 7–10% recoup of that element, or +1% maximum chaos resistance for Hunter) |
| Influenced helmet prefix (Warlord, Crusader, Redeemer) | 4–6% / 7–10% phys as fire, lightning or cold; Elevated 11–13% |
| Shaper/Elder body prefix | 8–12% / 13–15% (Elder fire; Shaper cold or lightning) |
| Synthesis implicit | 7–10% phys as fire, cold or lightning; 5–8% as chaos |
| Delve `of the Underground` suffix | 10% phys as fire, cold, lightning or chaos (`ModDelve.lua`; weight 0 in normal rolls and absent from PoB's Delve drop list, so treat as rare/legacy) |
| Incursion helmet suffix | 3–5% phys as fire, cold or lightning with +(46–48)% matching resistance |
| Doppelgänger Guise | Not conversion: 30–40% less phys and chaos taken while Sane (`conditionInsane` off) |

Outdated physical-taken-as sources (do not use for phys mitigation): `Taste of Hate` v5 (gives fire/lightning
taken as cold, no phys-taken-as), `The Formless Inferno` (lost phys-as-fire), and `Crystal Vault` (unobtainable).
The veiled Gravicius' (8–9% as fire and lightning) and Korell's (9–10% as fire) prefixes and the corrupted
6–8% implicits have weight 0 in PoB 3.30 data: they exist only on legacy items. Rolling sources: `guide('crafting')`.

## 100% spell suppression checklist
Base prevention is 40%, chance cap is 100%. Avoid `Acrobatics` on suppression builds (it converts suppression
into spell dodge at 50% value, capped at 75%).
- Tree notables: `Inveterate` (+15%, +3% prevented), `Entrench` (+12%), `Instinct` (+12%), `Quickstep` /
  `Reflexes` / `Aerialist` / `Elegant Form` / `Untouchable` (+10% each), `Intuition` / `Resourcefulness` (+8%),
  `Courage` / `Hit and Run` (conditional). `Magebane` grants +1% per 15 Dex (Dex gives no evasion).
- Masteries: Evasion Mastery (+15% if helm, body, gloves and boots all have evasion); Suppression Mastery (Lucky
  suppression, +3% prevented, phasing on suppress, or suppressed spells cannot inflict elemental ailments).
- Gear: Dex helm/gloves/boots up to +13–14% (ilvl 85); Dex body/shield up to +20–22% (ilvl 86); Eldritch gloves
  or amulet +5–10% (8–12% unique, 12–15% pinnacle presence); Shaper boots up to +16–18% elevated.
- Other: `Quartz Flask` (+10% and phasing), `Defiance Banner` (+8%), Trickster `Spellbreaker` (+20% prevented at
  full ES).

## Block and recovery on block
- Base cap 75%, absolute cap 90%. `Glancing Blows` doubles attack and spell block, but blocked hits deal 65%
  damage. `Versatile Combatant` gives −10% to both maximums and +2% spell block per 1% overcapped attack block.
- Key items/skills: `Svalinn` (3.30: −10% max blocks, Lucky block, 0.25 s elemental spell trigger on block),
  `Aegis Aurora` (recover ES equal to 2% of armour on block, +5% max cold res), `The Surrender` (250–500 life on
  block), Shaper/Crusader shields (3–5% life/ES/mana on block), `Tempest Shield` (25% reserve, +25% spell block
  with shield, shock immunity), `Bone Offering` (+35% attack / +34% spell block to minions), Guardian
  `Bastion of Hope` (+25% attack and spell block).

## Pools, recovery and mitigation architectures
- **Leech:** 2%/s per instance, 10%-of-pool per-instance cap; max total 20%/s life/mana and 10%/s ES. Leech Mastery
  makes 5% of leech instant. `Vaal Pact` (3.30) makes *melee* life leech instant and disables all other life
  recovery.
- **Recoup & Regen:** Exarch helm (7–18% per type, 30% pinnacle presence) and Exarch body (8–19% all, 31%
  pinnacle presence); Recovery Mastery moves life recoup to 3 s or adds +50 life/s.
- **ES keystones:** `Chaos Inoculation`, `Divine Shield` (cap recovery at armour, 3% phys prevented as ES/s),
  `Ghost Dance` (cap recovery at evasion, 3% evasion per shroud), `Wicked Ward`, `Eternal Youth`, `Zealot's Oath`,
  `Ghost Reaver`. `Corrupted Soul`, `Divine Flesh` and `Transcendence` are **not** tree keystones.
- **Staggered loss:** `Petrified Blood` (35% reserve; prevents 40% of life loss below half life, losing 76% of
  that over 4 s) pairs well with `Progenesis` (25% of hit life loss over 4 s) and life flasks/recoup.
- **Mana defence:** `Mind Over Matter` (40% from mana) with `Eldritch Battery`, `The Agnostic` or Hierophant
  `Divine Guidance` (10% from mana, 30% inc mana). The Eldritch mana-before-life helm implicit is legacy only.
- **Charges, Fortify & Guard:** Endurance charges grant 4% phys DR and 4% *elemental damage reduction* each (base
  max 3; Juggernaut `Unrelenting` adds +1%/+1%). Fortification is 1% less hit damage per stack (max 20, 6 s;
  Champion `Fortitude` locks max). `Veteran's Awareness` (cluster-jewel keystone) adds +10% elemental res/max res
  and 20% phys DR while a non-Vaal guard is active, but 20% more damage taken if `LostNonVaalBuffRecently`.
  Avoid-damage chance caps at 75%.

## Ailment, bleed, crit, stun and curse mitigation
- **Full elemental ailment immunity:**
  1. `Purity of Elements` (50% reserve, +39% all ele res, full immunity). Note: `Purity of Ice` and
     `Purity of Lightning` **no longer grant immunity**.
  2. `Stormshroud` + 100% chance to avoid shock (Exarch boots 33–50%, 70% pinnacle presence; Crusader boots
     51–60%; Deafening Essence of Torment 56–60% on boots or belt; Abyss jewel suffixes 31–40% / 41–50%;
     corrupted Abyss jewel implicit 20–25%; flask suffix; `Insulated` (cluster notable) 30%). Regular jewels
     cannot roll shock avoidance (their 20–25% corrupted implicit has weight 0). The same essence tier gives
     56–60% freeze avoidance (Suffering) or ignite avoidance (Anguish) on boots or belt; Deafening Essence of
     Loathing boots give 31–35% to avoid all elemental ailments.
  3. `Ancestral Vision` (50% of suppression applies as elemental ailment avoidance — 50% at cap, add 50% from
     boots/shield/tree).
  4. `Firesong` (ignite duration on you applies to all elemental ailments).
  5. Piecemeal: `Brine King` (upgraded Belcer: 100% avoid freeze) or `Arctic Armour` for freeze, `Tempest Shield`
     for shock, Charge Mastery immunities at maximum charges, and flask suffixes.
- **Bleed & Corrupted Blood:** `Ralakesh's Impatience` (3.30 v4: choose one charge variant with −1 max and count
  as max, plus CB immunity), Protection Mastery (CB immune), corrupted jewel CB implicit, Armour and Evasion
  Mastery (helm armour > evasion = bleed immune; evasion > armour = poison immune), `Adamant` (guard removes bleed
  and CB), flask suffix. The `Ralakesh` pantheon is **not** bleed immunity (CB immunity only at 5+ stacks).
- **Crit DR:** Armour Mastery 30%, Critical Mastery 30%, `Sanctum of Thought` 30%, Determination Watcher's Eye
  40–60%, `The Brass Dome` (no extra crit damage), `Garb of the Ephemeral` (enemies cannot crit), Mark/Poison
  Mastery.
- **Stun:** `Unwavering Stance` (cannot evade), Juggernaut `Unstoppable`, Physical Mastery (phys-only hits), ES
  Mastery (50% ES added to stun threshold), `Brine King` (only if stunned in the past 2 s), Exarch boots.
  `Immutable Force` ((500–1000)% increased Stun and Block Recovery) pairs with `Bloodnotch` (current: 20–30% of
  damage taken from stunning hits recovered as life; nerfed from 40–60% in 3.28).
- **Curses:** `Yugul` minor upgraded with Varhesh's soul (30% reduced effect; the base soul only prevents +50% of
  reflected damage and reflects hexes), Armour and ES Mastery (20%), `Asylum` (18%), jewel mod (20–25%),
  flask suffix, and Protection Mastery (elemental resistances cannot be lowered by curses).

## Reservation, aura stacks and skill cost sustain
PoB (`CalcPerform.lua`) truncates each step:
`base = floor(baseRes × supportMult)`, apply `ΣINC` and `MORE` with `floor`, then
`reserved = round(mod / (1 + Σefficiency/100) / efficiencyMore)`. Check `explain_stat("ManaUnreserved")`.
- Top 3.30 RME sources: Guardian `Unwavering Faith` (50%), `Charisma` (16% MRE), `Sovereignty` (12% MRE),
  `Leader of the Pack` (12%), **Mana Mastery** (12% MRE — not Reservation Mastery), `Champion of the Cause`
  (8%), `Contemplative Meditation` (8% + 20% cost efficiency), Eater helm/amulet (7–18% MRE), `Enlighten` L3
  (92% mult), per-aura notables (50–80%). `Influence` has **no** reservation efficiency (only 14% aura effect).
- Standard cores: Determination (50%), Grace (50%), Purity of Elements (50%), Purity of Ice/Lightning (35%),
  Petrified Blood (35%), Tempest Shield / Arctic Armour (25%), flat Vitality (233) / Clarity (279) / Precision
  (186).
- Cost sustain (3.29+): `cost = round(chainedMult / (1 + costEfficiency)) + totalCost`. Stack Cost Efficiency
  (Mana Mastery 15%, `Contemplative Meditation` 20%, Exarch helm 25–36% / 55% pinnacle presence, corrupted ring
  implicit 20–25%, veiled "Chosen" ring/amulet prefix 13–15% with +51–55 mana), flat cost on rings/amulets (bench
  craft non-channelling −(7–6) or channelling −3 at ilvl 81; unveiled Elreon's prefix non-channelling −(10–9) or
  channelling −4; `Praxis` −(8–4)), `Inspiration` (39% less cost), `Lifetap`, `Eldritch Battery`, or
  Life/Attack Mastery (15%/20% of mana cost paid as life).

## Standard utility socket packages
- **Movement:** `Frostblink` (2.6 s CD, 99% CDR per rare/unique nearby), `Flame Dash` (3.5 s, 3 uses),
  `Shield Charge`, `Whirling Blades`, `Withering Step` (3 s, Elusive + Phasing + 8 Withered).
- **Guard + trigger:** `Automation` is an **active** gem (0.6 s CD, 150% mult, instant non-reservation spells;
  no Vaal/totem/trap/mine). `Cast when Damage Taken` L20 triggers after 3,272 hit damage (250% mult, level ≤70
  gem cap not enforced by PoB). Guards at L20: `Molten Shell` (10% armour up to 5,000, 4 s CD), `Steelskin`
  (2,209 absorb, 3 s CD, bleed immune unmodelled), `Immortal Call` (35% phys / 34% ele less, 3 s CD),
  `Arcane Cloak` (spends 64% current mana, 4 s CD).
- **Offensive utility:** `Mark On Hit` (4 s CD, −16% mark effect), `Hextouch` (35% less curse effect),
  `Arcanist Brand` (1 s base repeat); Exposure via `Wave of Conviction` (−15%), `Frost Bomb` (cold −15% + 75%
  reduced enemy regen), `Hydrosphere` (cold/light −10%), Eater gloves (−11% to −22%), Elemental Mastery (at least
  −18%); Wither (6% chaos taken × 15 max) via `Withering Step`, `Unholy Might`, or Chaos Mastery (5% chance for
  15 stacks); `Intimidate`/`Unnerve` (+10% attack/spell taken) on Exarch gloves.
- **Charge generation:** `Enduring Cry` (endurance), `Blood Rage` (frenzy on kill, unmodelled), `Assassin's Mark`
  (power on kill, unmodelled), `Power Charge on Critical` (64%), Exarch body (endurance every 15–10 s, 2 s
  pinnacle presence), or `Ralakesh's Impatience`.
