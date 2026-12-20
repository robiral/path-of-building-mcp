# Economy: budget tiers, what things cost, and how to keep a build affordable

PoB knows mods and numbers, not prices. Use this guide to put every item in a cost tier and keep a build inside the
user's budget. Prices move every league and every week: the bands below are rough (league 3.22-3.30 experience,
week 2+ of a trade league) and must not be quoted as live prices. For live prices use the tools under "Live
prices"; the bands are the fallback when they fail (offline, rate limited, SSF).

## Live prices
- `league_info()` first: the league every price uses (the trade site's current challenge league, or the
  `POB_MCP_LEAGUE` setting), the other trade leagues, and whether PoB models the live patch. Price in the league
  the user plays: Hardcore, Ruthless and Standard have separate economies and SSF has none. Tools accept
  wordings such as "Covens of Umbra", "hc" or "standard" and refuse leagues that do not exist.
- `price_check([names])`: poe.ninja chaos and divine prices for uniques, gems (`gem_level`, `gem_quality`,
  `corrupted` filters), Viscera and exchange currency, plus `chaosPerDivine`; current challenge league unless
  `league` is given. A price is a listing-based estimate, not a sale price; `lowConfidence` means fewer than
  5 listings.
- `trade_search`: cheapest online listings on the official trade site for rares and rolled items, from `mods`
  lines, `pseudo` totals (e.g. `{"total life": 70}`) or an item's `item_text`. Each listing has chaos and divine
  prices, the trade URL and `itemText`; feed that to `what_if([{tool:"equip_item", args:{text, slot}}])` or
  `compare_items` to rank listings by stat gain per chaos. Searches are anonymous and rate limited: search less
  often rather than retrying.
- `price_build(include_rares, rare_limit, loadout)`: the build's cost (uniques, gems and Viscera from poe.ninja;
  rares from trade listings when `include_rares`), with totals, `pricedAt`, league and an `unpriced` list to
  price by hand or by band.
- Report prices with league and date; they are a snapshot.

## Currency and units
- Chaos Orb (c) prices cheap items; Divine Orb (div) prices everything above ~1 div; Mirror of Kalandra marks the top.
- Divine:Chaos is usually 120-250c and drifts during a league (in 3.30 reported ~170-220c early, ~120-135c later;
  low confidence). Hold budgets in divines; convert chaos prices with `chaosPerDivine` from `price_check`, else
  the user's rate, else ~150c/div.
- Currency Exchange (Faustus, since 3.25) trades currency, fragments, essences and similar items for a gold fee.

## Budget tiers (community convention; use the user's number when they give one)
| Tier | Budget | Gear it assumes | Realistic content |
|---|---|---|---|
| League start / SSF | 0 to ~1 div | Self-found or 1-5c rares with life and two resistances, bench crafts, vendor-recipe weapons, 4-5 links, no unique the build depends on | Campaign to T16 maps, Atlas progress |
| Low | ~1-10 div | 6-link, essence-crafted rares, cheap enabling uniques, 1-3 cheap cluster jewels, 21/20 main gem | Red maps, Exarch/Eater, Maven |
| Medium | ~10-50 div | Eldritch-implicit armour, good rare or +gem-level weapon, a few Exceptional supports, good Large clusters, one Watcher's Eye or timeless jewel | Juiced maps, Uber Elder, some uber bosses |
| High | ~50-200+ div | Enlighten/Empower 3-4, high-level Exceptional supports, Forbidden Flame/Flesh pair, double-mod Watcher's Eye, top influenced or fractured bases | Uber pinnacle farming |
| Mirror | 300+ div or mirror-tier items | Mirror-tier crafts, Mageblood, perfect jewels | Min-maxing with steep diminishing returns |

"Unlimited" means the mirror tier: still prefer the highest-value item per slot, and say which items are luxury.

