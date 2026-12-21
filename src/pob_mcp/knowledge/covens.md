# Covens of Umbra (3.30) and 3.27-3.29 systems: Bloodlines, Viscera, Exceptional and Imbued gems, new items

Facts below come from PoB Community 2.69.1 data (3.30 tree, `Data/Viscera.lua`, `Data/Gems.lua`, uniques and
`CalcSetup.lua`). League acquisition (which boss drops what) is not in PoB; treat it as unverified league context.
Lines PoB does not parse add nothing to DPS or EHP: confirm with `unsupported_mechanics(scope="build")` and model
them with `custom_mods` or `set_config`.

## Bloodlines (secondary ascendancies)
- Bloodline nodes **share the 8 ascendancy points**: every Bloodline point is one fewer point for the main
  Ascendancy. `build_info` shows `ascendancyPoints` and `secondaryAscendancyPoints`.
- The choice is stored per passive tree, so each loadout can carry its own Bloodline.
- PoB removes three legacy Bloodlines from the tree: Warden of the Maji, Warlock of the Mists, Wildwood Primalist.
  `list_classes` lists the 13 current ones.
- MCP order: first `set_character(secondary_ascendancy="Velka Bloodline")` (display name or internal ID such as
  `"Brinerot"`; `"none"` clears it), then `allocate_passives([...])`. Allocating Bloodline nodes before selecting
  the Bloodline fails with "cannot be connected". `search_passives(ascendancy="Brinerot")` reads node text.

| Bloodline (ID) | Key notables | Small nodes | Pairs with |
|---|---|---|---|
| Abyssal Bloodline (Abyssal) | Bone Feeders; Conjoined Spire (one totem, 15% less damage taken, more totem AoE/damage per max totem); Gaze of the Lich (Ghastly/Hypnotic/Murderous/Searching, needs 3 matching Eye Jewels) | totem damage and life, curse effect on you | single-totem builds |
| Aul Bloodline (Aul) | Precursor's Release (gem-free boots/helmet/body/gloves grant immunities); Legacy of the King: The King's Might, Heritage or Contempt (50% aura effect at min/max charges) | charge duration, defences | charge stackers, aura users |
| Breachlord Bloodline (Breachlord) | Cryogenesis (added damage becomes Cold or Lightning by highest attribute); Esh of the Storm / Tul of the Blizzard (ignore resistance with all Synaptic/Cryonic Rings; +2 gems with 4+ Foulborn uniques) | cold, lightning, life | elemental hits, Foulborn gear |
| Velka Bloodline (Brinerot) | Brine Rot (Drowning Domain); Salt and Scale (Barnacles); Tide Caller (triggered Surging Torrent, Brine Ground) | cold, cold resistance, DoT multiplier | cold and elemental spells |
| Catarina Bloodline (Catarina) | Death Offering (50% offering effect, kill on expiry); Prolonged Servitude (minions cannot be killed, die 6 s after 1 Life); Umbral Army | minion damage and life, offering duration | minions, offerings |
| Delirious Bloodline (Delirious) | It wasn't me! (Misty Reflection); That didn't happen! (40% less hit damage, 40% lost 4 s later; tree jewels other than Cluster, Passage and Mycelium do nothing); You're the crazy one! | cooldown recovery, debuff expiry, life recovery | high-recovery life builds |
| Farrul Bloodline (Farrul) | Farrul's Will (Fertile/Wild/Farric beast Spectres); Huntleader (Spectral Tiger on crit); Primal Roar | +1 Spectre, minion damage, warcry speed | beast Spectres, warcry minions |
| Nameless Bloodline (KingInTheMists) | The Unseen Hand (+1 ring slot, `Ring 3`); Unlight Silhouette (life cost, added chaos from it); Beetle's, Serpent's or Toad's Price | life | life-cost skills, ring stacking |
| Lycia Bloodline (Lycia) | Bitter Heresy (Profane Ground); Farewell to Flesh (Herald effect per reserved mana); Sinner Saint (67% elemental to chaos) | chaos, curse effect, Herald damage | Herald and chaos conversion |
| Saresh Bloodline (Necromantic) | Afarud Ritual (ramping minion damage and damage taken); Bitter Lash (level 1 Cruelty); Bound Flesh (Baryatic Tension) | DoT multiplier, life, minion damage | minions, Cruelty DoT |
| Olroth Bloodline (Olroth) | Enhanced Starlight (Ward from armour items); Runic Boon: Mountain, River or Sun; Volatile Runes (Ward Shatter) | Ward | Ward and Runegraft builds |
| Oshabi Bloodline (Oshabi) | The Primal Owl (+3 Unleash seals); The Vivid Cat (Elusive, Marks); The Wild Bear (Rage, Wild Savagery) | Elusive, Rage, seals | Unleash spells, Rage melee |
| Chaos Bloodline (Trialmaster) | Corruption's Embrace (4/6/8 corrupted items); Deceitful Servant: Priest of Kamasa, Kopec or Yaomac | Vaal souls, life | Vaal skills, corrupted gear |

