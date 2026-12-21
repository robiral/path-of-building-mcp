# Triggers and cooldown breakpoints (server tick rate)

Verified against Path of Building Community v2.69.1 (`CalcTriggers.lua`, `CalcOffence.lua`, `Modules/Data.lua`).
Read this before designing or reviewing any triggered build (CoC, CwC, CWDT, Cospri's, Mjölner, Poet's Pen,
Manaforged Arrows, Arcanist Brand, or General's Cry).

## Server tick rate
- PoB uses `ServerTickTime = 0.033` s (`ServerTickRate ≈ 30.30/s`).
- Trigger cooldowns round up to whole server ticks: `ceil(cd × 30.303) / 30.303`.
- Rounding is skipped when a skill stores more than one cooldown use (`ignoresTickRate`).
- Non-channelling attack/cast speed is capped at `30.3 × Repeats` per second; channelling skills are exempt.
  Trap throwing and mine laying speeds are capped at `30.3/s`.

## Cooldown formula
For generic triggers (`CalcTriggers.lua`), the effective cooldown is:
`max(trigger CD + added cast time, triggered spell CD + added CD) / CDR`, each side rounded to ticks.
CDR here is the **triggered spell's** cooldown recovery, so a spell with a long innate cooldown overrides a
trigger's shorter cooldown (such as CoC's 0.15 s).

## Verified CDR breakpoints
Use the next whole percent **above** each boundary so floating-point rounding cannot leave you one tick short.

| Trigger | Base CD | 0% CDR (ticks) | Next breakpoints → triggers/s |
|---|---|---|---|
| `Cast On Critical Strike` | 0.15 s | 5 ticks, 0.165 s → **6.06/s** | ≥14% (13.64%) → 7.58/s · ≥52% (51.52%) → 10.10/s · ≥128% (127.27%) → 15.15/s · ≥355% (354.55%) → 30.3/s |
| `Cospri's Malice`, `Mjölner`, `Poet's Pen` | 0.25 s | 8 ticks, 0.264 s → **3.79/s** | ≥9% (8.23%) → 4.33/s · ≥27% (26.26%) → 5.05/s · ≥52% (51.52%) → 6.06/s · ≥90% (89.39%) → 7.58/s |
| `Cast when Damage Taken` | 0.25 s | 8 ticks, 0.264 s → **3.79/s** | Same as row above |
| `Manaforged Arrows` | 0.50 s | 16 ticks, 0.528 s → **1.89/s** | ≥2% (1.01%) → 2.02/s · ≥9% (8.23%, 20% quality alone reaches it) → 2.16/s · ≥17% (16.55%) → 2.33/s · ≥27% (26.26%) → 2.53/s · ≥38% (37.74%) → 2.75/s · ≥52% (51.52%) → 3.03/s |

- `Cast On Critical Strike` (PoB spells it `"On"`): L20 inflicts 10% less damage on triggered spells (19% less at
  L1). `Awakened Cast On Critical Strike` is marked legacy and hidden in 3.30 (L5 gave 7% less damage and +22%
  spell CDR).
- `Manaforged Arrows` quality grants +0.5% CDR per 1% quality.
- `Trigger a Socketed Spell` bench craft is **8 s only in 3.30**; the old 4 s craft does not exist.
- `Cast while Channelling` uses an interval, not a tick-rounded cooldown: 400 ms at L1, **320 ms (3.125/s) at
  L20** (legacy Awakened L5: 300 ms). The triggered spell's own cooldown rounds up to whole intervals.
- `Arcanist Brand` repeats every 1,000 ms scaled by activation frequency and attached brands; it is **not**
  tick-rounded and **not** affected by CDR.
- `General's Cry` has a 3 s cooldown (91 ticks = 3.003 s) and up to 5 mirages (0.3 s + 0.2 s per extra mirage to
  appear).

## The APS overshoot trap
A cooldown starts at the floor of the current tick and ends at the next tick after expiry. When crit and hit
chance are near 100%, alignment is deterministic:
- At 0% CDR (0.165 s CoC cooldown): **5.99 APS** (0.167 s apart) triggers almost every crit (~6/s).
- At **6.10 APS** (0.164 s apart), the next crit arrives one tick before the cooldown finishes, so only every
  second crit triggers (~3.05/s) — **halving DPS**.
Lower crit or hit chance softens the cliff into an average, not a clean pass. Always stay safely below the
trigger cap for your CDR breakpoint.

## Diagnosing trigger builds in MCP
1. Run `get_stats(query="Trigger")` or `calc_sections(row="Skill Trigger Rate", breakdown=true)` on the triggered
   spell.
2. Compare three rows:
   - `TriggerRateCap`: `1 / roundedCooldown` (the hard CDR ceiling).
   - `EffectiveSourceRate`: attack/trigger rate including hit × crit chance.
   - `SkillTriggerRate`: the simulated actual rate used as the spell's `Speed`.
3. If `SkillTriggerRate` sits noticeably below `min(TriggerRateCap, EffectiveSourceRate)`, your attack speed is
   misaligned with the tick boundary. Use `what_if` to test slightly lower attack speed or reaching the next CDR
   breakpoint.
4. For crit triggers, check both `HitChance` and `CritChance` — misses and non-crits waste trigger windows.
