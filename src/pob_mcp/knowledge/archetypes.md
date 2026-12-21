# Archetypes and ascendancies: choosing a skill, scaling plan and defences for "ascendancy X with damage type Y"

PoB gives exact numbers once a build exists; this guide is the design knowledge for choosing what to build.
Ascendancy node names are from PoB's 3.30 tree; ratings and meta notes are judgement (check poe.ninja/builds for
current popularity). Read node text with `search_passives(ascendancy="<name>")` before relying on a summary.

## From request to build
1. Parse the request: ascendancy (or class), damage archetype, budget (guide `economy`), content target (guide
   `endgame`), constraints (SSF, Hardcore, playstyle such as "ranged", "no minions", "one button").
2. Check fit with the tables below. If the pair is weak (e.g. minions on Slayer), say so, offer the nearest strong
   alternative, and still build what was asked if the user insists.
3. Shortlist 2-4 skills: `search_gems(tag=...)` for the archetype, filtered by the ascendancy's strengths.
4. Shoot-out: same class, level 90 and generic gear for each candidate; `add_skill_group` + `rank_supports` to
   fill 5 supports; take the main ascendancy nodes; compare `CombinedDPS` / `TotalDot` / `FullDPS`. Weigh in feel
   (table below), league-start viability and cost. Pick one and say why.
5. Build the endgame version, then the stages as loadouts (`manage_loadouts`, guide `progression`) and the budget
   with live prices (`price_check`, `trade_search`, `price_build`; guide `economy`).

## Damage archetypes
| Archetype | Budget scaling | Expensive scaling | Natural defences | League start |
|---|---|---|---|---|
| Hit spells | +gem levels (weapon, amulet, helmet), spell/elemental damage, cast speed, penetration, exposure, shock | crit (weapon base crit, power charges, multiplier), mana stacking, corrupted gems | ES or MoM + Eldritch Battery; life + armour/block for Templar | good |
| Melee attacks | weapon physical DPS, attack speed, flat added damage (heralds, Wrath/Anger/Hatred), warcries/exerts | crit (Slayer Overwhelm), impale, perfect weapons | armour + life, block, Fortification, leech | slams excellent; strikes need a weapon |
| Bow / projectile attacks | bow damage, extra projectiles, Mirage Archer, conversion | top bow and quiver, +bow gem levels | evasion + spell suppression | gear-gated (DoT bows are not) |
| Ignite | fire hit damage, burn and DoT multiplier, ignite duration | Voracious Flame second ignite, Perfect Agony crit ignite | life + armour or ES | excellent |
| Poison | hit rate x poison chance x duration, chaos/poison DoT multiplier | crit poison (Assassin), high-hit-rate weapons | evasion/suppression or ES | excellent (Toxic Rain, Caustic Arrow) |
| Bleed | physical hit damage, bleed DoT multiplier | Crimson Dance (up to 8 bleeds), aggravated bleed (Gladiator) | armour + block | good |
| Pure DoT spells (Righteous Fire, Essence Drain/Contagion, Vortex) | DoT multiplier, gem level, resistance reduction (curses, exposure, Withered) | max-life stacking (RF), +max resistances | RF: life, regen, max resistances; chaos DoT: ES or CI | excellent |
| Minions | minion gem levels (+1/+2 helmets, amulets), minion damage supports, your auras | Spectres of strong monsters, Animate Guardian gear | player stays away; Necromancer recoup and Bone Barrier | good and safe |
| Totems, traps, mines, brands | supports, totem/trap/mine/brand damage, placement speed | more totems or throw speed | stationary safety, range | good |
| Triggers (Cast on Crit, Cast while Channelling) | — | high crit and attack rate, cooldown breakpoints | varies | poor |
| Aura stacking | aura effect, reservation efficiency, Generosity | many aura gems and effect jewels | Guardian armour/block | gear and group dependent |
| Special: CI/ES, Low Life, mana stacking, Strength stacking, Life stacking | — | most are gear-dependent (unique tables: `guide('stacking')`) | CI: immune to chaos, 1 life | avoid CI and Low Life at league start |