## Price bands by item category (rough, week 2+; verify before quoting)
| Category | Band |
|---|---|
| Life + two-resistance rare (essence + bench) | a few chaos to ~20c each; a full resistance-capped set <1-3 div by week 2 |
| 5-link | chaos tier after week 1 |
| 6-link | bench: 1500 Orbs of Fusing (a few div); beastcraft (Black Mórrigan) is often cheaper |
| Tabula Rasa | 10c to ~1 div (more on day 1) |
| 20/20 gem / 21/20 or 20/23 corrupted | chaos tier / tens of chaos to a few div for popular skills |
| Exceptional supports (endgame drops since 3.28; Awakened supports no longer drop except Awakened Empower, Enlighten and Enhance) | varies by gem and level; check poe.ninja |
| Enlighten / Empower (level 3) | ~5-30 div; level 4+ high to mirror tier; Enhance is cheap |
| Large cluster jewel with meta notables | ~1-20+ div; off-meta and Medium clusters mostly chaos tier |
| Timeless jewel | random: chaos; chosen seed and keystone: 1-50+ div |
| Watcher's Eye | one good mod: chaos to a few div; two meta mods: 10-100+ div (model 2-3 mods with `extra_mods`) |
| Forbidden Flame + Flesh (key ascendancy notable) | 5-100+ div per pair |
| Cheap enablers (Aegis Aurora, Ashes of the Stars, Bottled Faith, Melding of the Flesh, Badge of the Brotherhood) | chaos to ~10 div |
| Mid enablers (The Squire, Nimis) | ~5-20+ div |
| Uber-boss drops (Progenesis from Uber Maven, The Tides of Time from Uber Shaper) | ~5-50+ div and volatile; check live |
| Prismatic Oil anoints (33 recipes, new in 3.30) | no stable band yet; price the oil live |
| Headhunter / Mageblood | ~30-100 div / ~150-300 div |
| Rare attack weapon | 300-400 pDPS: chaos to ~1 div; 500-700+ pDPS: tens of div; top crafted: mirror |

Item level, influence and corruption change prices a lot; Replica and Foulborn uniques vary too much to band.

## How prices move during a league
- Day 1-3: chaos is scarce; meta uniques and skill-enabling items cost 3-10x their week-3 price. A league starter
  must not depend on them.
- Week 1: currency flows as players reach red maps; meta items stay inflated.
- Week 2-4: most enablers fall to a stable price; divines gain value against chaos.
- Late league: life/resistance rares and most uniques are nearly free; top items hold their divine value.
- SSF has no prices: budget is drops and time. Assume only bench crafts, essences, vendor recipes, Harvest and items
  the user owns.

## Crafting methods by budget (state of 3.30)
| Method | Budget | Notes |
|---|---|---|
| Crafting bench (life, resistances, attributes, sockets/links) | all | One bench mod per item unless "can have multiple crafted modifiers" |
| Essences, then bench-fill | league start / low | Guaranteed mod (e.g. Greed = life); the standard cheap rare |
| Fossils and resonators | low / medium | Weighted mod pools |
| Harvest reforges (keep prefixes/suffixes, reforge a mod type) | low to high | Resistance-type swaps cost 300 Lifeforce of two colours (3.30) |
| Eldritch currency (implicits on armour) | medium | Main mid-tier armour path |
| Beastcrafting (Black Mórrigan links, imprints) | low to high | 3.30: yellow beasts are no longer captured |
| Meta-crafting ("prefixes/suffixes cannot be changed") | high | 3.30: 4 Divine Orbs plus an extra currency per use; new 1-2 mod locks cost 1-2 div |
| Recombinators | high / mirror | 3.30: cannot be used on corrupted items |

Other 3.30 rules that affect gear plans (official patch notes): rare and magic drops from Act 6 onward can have an
Item Tier 2-5 that raises their mod tiers and link chances; scarabs are replaced by Threads; Orbs of Chance are
rare but much more likely to make a unique; Orbs of Binding are gone. In 3.29 sockets became white by default
and any gem fits any socket, so off-colour links no longer block a build. A gem in a socket of its own colour
gains +10% quality: PoB applies it only to a group added with `add_skill_group(slot=...)` whose gem order matches
the item's R/G/B socket order. White sockets give no +10% bonus unless the item says its sockets always match.
Slot-by-slot crafting tiers, flasks, jewels and anoints by budget: guide('gear'). Patch 3.30 Bloodlines,
Viscera and Exceptional/Imbued support rules: guide('covens').

## Getting the most damage per divine (low budget first)
1. Cap resistances and reach a sane life/ES pool before buying damage (guide `endgame` floors).
2. 4-link to 5-link to 6-link: each support is roughly a 20-40% more multiplier.
3. Attack builds: the weapon. Going from ~300 to ~500 pDPS often beats every other cheap upgrade together.
4. Spell and minion builds: gem levels (+1/+2 weapon, amulet, helmet) and a 21/20 main gem.
5. Cheap enabling uniques and cluster jewels with build-defining notables.
6. Exceptional supports for the main skill, then Enlighten/Empower.
7. High budget: Watcher's Eye, Forbidden jewels and mirror-tier rares add single digits to ~20% for 10-100x the
   cost; extra defence (suppression, max resistances, recovery) often helps more than damage there.

## Writing a budgeted plan with the tools
- Price each item you add (live prices first, bands as fallback) and keep a running total against the budget;
  `price_build` checks the total. Mark items above the budget as "later upgrade" instead of equipping them in
  the budget version.
- Rares: `craft_rare` with realistic tiers (lower `tier` or `roll` for cheap versions); `craftCheck` must pass.
- When the budget is fixed, rank candidate upgrades by `what_if` gain divided by their price (or cost band), then
  fill the budget from the top. Report the total spend and the next three upgrades past the budget.
