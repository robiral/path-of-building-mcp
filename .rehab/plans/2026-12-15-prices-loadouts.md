# Plan: live prices, PoB loadouts and budgeted minmax builds

Branch: `feat/prices-loadouts` (base `ddb0758`). Repo: `path-of-building-mcp` (repo root). Python 3.12 venv at
`.venv` (`.venv\Scripts\python` on Windows). PoB source vendored at `vendor/PathOfBuilding` (v2.69.1, patch 3.30).
Two files are modified but NOT part of this work and must never be staged: `src/pob_mcp/lua/api/reasons.lua`,
`tests/test_engine_matcher.py`.

## 1. Goal
User story: as an AI agent driving this MCP, I can (a) price uniques, gems, currency and Viscera from poe.ninja
and rares from the official trade site, (b) create, copy, switch, rename and delete PoB Loadouts ("Act 1",
"Act 2", ... progression sets in one build, exactly like the desktop app's Loadouts dropdown), and (c) follow a
prompt that minmaxes a build for any ascendancy + skill from PoB's own numbers (not creator builds): staged
leveling loadouts, then the best damage and survivability gear within a budget priced live.

Acceptance criteria:
- AC1 `price_check` returns poe.ninja chaos/divine prices for named uniques, gems (level/quality/corrupted
  filters), Viscera and exchange currency, plus the current Divine->Chaos rate, for the current league by default.
- AC2 `trade_search` searches the official trade API (anonymous) from mod requests, pseudo totals or an item's
  text, honours the trade API rate-limit headers, and returns the cheapest listings with prices converted to
  chaos and divines and a trade-site URL.
- AC3 `price_build` estimates the current build's cost: uniques and gems from poe.ninja, rares optionally from
  trade searches, with a total and a list of unpriced items.
- AC4 `loadout` tool lists PoB loadouts and creates (blank or copied), switches, renames and deletes them;
  each loadout keeps its own tree, items, skills and config; loadouts survive export/import.
- AC5 Network boundary: GETs only to existing hosts plus `poe.ninja` economy API and `www.pathofexile.com`
  `/api/trade/` paths; POST only to `https://www.pathofexile.com/api/trade/search/...`; unit-tested refusals.
- AC6 Prompts: `create_build` and new `minmax_build` instruct staged loadouts, live pricing, budget allocation
  by gain per cost and no creator-build basis; guides and README describe the new tools.
- AC7 Full suite green, anti-slop lint PASS, `verify_changes.py` 0 failures.

Baseline (2026-12-15): `python -m pytest -q` = 441 passed, 2 skipped. Lint PASS.

## 2. Read First
- `src/pob_mcp/net.py` (whole file): allow-listed fetch; extend, do not weaken.
- `src/pob_mcp/poedb.py` (class `PoeDB`): exemplar for a cached network client used from tools.
- `src/pob_mcp/toolset_calc_data.py:47` (`_poedb = PoeDB()`), `:274-300` (`poedb_search`/`poedb_page`
  with `asyncio.to_thread` and `user_error`): exemplar for network-backed tools.
- `src/pob_mcp/app.py:99-121` (`to_text`, `run`, `user_error`); `src/pob_mcp/server.py` (TOOLSETS, prompts).
- `src/pob_mcp/lua/api/build.lua:268-320` (`build_loadouts`, `build_set_loadout` via `U.mutate`): exemplar Lua.
- `vendor/PathOfBuilding/src/Modules/Build.lua:684-1030`: PoB's own `SyncLoadouts`, `NewLoadout`,
  `CopyLoadout`, `RenameLoadout`, `DeleteLoadout`, `GetLoadoutByName`, `SetActiveLoadout`. Wrap these; do not
  reimplement them. A loadout = tree spec + item set + skill set + config set with the same title.
- `vendor/PathOfBuilding/src/Classes/TradeQueryRequests.lua`: PoB's own trade client (endpoints, 429 backoff).
- `tests/conftest.py` (engine fixture, `requires_pob`), `tests/test_engine_build.py` (engine test idiom),
  `tests/test_units.py` (offline tests), `tests/test_live_poedb.py:15-19` (opt-in network marker idiom).
- Guides to update: `src/pob_mcp/knowledge/{progression,economy,improve,archetypes,workflow}.md`.

Verified live facts (2026-12-15):
- Trade leagues: `GET https://www.pathofexile.com/api/trade/data/leagues` -> `{"result":[{"id":"Covens","realm":"pc"},...]}`.
  Current challenge league = first `realm=="pc"` id not containing Standard, Hardcore, HC, Ruthless or SSF.
- Trade search: `POST https://www.pathofexile.com/api/trade/search/{league}` JSON body
  `{"query":{"status":{"option":"online"},"type":"Vaal Regalia","stats":[{"type":"and","filters":[{"id":"pseudo.pseudo_total_life","value":{"min":70}}]}]},"sort":{"price":"asc"}}`
  -> `{"id","total","result":[hashes]}`. Fetch: `GET /api/trade/fetch/{h1,h2,...(<=10)}?query={id}` ->
  `result[i].listing.price {type, amount, currency}`, `result[i].item {name, typeLine, ilvl, explicitMods, implicitMods, craftedMods, ...}`.
  Anonymous works. Headers: `X-Rate-Limit-Policy`, `X-Rate-Limit-Ip: 5:10:60,15:60:300,30:300:1800,...`
  (max:period_s:penalty_s), `X-Rate-Limit-Ip-State: 1:10:0,...` (count:period:active_penalty_s). 429 sends `Retry-After`.
  Stat ids list: `GET https://www.pathofexile.com/api/trade/data/stats`. Browser URL: `https://www.pathofexile.com/trade/search/{league}/{id}`.
- poe.ninja (league param = trade league id, e.g. `Covens`, `Standard`):
  items `GET https://poe.ninja/poe1/api/economy/stash/current/item/overview?league=Covens&type=T` -> `{"lines":[{name, baseType, variant, links?, gemLevel, gemQuality, corrupted, chaosValue, divineValue, listingCount, itemType, detailsId}]}`.
  Working T: UniqueWeapon, UniqueArmour, UniqueAccessory, UniqueFlask, UniqueJewel, UniqueRelic, UniqueTincture,
  ClusterJewel, BaseType (7.7 MB), Beast, Map, Invitation, UniqueMap, BlightedMap, Viscera, SkillGem (3.9 MB).
  Exchange `GET https://poe.ninja/poe1/api/economy/exchange/current/overview?league=Covens&type=T` ->
  `{"core":{"items":[...],"rates":{"divine":0.003882},"primary":"chaos"},"lines":[{id, primaryValue (chaos)}],"items":[{id,name,category}]}`.
  Working T: Currency, Fragment, Thread, Essence, Fossil, Omen, Oil. Divine price = Currency line `id=="divine"` `primaryValue` (257.6 today).
  Old `/api/data/...` endpoints return 404.

## 3. Architecture
```
net.py        + request()/post_json() with path-prefix allow-list, RateLimited error, bigger cap for ninja
prices.py     NEW: RateLimiter (pure), Ninja (cached overviews + rates), Trade (stats index, line->stat match,
              search+fetch, price conversion). No MCP imports. Injected fetchers + clock for offline tests.
toolset_prices.py NEW: price_check, trade_search, price_build (asyncio.to_thread, user_error)
lua/api/build.lua + build_loadout_list/new/switch/rename/delete wrapping PoB buildMode methods
toolset_build.py  + loadout(action, name, copy_from, new_name) tool (keep existing `loadouts` tool unchanged)
server.py     TOOLSETS += toolset_prices; prompts create_build + minmax_build share one text builder
```
Layer order respected: net -> prices -> toolset_prices -> server.

## 4. Tasks & Checkpoints

### Checkpoint 1 (T1 and T2 in parallel; disjoint files)

**T1 Prices core** - owns `src/pob_mcp/net.py`, `src/pob_mcp/prices.py` (new), `tests/test_prices.py` (new),
`tests/test_live_prices.py` (new).
- net.py: add `NINJA_HOSTS = frozenset({"poe.ninja"})`, `TRADE_HOSTS = frozenset({"www.pathofexile.com"})`,
  `class RateLimited(NetError)` with `retry_after: float`. `check_url(url, allowed, path_prefix=None)` rejects
  paths not starting with `path_prefix` when given. Add `request(url, allowed, *, data: bytes|None=None,
  content_type=None, path_prefix=None, timeout, max_bytes) -> tuple[bytes, dict[str,str]]` (returns body and
  response headers; HTTP 429 -> `RateLimited` using `Retry-After`; redirects keep the allow-list AND path prefix).
  POST (`data` set) is refused unless host in `TRADE_HOSTS` and path starts with `/api/trade/search/`.
  `fetch()` keeps its signature and behaviour (wrap `request`). Do not add hosts to `BUILD_SITE_HOSTS`.
- prices.py: 
  - `RateLimiter(clock=time.monotonic, sleep=time.sleep)`: `update(policy, rules_header, state_header)`,
    `wait_time(policy) -> float` (seconds until one more request fits every `max:period` rule given recorded
    request times, or the active penalty from state), `acquire(policy, max_wait)` sleeps when the wait is
    <= max_wait else raises `net.RateLimited`. Record each request time. Known policies before first header:
    search `5:10`, fetch `12:4` (from the verified headers).
  - `Ninja(request=net.request, clock=time.time, ttl=1800)`: `current_league()` (trade leagues endpoint, rule
    above, cached), `overview(league, kind, type)` cached per (league, kind, type) for ttl, max_bytes 32 MiB;
    `rates(league)` -> `{"chaosPerDivine": float, "chaos": {currency_id_or_lower_name: chaos_value}}` from the
    Currency exchange (include trade ids such as `divine`, `exalted`, `chaos`=1);
    `lookup(names, league, item_type=None, gem_level=None, gem_quality=None, corrupted=None, links=None, limit=8)`:
    exact case-insensitive name match first, else substring; default search order = unique types, SkillGem,
    Viscera, ClusterJewel, then exchange types (BaseType only when `item_type="BaseType"`). Filters apply when
    given (`links` matches the line's `links`, missing = 0). Each result: name, type, baseType, variant, links,
    gemLevel, gemQuality, corrupted, chaos, divine (chaos / chaosPerDivine when divineValue absent),
    listingCount, lowConfidence (listingCount < 5).
  - `Trade(request=net.request, limiter=RateLimiter(), ninja=None, max_wait=10.0)`: `stats_index()` cached from
    `/api/trade/data/stats` (map normalised text per category: explicit, implicit, crafted, enchant, fractured,
    pseudo -> id); `match_line(line) -> (stat_id, value) | None`: strip PoB prefixes `{crafted}` (category
    crafted), `{enchant}`, `{fractured}`, `{range:..}`, `{tags:..}`, `{custom}`; replace each number (signed,
    decimal) with `#` (keep a leading `+`); value = the number, or the average of two numbers for "Adds # to #";
    try the line's category then explicit. `PSEUDO` friendly-name map (verify each id exists in the live stats
    file; include at least total life, total energy shield, total elemental resistance, total resistance,
    total chaos resistance, total strength/dexterity/intelligence, total all attributes if present).
    `search(league, *, name=None, base=None, stats=[(id, min, max)], pseudo={friendly_or_id: min},
    item_level_min=None, links_min=None, rarity=None, online=True, limit=10)` -> POST then one fetch of
    `min(limit, 10)` hashes; returns `{"total", "queryId", "url", "listings":[{price:{amount,currency},
    chaos, divine, name, base, itemLevel, mods:[...lines]}]}` without account or character names.
    `search_item_text(league, text, tolerance=0.1, limit=10)`: parse PoB/in-game item text (rarity, name,
    base, mod lines), match each line, min = value*(1-tolerance) (rounded down; for negative values skip min),
    return the search plus `unmatched` lines. Prices converted with `ninja.rates(league)`.
- tests/test_prices.py (offline, fake request functions, fake clock): rate-limiter waits and penalty; 429 ->
  RateLimited; net refuses POST to other paths/hosts and GET outside allowed prefix; ninja lookup filters
  (gem level/corrupted, links) and divine conversion; trade `match_line` for "+92 to maximum Life",
  "Adds 10 to 20 Physical Damage to Attacks" (value 15), `{crafted}+30 to Intelligence` (crafted category),
  an unmatched line; `search` builds the expected JSON body and converts a divine listing to chaos.
- tests/test_live_prices.py: opt-in (`POB_MCP_LIVE_TESTS=1`, markers `network`) one ninja lookup
  ("Kaom's Heart" chaos > 0) and one trade search (Vaal Regalia, total life >= 70, >= 1 listing).
- Verify: `.venv\Scripts\python -m pytest -q tests/test_prices.py tests/test_units.py`.

**T2 Loadouts** - owns `src/pob_mcp/lua/api/build.lua`, `src/pob_mcp/toolset_build.py`,
`tests/test_engine_loadouts.py` (new).
- Lua (exemplar `build.lua:291` `U.mutate`): `M.build_loadout_list()` -> `{loadouts=[{name, active, specId,
  itemSetId, skillSetId, configSetId}], sets=M.build_loadouts()}` (call `build:SyncLoadouts()` first; names
  from `build.controls.buildLoadouts.list` skipping entries starting with `^7^7`; ids from
  `build:GetLoadoutByName`). `M.build_loadout_new{name, copyFrom}` (copyFrom -> `build:CopyLoadout`, else
  `build:NewLoadout`; then SyncLoadouts; fail on duplicate name, missing source, empty name, braces `{}` or
  > 60 chars). `M.build_loadout_switch{name}`, `M.build_loadout_rename{name,newName}`,
  `M.build_loadout_delete{name}` (refuse the last loadout; next = first other). All mutating ones go through
  `U.mutate` (undo + statChanges) and return the list. Confirm headless `build.controls.buildLoadouts` exists;
  if a PoB method needs a UI control that is absent, guard it rather than patching vendor code.
  Character level, bandit and pantheon are build-wide in PoB (not per loadout): return
  `note = "level, bandit and pantheon are shared by all loadouts"` from list.
- Python (exemplar `toolset_build.py` `loadouts` tool): `loadout(action: Literal["list","create","switch",
  "rename","delete"]="list", name=None, copy_from=None, new_name=None)`; ToolError on missing args.
- tests/test_engine_loadouts.py (exemplar `tests/test_engine_build.py`): create "Act 1" copied from the
  default loadout, switch to it, allocate/deallocate a passive or change a gem there, switch back and assert the
  default is unchanged; export_build then load_build keeps both loadouts; rename; delete; undo restores a deleted
  loadout; errors for duplicate name and unknown source.
- Verify: `.venv\Scripts\python -m pytest -q tests/test_engine_loadouts.py tests/test_engine_build.py`.

### Checkpoint 2 (serial: T3 then T4)

**T3 Price tools and prompts** - owns `src/pob_mcp/toolset_prices.py` (new), `src/pob_mcp/server.py`,
`tests/test_server.py`, `tests/test_price_tools.py` (new; offline tests of `price_build` and `trade_search`
with monkeypatched `_ninja` / `_trade` and the engine fixture).
- Tools (`asyncio.to_thread`, errors via `user_error`, results via `to_text`), module singletons
  `_ninja = Ninja()`, `_trade = Trade(ninja=_ninja)`:
  - `price_check(items: list[str], league=None, item_type=None, gem_level=None, gem_quality=None,
    corrupted=None, links=None)` -> `{league, chaosPerDivine, source:"poe.ninja", results:{name:[...]}}`.
  - `trade_search(league=None, item_text=None, base=None, name=None, mods: list[{text, min?, max?}]|None,
    pseudo: dict[str,float]|None, tolerance=0.1, item_level_min=None, links_min=None, limit=10)`;
    `mods[].text` is a mod line matched with `match_line` (explicit min/max override the parsed number).
  - `price_build(league=None, include_rares=False, rare_limit=6)`: read `items_list(detail=True)` and
    `skills_list` through `run(...)`; uniques -> ninja by name (pass links when the item has 5+ linked
    sockets), gems -> ninja SkillGem by name + level + quality + corrupted (closest line), Viscera -> ninja,
    rares -> `search_item_text` with tolerance 0.15 (median of the cheapest 5) only when `include_rares`, up
    to `rare_limit`; magic/normal items and unmatched items go to `unpriced`. Output per item and totals in
    chaos and divines plus `pricedAt` (UTC ISO) and league.
- server.py: add `toolset_prices` to imports and TOOLSETS. Replace `create_build` body with a shared builder
  `_build_prompt(goal, budget, league, minmax: bool)` and add `@server.prompt() minmax_build(ascendancy, skill="",
  budget="league start", league="current")`. Text must cover: derive from PoB numbers, not an imported creator
  build (comparison allowed after); shortlist and shoot-out skills (guide 'archetypes') when `skill` is empty;
  stage loadouts with `loadout(action="create", copy_from=...)` named like "Act 1-3 (1-33)", "Act 4-10 (33-68)",
  "Early maps (68-80)", "Endgame (budget)"; per stage tree within points, gems by level requirement, gear;
  price with `price_check` / `trade_search` / `price_build`; spend the budget by (DPS % + EHP %) gain per
  chaos while keeping defensive floors (guide 'endgame'); report prices with league and date. Keep guide
  references in `guide('topic')` form (a unit test checks they exist).
- tests/test_server.py: add the new tool names to the registered set check and assert `minmax_build` exists
  and its text mentions `loadout(` and `price_build`; keep existing assertions (extend only).
- Verify: `.venv\Scripts\python -m pytest -q tests/test_server.py tests/test_units.py`.

**T4 Guides and docs** - owns `src/pob_mcp/knowledge/progression.md`, `economy.md`, `improve.md`,
`archetypes.md`, `workflow.md`, `README.md`, `src/pob_mcp/app.py`.
- progression.md "Building the stages with the tools": replace the snapshot workaround with loadouts (create by
  copying, switch, per-stage tree/gems/items/config; level is build-wide, so `set_character(level=N)` before
  judging a stage and restore the final level before export). economy.md: add "Live prices" (price_check for
  uniques/gems/currency/Viscera; trade_search for rares; price_build for totals; poe.ninja is a median of
  listings; bands stay the fallback when offline). improve.md item-upgrade recipe: price targets with
  trade_search / price_check. archetypes.md step 5 and workflow.md: mention loadouts and pricing.
  README: tools table rows for prices and `loadout`, prompts list, security model network sentence.
  app.py INSTRUCTIONS: one line on prices and loadouts.
- Verify: `.venv\Scripts\python -m pytest -q tests/test_units.py` (guide cross-reference test).

## 5. How It Runs (Fresh Lead contract)
- Read this plan fully; confirm branch `feat/prices-loadouts` and that only the two foreign files are dirty.
- Lead writes no product, test or guide code; Lead only runs commands, inspects diffs, updates section 8 of this
  plan and commits.
- Dispatch each checkpoint's tasks with briefs naming: scope, owned files ONLY, exemplar, zero-slop comment rule
  (only public docstrings and rare WHY:/INVARIANT:/SAFETY: comments), proof command, report format, and a ban on
  git writes, editing this plan, touching `.rehab-lint.json`, `.rehab-baseline.json`, `tools/rehab`,
  `.pre-commit-config.yaml`, `AGENTS.md`, `GEMINI.md`, the two foreign files, or weakening existing tests.
- After each worker: `git status --porcelain` and `git diff --name-only`; revert anything outside owned files.
- Commit per checkpoint with `git add -- <explicit files>` only; never `git add -A`/`.`.
- Handoff cap: stop after 2 checkpoints or 8 dispatches; write state to section 8.

## 6. Proof
Commands (run separately):
- `.venv\Scripts\python -m compileall -q src`
- `.venv\Scripts\python -m pytest -q`
- `.venv\Scripts\python tools/rehab/anti_slop_lint.py --repo . --changed-only --baseline .rehab-baseline.json`
- `.venv\Scripts\python -IB tools/rehab/verify_changes.py`
- Optional live: `$env:POB_MCP_LIVE_TESTS="1"; .venv\Scripts\python -m pytest -q tests/test_live_prices.py`

Mutations (apply one, confirm the named test fails, apply the exact reverse edit, confirm green):
- AC1: in `Ninja.lookup` ignore `gem_level` -> test_prices gem-level filter test fails.
- AC2: in `RateLimiter.wait_time` return 0 -> limiter test fails; in `match_line` drop the "Adds # to #"
  averaging -> match test fails.
- AC3: in `price_build` skip uniques -> the `tests/test_price_tools.py` price_build test fails.
- AC4: in `build_loadout_new` call `NewLoadout` even when copyFrom is set -> loadout copy test fails.
- AC5: remove the POST path check in net -> refusal test fails.
- AC6: drop `loadout(` from the minmax prompt -> test_server fails.

## 7. Cold Review
Reviewed 2026-12-15 by a fresh read-only agent. Every finding below is accepted. Where this section conflicts with
section 4, THIS SECTION WINS.

Blockers
- B1 (T3) `tests/test_server.py` pins `{p.name for p in prompts} == {"create_build","improve_build","review_build"}`.
  T3 changes that equality to the four-prompt set including `minmax_build` (an intended contract change, not a
  weakening).
- B2 (T2) PoB `DeleteLoadout` (`Build.lua:902`) removes the spec without updating `treeTab.activeSpec`, and
  `SetActiveLoadout` skips the switch when ids match, leaving `build.spec` on the deleted spec. In
  `build_loadout_delete`: resolve the loadout first (fail if missing; refuse the last one); next = the current
  active loadout unless it is the one being deleted, else the first other; call `build:DeleteLoadout(name,
  nextName)`; then re-resolve next with `GetLoadoutByName` and ALWAYS call `treeTab:SetActiveSpec(next.specId)`,
  `itemsTab:SetActiveItemSet(next.itemSetId)`, `skillsTab:SetActiveSkillSet(next.skillSetId)`,
  `configTab:SetActiveConfigSet(next.configSetId)` and `build:SyncLoadouts()`. Engine test: delete the active
  first loadout, then `build_info` and `allocated_passives` must equal the next loadout's.

Major
- M1 (T3) `minmax_build(ascendancy="", skill="", budget="league start", league="current")`. Empty ascendancy
  and/or skill -> shortlist ascendancy+skill pairs (guide('archetypes')) and shoot them out with PoB numbers.
- M2 (T1/T3) Each trade listing also returns `itemText` in PoB paste format (`Rarity:`, name, base,
  `Item Level:`, `Implicits: N`, implicit lines, explicit lines with `{crafted}` for crafted mods, `Corrupted`)
  so the agent can run `what_if([{tool:"equip_item", args:{text: itemText, slot}}])` or `compare_items` and
  rank listings by stat gain per chaos. The prompts tell it to do that.
- M3 (T1) `RateLimiter.penalize(policy, seconds)`; `Trade` calls it on `RateLimited` (from 429 Retry-After) and
  when the state header shows an active penalty, so later `acquire` calls refuse immediately with the remaining
  wait. Guard limiter state and the Ninja/Trade caches with `threading.Lock` (tools run concurrently in threads).
- M4 (T1) net constants: `NINJA_PREFIX = "/poe1/api/economy/"`, `TRADE_PREFIX = "/api/trade/"`,
  `POST_PREFIX = "/api/trade/search/"`. `Ninja.current_league()` uses `TRADE_HOSTS` + `TRADE_PREFIX`. Never send
  `Cookie` or `Authorization` headers and never read `POESESSID` or any credential. Listings omit
  `listing.account` and `listing.whisper` (whisper contains the character name); a unit test asserts neither
  the account name nor the whisper text appears in output.
- M5 (T2) `create` copies the ACTIVE loadout by default (`copyFrom` defaults to the active loadout's name);
  `blank=true` creates PoB's fresh loadout (new Scion tree at the latest version, empty items and skills) and
  the tool description says so.
- M6 (T3) price_build inputs: no gem `corrupted` field exists, so gems match by name + level + quality only
  (pick the uncorrupted line when both exist). Links = the largest dash-joined group in the item's `sockets`
  string (`R-G-B B` -> 3). Rares use items_list `implicits`/`explicits`/`enchants`, stripping trailing
  `(crafted)` (map to `{crafted}`) and `[NOT SUPPORTED BY POB]` annotations; never feed `raw`. Add
  `loadout: str | None` to `price_build`: when given, switch to it, price, and switch back (via `run`).
- M7 (T1) `lookup` without `item_type` stops at the first type that has an exact name match (search order as
  specified) and fetches overviews in a small thread pool (max 4) when it must scan several; per-request timeout
  20 s; overview cache keeps working across calls.

Minor
- Name the new tool `manage_loadouts` (not `loadout`); its description says the existing `loadouts` tool lists
  and switches raw sets by number, and `loadouts`' description is NOT edited (T2 may add one cross-reference
  sentence). Prompts and guides use `manage_loadouts(action="create", ...)`. `WHAT_IF_TOOLS` in
  `toolset_calc_data.py` stays unchanged on purpose.
- Linked loadout names like "Act 1 {1}": switch/delete accept them; create rejects braces; rename keeps an
  existing `{id}` suffix (appends it to the new name if missing).
- `active` is computed by comparing each loadout's ids with `treeTab.activeSpec` and the active item/skill/config
  set ids (not `build.activeLoadout`).
- AC4 mutation: the copy test asserts that right after create the new loadout has the same allocated node count
  and the same gems as its source.
- PSEUDO ids are hardcoded: `pseudo.pseudo_total_life`, `pseudo.pseudo_total_energy_shield`,
  `pseudo.pseudo_total_elemental_resistance`, `pseudo.pseudo_total_resistance`,
  `pseudo.pseudo_total_chaos_resistance`, `pseudo.pseudo_total_strength`, `pseudo.pseudo_total_dexterity`,
  `pseudo.pseudo_total_intelligence`, `pseudo.pseudo_total_all_attributes`; `tests/test_live_prices.py` checks
  they exist in the live stats list.
- `match_line`: for a weapon/armour base prefer a stat whose text ends in `(Local)` when both exist; map
  "reduced" to the matching "increased" stat with a negative value (and vice versa for "less"/"more" if present).
- Currency missing from ninja rates -> `chaos: null`, and price_build lists the item under `unpriced`.
- `USER_AGENT` becomes `f"pob-mcp/{__version__} (+https://github.com/robiral/path-of-building-mcp)"` (import
  the version from `pob_mcp`; avoid an import cycle: `__init__` must not import net).
- T3 `tests/test_price_tools.py` drives tools through the in-process MCP `Client(server)` used by
  `tests/test_server.py` (global engine), monkeypatching `toolset_prices._ninja` and `toolset_prices._trade` with
  fakes. Mark it `engine` like the other engine-using tests.

## 8. Amendments / Log
- 2026-12-15 Checkpoint 0: `ddb0758` committed the game-context guides and improve_build prompt.
- 2026-12-15 Amendment A1 (T2): build.lua would exceed the 400-line SLOP-002 limit (569). T2 also owns NEW
  `src/pob_mcp/lua/api/loadouts.lua` (loadout functions) and a one-word edit adding "loadouts" to MODULES in
  `src/pob_mcp/lua/api/init.lua`. AC4 mutation applies to `loadouts.lua`.
- 2026-12-15 Lead: line 3 absolute workstation path replaced with repo-relative wording (lint HYG-001).
- 2026-12-15 Amendment A2 (T1): prices.py (757 lines) exceeds SLOP-002. T1 also owns NEW
  `src/pob_mcp/prices_core.py` (RateLimiter, to_chaos, PSEUDO, cache), `src/pob_mcp/prices_ninja.py` (Ninja),
  `src/pob_mcp/prices_items.py` (item text, listings), `tests/test_prices_trade.py`, `tests/price_fakes.py`;
  `prices.py` keeps Trade and re-exports. T1 proof adds `tests/test_prices_trade.py`. Mutation targets move:
  AC1 -> prices_ninja.py, AC2 limiter -> prices_core.py.
- 2026-12-15 Checkpoint 1: `8889e39` (13 files: net.py, prices{,_core,_ninja,_items}.py, lua/api/{loadouts,init}.lua,
  toolset_build.py, tests/{price_fakes,test_prices,test_prices_trade,test_live_prices,test_engine_loadouts}.py).
  Full suite 489 passed, 5 skipped (3 new opt-in live). compileall OK; lint PASS; verify_changes 0 failures.
  Live (T1): 3 passed, no CAPTCHA/login. Mutations (lead-dispatched verifier, hashes restored): AC1 caught
  (gem filter test), AC2 limiter caught (4 tests), AC2 averaging caught (2), AC4 caught (2 copy tests), AC5
  caught (3 refusal params). T1 deviations: rates failure -> listing chaos None; query id up to 4096 chars;
  live mods may be dicts; search_item_text adds `matched`. T2 deviations: `blank` arg; lone sets renamed to the
  source loadout name before copy; refuses copying a loadout on an older tree; validation before U.mutate.
- 2026-12-15 Checkpoint 2: `cd7efce` (11 files: toolset_prices.py, server.py, tests/test_server.py,
  tests/test_price_tools.py, knowledge/{progression,economy,improve,archetypes,workflow}.md, README.md, app.py).
  Full suite 494 passed, 5 skipped. compileall OK; lint PASS; verify_changes 0 failures. Mutations (lead-dispatched
  verifier, hashes restored): AC3 caught (3 price_build tests), AC6 caught (test_guides_and_prompts; check adapted
  to `manage_loadouts(` per section 7 rename). T3 deviations: item_text refuses extra filters; price_build skips
  item-granted/disabled gems; price_build(loadout) needs an active loadout and its two switches add undo entries.
  T4 added a README live-tests clause. Dispatches used: 6 of 8 (T1, T2, verifier, T3, T4, verifier).
  State: both checkpoints done; plan file itself is untracked (not committed); foreign files untouched.
- 2026-12-15 Coordinator acceptance: independent live end-to-end run through the MCP client (new build, loadout
  create/switch isolation, export/import keeps loadouts, price_check, trade_search with itemText fed to what_if,
  price_build, no account/whisper fields). Found one defect in my own acceptance run: gem_level/gem_quality
  filters emptied non-gem names in a mixed price_check. Fixed in prices_ninja `_passes` (gem filters only apply
  to SkillGem rows) with `test_ninja_gem_filters_leave_non_gems_in_a_mixed_lookup`; mutation (`gem = True`)
  failed that test, reversed, green.