Rules that apply to all: player damage nodes do not scale minions; penetration does nothing for DoT; crit
multiplier does not scale ailments (ailments from crits get a flat +50% DoT multiplier, and only Perfect Agony
replaces that with your crit multiplier, at the cost of non-crits inflicting no ailments); only the strongest
ignite and the strongest bleed deal damage unless a keystone says otherwise; poison stacks without limit. Exact
ailment numbers: `guide('ailments')`.

## Skill feel
| Archetype | Clear | Single target | Range | Ramp / setup | Buttons |
|---|---|---|---|---|---|
| Slams (Earthshatter, Boneshatter) | high | high (warcry burst) | melee | low | 3-4 |
| Strikes / channelled melee (Cyclone) | medium-high | high | melee | none | 2-3 |
| Bow hits (Lightning Arrow, Tornado Shot) | very high | medium-high | ranged | none | 2-3 |
| Toxic Rain / poison | high | ramps | ranged | medium | 2-3 |
| Hit spells | high | medium-high | ranged | none | 2-4 |
| Ignite / RF / Essence Drain-Contagion | high | ramps | short to ranged | medium-high | 1-3 |
| Minions | medium | medium | ranged | summon upkeep | 2-5 |
| Totems / mines / brands | medium | high (stationary) | ranged | placement | 2-4 |
| Triggers | high | high | varies | low | 1-2 |

Map clear, movement and button count are not in PoB's numbers; state them in the answer.

## Ascendancies (3.30)
| Class / Ascendancy | Strong with | Weak with | Key nodes | League start |
|---|---|---|---|---|
| Marauder / Juggernaut | armour melee, slams, RF, Strength stacking | crit, evasion | Unbreakable, Unrelenting, Unflinching, Undeniable, Unstoppable | strong |
| Marauder / Berserker | melee attacks, warcries, leech | minions, DoT spells | Aspect of Carnage, Crave the Slaughter, War Bringer, Ancestral Fury, Rite of Ruin | strong |
| Marauder / Chieftain | RF, fire slams, fire totems/traps | non-fire, crit | Valako, Tasalio, Ngamahu, Hinekora, Tukohama | strong (RF) |
| Duelist / Slayer | crit melee, leech, culling | spells, minions | Overwhelm, Impact, Bane of Legends, Headsman, Endless Hunger | strong |
| Duelist / Gladiator | bleed, block, retaliation | spells, minions | Jagged Technique, War of Attrition, Weapon Master, Determined Survivor | strong |
| Duelist / Champion | impale, Fortification, banners, tanky starters | spells, DoT | Fatal Flourish, Master of Metal, Unstoppable Hero, Inspirational, Worthy Foe | good |
| Shadow / Assassin | crit spells and attacks, crit poison | armour tanks, minions | Mystical Infusion (Bifurcates spell crit since 3.29), Infused Toxins, Shadowed Blood, Mistwalker, Knife in the Back / For the Jugular, Toxic Delivery, Opportunistic, Deathmarked | medium |
| Shadow / Saboteur | traps, mines, extra chaos | self-hit melee, minions | Chain Reaction, Demolitions Specialist, Bomb Specialist, Pyromaniac, Perfect Crime (several unparsed by PoB) | medium |
| Shadow / Trickster | evasion/ES hybrids, DoT | armour, block | Escape Artist, Spellbreaker, Soul Drinker, Polymath, Heartstopper | medium |
| Witch / Necromancer | all minions, offerings | self-damage builds | Mindless Aggression, Unnatural Strength, Bone Barrier, Commander of Darkness | strong |
| Witch / Elementalist | elemental hit spells, ignite, heralds, golems | physical, chaos | Shaper of Flames/Storms/Winter, Mastermind of Discord, Heart of Destruction, Bringer of Ruin | strong |
| Witch / Occultist | chaos and cold DoT, curses, CI/ES, channelling | armour melee | Withering Presence, Void Beacon, Frigid Wake, Vile Bastion, Unhallowed Rite | strong |
| Templar / Inquisitor | elemental hits (crit or not), battlemage, Str/Int stacking | DoT, minions | Inevitable Judgement, Augury of Penitence, Righteous Providence, Instruments of Zeal/Virtue/Justice | strong |
| Templar / Hierophant | totems, ballistas, brands, mana stacking | melee | Pursuit of Faith, Ritual of Awakening, Arcane Blessing, Divine Guidance, Sign of Purpose | strong |
| Templar / Guardian | auras, block/armour melee, minion hybrids | glass cannon | Unwavering Faith, Radiant Faith, Bastion of Hope, Time of Need, Marshal of Divinity | medium |
| Ranger / Deadeye | bows, projectile spells, wands | melee, minions | Endless Munitions, Ricochet, Focal Point, Avidity, Far Shot (Far Shot, Ricochet, Focal Point unparsed by PoB) | good (gear scaling) |
| Ranger / Warden (replaced Raider in 3.25) | elemental attacks, shock/freeze, tinctures | minions, DoT | Oath of Spring/Winter/Summer, Avatar of the Wilds, Mother's Teachings | medium-good |
| Ranger / Pathfinder | poison bows (Toxic Rain, Caustic Arrow), flasks | minions, block | Master Toxicist, Nature's Reprisal, Master Alchemist, Master Distiller (Master Toxicist's poison spread on kill unparsed by PoB) | strong |
| Scion / Ascendant | hybrids, two half ascendancies | specialised builds | Path of the <Class>, <Class> nodes | low-medium |
| Scion / Luminary | permanent Mercenary carrying auras or damage, Link skills | solo self-scaling | Noble Blood, Bestowed Knighthood, Oath of Fealty, Loyal Bodyguard (all Mercenary lines unparsed by PoB; use `custom_mods`) | good |
| Scion / Reliquarian | unique-item effects from 4 Displays: Armour, Jewellery, Martial Weapon, Caster Weapon (23 options) | — | Death's Door, The Brass Dome, Praxis, Natural Hierarchy, Starcaller, Shade of Solaris (many options unparsed by PoB) | niche |