Bloodline lines PoB does not parse (cached as unparsed in `ModCache.lua`):
- Abyssal: Conjoined Spire's "other totems die" and all four Gaze of the Lich effects.
- Velka: Brine Rot and Tide Caller trigger lines. Catarina: Death Offering kill, Prolonged Servitude.
- Delirious: That didn't happen! (delayed life loss and jewel rule). Farrul: all three Will options.
- Saresh: Afarud Ritual, Bound Flesh. Olroth: Boon of the River. Oshabi: The Vivid Cat, part of The Wild Bear.
- Chaos: Corruption's Embrace at 8 items, Priest of Yaomac.

## Wickerman and Viscera
- Four slots: `Head`, `Body`, `Arm`, `Leg` (shown as Head, Torso, Upper Limb, Lower Limb). They count **only on a
  3.30 tree**; on an older tree the items are silently ignored. Check `treeVersion` in `build_info` first.
- `Data/Viscera.lua` holds 441 named Viscera in Lesser, normal and Greater tiers. Greater is often a different
  modifier, not a bigger roll (Lesser Warden's Arm is flat life, Greater is "more" life).
- Glove and boot bonuses: Greater Scholar's Leg gives (20-30)% increased Gloves bonuses and (40-50)% reduced Boots
  bonuses; Greater Smouldering Leg gives (8-12)% increased Boots bonuses. Pocked Arm and Pocked Leg scale evasion
  or armour from equipped armour slots.

| Need | Viscera (tier: effect) |
|---|---|
| Life and defence | Warden's Arm (Greater: 5-7% more maximum Life); Bonestalker's Ribcage (Greater: 4-6% additional physical damage reduction); Minotaur's Head (+1% all maximum elemental resistances); General's Head (Greater: 4-6% of Life as extra ES) |
| Lightning | Totemic Visage (Greater: 10-12% more maximum Lightning damage; pairs with Roiling Tempest) |
| Physical attacks | Crustacean's Claw (Greater: 10-12% more maximum Physical attack damage); Cutthroat's Head (Greater: 30-50% chance to ignore physical damage reduction) |
| Penetration | Scout's Bow (fire), Gelid Fangs (cold), Severed Stinger (lightning): 6-8% penetration; Greater: chance to invert resistance |
| Extra elemental damage | Greater Adherent's Crown (fire), Voltaic Skull (lightning), Lunar Bow (cold): 10-15% of Physical as extra |
| DoT multiplier | Flesh-fused Lantern (fire), Heretical Tome (physical), Diseased Wing (chaos); Greater versions need you Ignited, Bleeding or Poisoned |
| Minions and totems | Sea Witch's Tentacle (Greater: minion double damage chance); Greater Carved Haunches (16-24% chance to summon two totems) |
| Strikes | Greater Ancestor's Club (non-Vaal strikes target 1 more enemy) |
| Life cost, gems, mana | Greater Corrupted Carapace (life-cost skills double damage chance); Greater Eater of Worlds' Head (+5-10% quality to all skill gems); Greater Bandit Witch's Head (15-20% recouped as Mana) |

- Find them with `search_viscera(query=..., slot=..., tier=...)` and equip one with
  `equip_viscera(name="Greater Primate Foot", roll=...)` (or `equip_item(slot="Arm", text=...)` using name, base,
  `Implicits: 1` and the modifier line); `search_uniques` does not cover them.
- Price with `price_check(items=["Greater Warden's Arm"], item_type="Viscera")`; `price_build` includes them.

## Exceptional gems, Imbued supports, Pearl of Tsoatha, socket colours
- **Exceptional** (55 gems): the Empower, Enlighten and Enhance family (Awakened Empower, Enlighten and Enhance are
  Exceptional, not legacy), Greater supports (Spell Cascade, Spell Echo, Multistrike, Unleash and others) and four
  Exceptional active spells: Pact of Beidat, Pact of Ghorr, Pact of K'Tash, Pact of Lycia. The other 36 Awakened
  supports are legacy and hidden (`rank_supports` skips them unless `include_legacy=true`).
- **Imbued support**: one per item, added as a level 1 extra support to the group socketed in that item. The
  group needs a "Socketed in" slot. Exceptional, legacy Awakened and supports with a secondary active effect
  cannot be imbued. 12 imbued-only outcomes are bricks (Constriction, Destitution, Diminishment, Disempower,
  Encumbrance, Impotence, Lethargy, Mediocrity, Nullification, Penance, Poverty, Taxation).
  Set one with `add_skill_group(gems=[...], slot="Body Armour", imbued_support="Constriction")` (or
  `update_skill_group(imbued_support=...)`, '' clears it); `search_gems(kind='imbuable')` lists the candidates and
  `search_gems(kind='exceptional')` the Exceptional gems. `unsupported_mechanics(scope="build")` scans the imbued
  support's lines too.
- **Pearl of Tsoatha** (Prismatic Ring, level 30): skills socketed in the Helmet, Gloves or Boots, or granted by
  the passive tree, are supported by a level 20 support (164 options in `PearlSupports.lua`).
- **Matching-socket quality**: since 3.29 any gem fits any socket, and a gem whose colour (R, G or B) matches its
  socket gets +10% quality. PoB applies it only when the group has a slot (`add_skill_group(slot=...)`) and the gem
  order in the group lines up with the item's socket colours. **White sockets give no bonus** unless the item says
  gems socketed always have the quality bonus from socket colour.

## Items and tree systems from 3.27-3.30
- **Foulborn** uniques carry mutated lines; each equipped one counts toward Breachlord's 4+ Foulborn threshold.
- **Vestigial** implicits come from specific uniques, go only on the same item type and survive corruption.
- **Grafts** (Graft 1, Graft 2) only calculate on the 3.27 tree; on 3.28+ trees they do nothing.
- **Putrid Seed** (Mycelium Core): Large/outer jewel socket only. Model its grown notables with
  `equip_unique(name="Putrid Seed", slot="Jewel <node id>", extra_mods=...)`, up to 4 lines of
  "1 Added Passive Skill is <Notable>".
- **Blood Shrines**: the config options appear and apply only with Waxen Soul ("Gain a random Blood Shrine buff
  every 10 seconds"); `search_config(query="Blood Shrine")` lists them.
- **Pantheon Aspects** (Lunaris, Solaris, the Brine King, Arakaali): add "Grants Level 20 Aspect of ..." to the
  item text in `equip_item`; their stack configs then appear in `search_config`.
- **Runegrafts**: 32 mastery replacements, e.g. Gemcraft (+1 to non-Exceptional supports), the Bound (20%
  increased Gloves, 20% reduced Boots bonuses), Stability, Time, Treachery. `search_tattoos(kind=..., node=...)`
  lists Tattoos and Runegrafts that fit a node, `set_tattoo(node=..., tattoo=...)` places one ('' removes it),
  `allocated_passives` reports them under `overrides` and `rank_tattoos` ranks them by PoB's numbers.
- **Abyss timeless jewels** (Zorath, Vile Assembled): Baleful Dominion (Hypnotic, Kurgal) grants
  Reconstructed Essence (Life Recoup also recovers Mana, 50% less recovery from Recoup); Festering Vengeance
  (Murderous) grants Overwhelming Hate; Extinguishing Grasp (Searching) grants Weighted Exchange; Destructive
  Aspiration (Ghastly) grants The Loyal Few; Reclaimed Malevolence is the vendor-recipe Assembled Eye Jewel.
- **Heroic Tragedy** (Kalguur): Vorana grants Black Scythe Training (no ES, evasion and PDR from 200% of Ward),
  Uhtred grants Celestial Mathematics, Medved grants The Unbreaking Circle.
- **3.29 keystones**: Bitter Frost (cold only), Roiling Tempest (lightning only, 25% more maximum and 50% less
  minimum), Voracious Flame (fire only, extra ignite, 1 s base duration). Occultist gained Unhallowed Rite.
- **Cost Efficiency** replaced "reduced Mana Cost" on the 3.30 tree; read it as lower cost, not more damage.

## 3.29-3.30 ascendancy changes and unparsed nodes
- **Assassin**: Deathmarked (triggered Assassin's Mark), Infused Toxins (all hit damage can poison), Shadowed Blood
  (40% physical recoup, unaffected by damaging ailments), Mistwalker (Elusive on crit), Mystical Infusion (spell
  crit chance Bifurcates, 30% less spell crit), Assassination Style: Knife in the Back or For the Jugular.
- **Inquisitor**: Instruments of Justice now holds "base spell crit equals main-hand weapon".
- **Hierophant**: Ritual of Awakening is 3% more damage per summoned totem. **Guardian**: Marshal of Divinity.
- **Reliquarian**: four Displays with 23 options in all, one option each.
  - Armour Display: Death's Door, Shadowstitch, The Brass Dome, Crown of the Inward Eye, The Scales of Justice.
  - Jewellery Display: Blackflame, Choir of the Storm, The Arkhon's Tools, Box of Jewels, Natural Hierarchy, Praxis.
  - Martial Weapon Display: Rigwald's Quills, The Monastery Bell, Essentia Sanguis, Starcaller, Tidebreaker, The
    Living Blade.
  - Caster Weapon Display: The Crustacean's Call, The Draugur's Lantern, Foulborn Tremor Rod, Festering
    Resentment, Shade of Solaris, United in Dream.
- **Luminary**: all six Mercenary notables (Noble Blood, Bestowed Knighthood, Oath of Fealty, Loyal Bodyguard,
  Legendary Arms, Golden Glory) are unparsed; model the Mercenary's effect with `custom_mods`.
- **Name collision**: Ascendant's Ranger option is a node named "Warden", the same name as the Warden start node;
  allocate it by node id from `search_passives`.
- Unparsed notables (no effect in PoB numbers):
  - Reliquarian: Box of Jewels, The Crustacean's Call, The Draugur's Lantern, Foulborn Tremor Rod, The Living
    Blade, The Monastery Bell, Tidebreaker, Blackflame.
  - Deadeye: Avidity, Far Shot, Focal Point, Ricochet, Occupying Force, Wind Ward.
  - Saboteur: Bomb Specialist, Calculated Risk, Chain Reaction, Demolitions Specialist, Perfect Crime, Shrapnel
    Specialist.
  - Pathfinder: Master Toxicist's "When you kill a Poisoned Enemy during any Flask Effect, Enemies within 1.5
    metres are Poisoned" (`ModCache.lua` caches it unparsed) and Master Alchemist's "Removes Ailments when you
    use a Flask". Master Toxicist's "Poisons you inflict during any Flask Effect have 20% chance to deal 100% more
    Damage" **is** parsed (as 20% more poison damage while using a flask), as are Master Distiller and Master
    Surgeon.
  - Assassin: Deathmarked, Toxic Delivery. Juggernaut: Unflinching, Untiring, Unyielding.

See `guide('archetypes')` for ascendancy choice, `guide('endgame')` for targets and `guide('layering')` for
defence layers these systems add to.