PoB leaves several ascendancy notables unparsed (Luminary, Reliquarian, Deadeye, Saboteur, Pathfinder and others):
run `unsupported_mechanics(scope="build")` and model what matters with `custom_mods`. Full lists: `guide('covens')`.

Bloodlines (endgame bosses, shared 8 ascendancy points) are an endgame add-on; `guide('covens')` has the table.
Common pairings: Velka with cold and elemental spells, Breachlord with elemental hits and Foulborn gear, Nameless
with life-cost skills, Catarina, Farrul or Saresh with minions, Abyssal with single-totem builds, Oshabi with Unleash
spells. See also `guide('layering')` for defences, `guide('gear')` for flasks, clusters, jewels and anoints,
`guide('triggers')`, `guide('minions')` and `guide('scaling')`.

## Best ascendancy for each archetype
Elemental hit spells: Elementalist, Inquisitor, Hierophant (Deadeye for projectile spells). Ignite: Elementalist,
Chieftain. Chaos or cold DoT: Occultist. Poison: Pathfinder (bows, flasks), Assassin (crit). Bleed: Gladiator.
Impale: Champion. RF: Chieftain, Juggernaut. Crit melee: Slayer; non-crit or slam melee: Berserker, Juggernaut.
Minions: Necromancer (Guardian, Luminary as hybrids). Totems: Hierophant, Chieftain. Traps and mines: Saboteur.
Bow hits: Deadeye; elemental attacks with ailments: Warden.

## Anti-synergies to avoid
- Elemental Overload wastes crit multiplier; Resolute Technique wastes every crit stat (including Overwhelm).
- Elemental Equilibrium punishes single-element builds; Avatar of Fire loses all non-fire damage.
- Inevitable Judgement, penetration and crit multiplier do nothing for DoT; crit chance only matters for ailments
  through the flat crit-ailment DoT multiplier or Perfect Agony.
- CI and Low Life clash with RF, life-cost scaling and life-based skills; Ancestral Bond means you deal no damage.
- Triggered spells ignore cast speed; Perfect Crime has 30% less damage with triggered spells.
- Attack-only nodes (Undeniable, Fatal Flourish) and spell-only nodes (Arcane Blessing, Mystical Infusion) only help
  the matching skill type. Valako pays off with maximum fire resistance and Tasalio with fire resistance stacking.
- Defence fits attributes: Strength gets armour, block, Fortification; Dexterity gets evasion and suppression;
  Intelligence gets ES and MoM. League starters: life plus one strong layer.
