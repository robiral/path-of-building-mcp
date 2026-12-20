-- Rare or magic item text written from mod requests: each request takes a tier of the mod family it names on the base,
-- within the item level, the prefix/suffix limits, one mod per group, one essence mod and the bench's crafted-mod limit.
local U = POBMCP.util
local M = {}

local SOURCES = { natural = true, crafted = true, essence = true, veiled = true, beastcraft = true }
local CRAFTED = { crafted = true, beastcraft = true }
local RANGE = "%((%d+%.?%d*)%-(%d+%.?%d*)%)"
local MULTIMOD = "Can have up to 3 Crafted Modifiers"

local function pool(item, source, level, tags)
	local out = {}
	local function add(mod, rank)
		if mod.group and (mod.type == "Prefix" or mod.type == "Suffix") then
			out[#out + 1] = { mod = mod, rank = rank or 0 }
		end
	end
	if source == "crafted" then
		-- WHY: PoB's crafting list offers every bench craft for the item type whatever the item level, as craftCheck does.
		for _, mod in pairs(data.masterMods) do
			if mod.types and mod.types[item.base.type] then
				add(mod, mod.level)
			end
		end
	elseif source == "beastcraft" then
		-- WHY: Bestiary crafts carry zero spawn weight on purpose; the bench applies them whatever the base's tags.
		for _, mod in pairs(data.beastCraft) do
			add(mod, mod.level)
		end
	elseif source == "essence" then
		for _, essence in pairs(data.essences) do
			local id = essence.mods and essence.mods[item.base.type]
			if id and data.itemMods.Item[id] then
				add(data.itemMods.Item[id], essence.tier)
			end
		end
	else
		for _, mod in pairs(source == "natural" and item.affixes or data.veiledMods) do
			if item:GetModSpawnWeight(mod, tags) > 0 and (mod.level or 0) <= level then
				add(mod, mod.level)
			end
		end
	end
	return out
end

local function shown(text)
	return (text:gsub("\n", " / "))
end

-- WHY: a request names a family (group and wording) and the shortest wording carrying its words wins, so "maximum Life"
-- means the flat life prefix rather than a hybrid, a conditional or a minion mod with the same words.
local function magnitude(entry)
	local total = 0
	for number in table.concat(entry.mod, " "):gmatch("%d+") do
		total = total + tonumber(number)
	end
	return total
end

local function families(item, source, query, level, tags)
	local wanted = U.lower(U.modShape(query))
	local byKey, list = {}, {}
	for _, entry in ipairs(pool(item, source, level, tags)) do
		local shape = U.modShape(table.concat(entry.mod, "\n"))
		if U.matches(shown(shape) .. " " .. entry.mod.group, wanted) then
			local key = entry.mod.group .. "\0" .. shape
			local family = byKey[key]
			if not family then
				family = { group = entry.mod.group, affixType = entry.mod.type, shape = shape, tiers = {} }
				byKey[key] = family
				list[#list + 1] = family
			end
			table.insert(family.tiers, entry)
		end
	end
	for _, family in ipairs(list) do
		-- INVARIANT: equal ranks (the level 20 and 30 Aspect beastcrafts) need a tie-break, or pairs() order picks the tier.
		table.sort(family.tiers, function(a, b)
			if a.rank ~= b.rank then
				return a.rank > b.rank
			end
			local ma, mb = magnitude(a), magnitude(b)
			return ma > mb or (ma == mb and table.concat(a.mod, "\n") < table.concat(b.mod, "\n"))
		end)
	end
	table.sort(list, function(a, b)
		if #a.shape ~= #b.shape then
			return #a.shape < #b.shape
		end
		return a.group < b.group
	end)
	return list
end

-- WHY: a number in the request picks the best tier whose range starts at or below it and the roll that reaches it.
local function tierOf(family, target, tier, roll)
	if not target then
		return math.min(tier, #family.tiers), roll
	end
	for index, entry in ipairs(family.tiers) do
		local lo, hi = table.concat(entry.mod, "\n"):match(RANGE)
		lo, hi = tonumber(lo), tonumber(hi)
		if not lo or lo <= target then
			return index, (lo and hi > lo) and math.min(1, (target - lo) / (hi - lo)) or roll
		end
	end
	return #family.tiers, 0
end

local function others(list, shape)
	local out, seen = {}, { [shape] = true }
	for _, family in ipairs(list) do
		if not seen[family.shape] and #out < 3 then
			seen[family.shape] = true
			out[#out + 1] = shown(family.shape)
		end
	end
	return out[1] and out or nil
end

local function chooser(item, args, limit, level, magic)
	local state = { used = {}, counts = { Prefix = 0, Suffix = 0 }, picks = {}, skipped = {}, crafted = 0, essence = 0,
		tags = U.clusterTags(item) }
	local roll = math.min(1, math.max(0, tonumber(args.roll) or 0.5))
	local tier = math.max(1, math.floor(tonumber(args.tier) or 1))
	local function take(request, source, family, index, value, list)
		local entry = family.tiers[index]
		state.used[family.group] = request
		state.counts[family.affixType] = state.counts[family.affixType] + 1
		-- INVARIANT: a mod's tags join the item's, as a small cluster's notable bars a second notable.
		for _, tag in ipairs(entry.mod.tags or {}) do
			state.tags[tag] = true
		end
		table.insert(state.picks, { request = request, source = source, group = family.group, affixType = family.affixType,
			tier = index, tiers = #family.tiers, level = entry.mod.level, roll = math.floor(value * 1000 + 0.5) / 1000,
			mod = shown(table.concat(entry.mod, "\n")), lines = entry.mod, alternatives = others(list or {}, family.shape) })
	end
	return state, function(request, source, query)
		if not SOURCES[source] then
			return string.format("unknown source '%s'; use natural, crafted, essence, veiled or beastcraft", source)
		end
		local list = families(item, source, query, level, state.tags)
		local blocked = not list[1] and families(item, source, query, level, U.clusterTags(item))[1]
		if blocked then
			return string.format("'%s' cannot roll beside the mods already picked", shown(blocked.shape))
		elseif not list[1] then
			local skill = item.clusterJewel and item.clusterJewel.skills[item.clusterJewelSkill]
			return string.format("no %s mod on %s%s at item level %d matches", source, item.baseName,
				skill and " (" .. skill.name .. ")" or "", level)
		elseif source == "essence" and state.essence > 0 then
			return "an item has only one essence mod"
		elseif CRAFTED[source] and state.crafted >= (magic and 1 or 2) then
			return magic and "a magic item takes one bench craft" or "at most two bench crafts besides '" .. MULTIMOD .. "'"
		end
		local multimod = CRAFTED[source] and state.crafted == 1 and families(item, "crafted", MULTIMOD, level, state.tags)[1]
		local best = list[1]
		for _, family in ipairs(list) do
			local need = { Prefix = 0, Suffix = multimod and 1 or 0 }
			need[family.affixType] = need[family.affixType] + 1
			if family.shape == best.shape and not state.used[family.group] and not (multimod and state.used[multimod.group])
				and state.counts.Prefix + need.Prefix <= limit and state.counts.Suffix + need.Suffix <= limit then
				local index, value = tierOf(family, tonumber(query:match("%d+%.?%d*")), tier, roll)
				take(request, source, family, index, value, list)
				if multimod then
					take(MULTIMOD, "crafted", multimod, 1, 0, nil)
					state.picks[#state.picks].added = "for the second bench craft"
				end
				state.crafted = state.crafted + (CRAFTED[source] and 1 or 0)
				state.essence = state.essence + (source == "essence" and 1 or 0)
				return nil
			end
		end
		local reason = state.used[best.group]
			and string.format("'%s' is in group %s, already used by '%s'", shown(best.shape), best.group, state.used[best.group])
			or string.format("no free %s left for '%s' (limit %d%s)", U.lower(best.affixType), shown(best.shape), limit,
				multimod and ", and a second bench craft also needs a suffix for '" .. MULTIMOD .. "'" or "")
		return reason, others(list, best.shape)
	end
end

local function itemText(item, base, args, state, level, roll)
	local magic = U.lower(args.rarity or "") == "magic"
	local text = { magic and "Rarity: Magic" or "Rarity: Rare" }
	if args.name or not magic then
		text[#text + 1] = args.name or "New Item"
	end
	text[#text + 1] = item.baseName
	for _, info in ipairs(itemLib.influenceInfo.all) do
		if item[info.key] then
			text[#text + 1] = info.display .. " Item"
		end
	end
	text[#text + 1] = "Item Level: " .. level
	local quality = tonumber(args.quality) or ((base.armour or base.weapon or base.flask) and 20 or 0)
	if quality > 0 then
		text[#text + 1] = "Quality: " .. math.floor(quality)
	end
	local implicits = {}
	for _, line in ipairs(U.clusterLines(item)) do
		implicits[#implicits + 1] = "{enchant}" .. line
	end
	for _, line in ipairs(type(args.enchants) == "table" and args.enchants or {}) do
		implicits[#implicits + 1] = "{enchant}" .. tostring(line):gsub("^{enchant}", "")
	end
	for line in (base.implicit or ""):gmatch("[^\n]+") do
		implicits[#implicits + 1] = (line:find(RANGE) and string.format("{range:%g}", roll) or "") .. line
	end
	text[#text + 1] = "Implicits: " .. #implicits
	for _, line in ipairs(implicits) do
		text[#text + 1] = line
	end
	for _, affixType in ipairs({ "Prefix", "Suffix" }) do
		for _, pick in ipairs(state.picks) do
			if pick.affixType == affixType then
				for _, line in ipairs(pick.lines) do
					text[#text + 1] = (CRAFTED[pick.source] and "{crafted}" or "")
						.. (line:find(RANGE) and string.format("{range:%g}", pick.roll) or "") .. line
				end
			end
		end
	end
	return table.concat(text, "\n")
end

function M.items_craft_rare(args)
	if type(args.mods) ~= "table" or not args.mods[1] then
		U.fail("Provide 'mods': requests such as 'maximum Life', '+40% to Fire Resistance' or 'crafted: Cold Resistance'")
	end
	local rarity = U.lower(args.rarity or "rare")
	if rarity ~= "rare" and rarity ~= "magic" then
		U.fail("rarity must be rare or magic")
	end
	local item, base = U.sampleItem(args.base or "", args.influences)
	local cluster = item.clusterJewel and U.clusterSetup(item, args)
	if (base.type == "Flask" or base.type == "Tincture") and rarity ~= "magic" then
		U.fail("%s can be magic at most; pass rarity='magic'", item.baseName)
	end
	local level = math.max(1, math.floor(tonumber(args.itemLevel) or 84))
	local limit = rarity == "magic" and 1 or (base.type == "Jewel" or base.type == "Graft") and 2 or 3
	local state, place = chooser(item, args, limit, level, rarity == "magic")
	local wishes = {}
	for _, request in ipairs(args.mods) do
		local source, query = tostring(request):match("^%s*(%a+)%s*:%s*(.-)%s*$")
		source = U.lower(source or "natural")
		wishes[#wishes + 1] = { request = tostring(request), source = source, query = query or tostring(request) }
	end
	for pass = 1, 2 do
		for _, wish in ipairs(wishes) do
			if (CRAFTED[wish.source] or false) == (pass == 2) then
				local reason, alternatives = place(wish.request, wish.source, wish.query)
				if reason then
					table.insert(state.skipped, { request = wish.request, reason = reason, alternatives = alternatives })
				end
			end
		end
	end
	local result = { cluster = cluster, itemLevel = level, prefixes = state.counts.Prefix, suffixes = state.counts.Suffix, limit = limit,
		picks = state.picks, skipped = state.skipped[1] and state.skipped or nil,
		text = itemText(item, base, args, state, level, math.min(1, math.max(0, tonumber(args.roll) or 0.5))) }
	for _, pick in ipairs(state.picks) do
		pick.lines = nil
	end
	if args.sockets or args.eldritch or args.corruptedImplicits then
		local authored = U.makeItem(result.text)
		result.applied = U.applyItemOptions(authored, { sockets = args.sockets, eldritch = args.eldritch,
			corruptedImplicits = args.corruptedImplicits, roll = args.roll })
		result.text = authored:BuildRaw()
	end
	if args.equip or U.lower(args.slot) == "auto-socket" then
		local equipped = POBMCP.handlers.items_equip({ text = result.text, slot = args.slot })
		for key, value in pairs(result) do
			equipped[key] = value
		end
		return equipped
	end
	result.craftCheck = U.craftCheck(new("Item"):Item(result.text))
	return result
end

-- WHY: ranking starts from the equipped rare (or a blank base) so each gain is what one more mod adds to that item.
local function startingItem(args, slot, level)
	local equipped = slot.selItemId ~= 0 and U.build().itemsTab.items[slot.selItemId] or nil
	if not args.base and equipped and equipped.rarity ~= "RARE" and equipped.rarity ~= "MAGIC" then
		U.fail("%s in '%s' is %s; pass 'base' to rank mods for a rare", U.clean(equipped.name), slot.slotName, U.lower(equipped.rarity))
	end
	if args.base or not equipped then
		if not args.base then
			U.fail("Nothing equipped in '%s'; pass 'base'", slot.slotName)
		end
		local item, base = U.sampleItem(args.base, args.influences)
		local rarity = (base.type == "Flask" or base.type == "Tincture") and "magic" or nil
		return U.makeItem(itemText(item, base, { name = "Candidate", rarity = rarity }, { picks = {} }, level, 0.5))
	end
	return U.makeItem(equipped:BuildRaw())
end

function M.items_rank_mods(args)
	local slot = U.slotFor(args.slot or "")
	local current = startingItem(args, slot, math.floor(tonumber(args.itemLevel) or 84))
	if current.clusterJewel then
		U.fail("A cluster jewel's mods only count through the passives it adds; socket it and rank those with rank_passives")
	end
	local level = math.floor(tonumber(args.itemLevel) or current.itemLevel or 84)
	local source = args.source or "natural"
	if not SOURCES[source] then
		U.fail("source must be natural, crafted, essence, veiled or beastcraft")
	end
	U.pickSlot(current, slot.slotName)
	local statTable = U.powerStat(args.stat or "CombinedDPS")
	local calcFunc, useFull = U.powerCalculator(), statTable.stat == "FullDPS"
	-- WHY: an inactive flask's replacement is not in env.flasks, so every flask mod would score zero unless toggled on.
	local toggle = not slot.active and (slot.slotName:match("^Flask") and "toggleFlask" or current.type == "Tincture" and "toggleTincture")
	local function evaluate(item)
		local override = { repSlotName = slot.slotName, repItem = item }
		if toggle then
			override[toggle] = item
		end
		return U.powerOf(calcFunc(override, useFull), statTable)
	end
	local base = evaluate(current)
	local check = U.craftCheck(current) or {}
	local taken, counts, limits = {}, { Prefix = check.prefixes or 0, Suffix = check.suffixes or 0 }, check.limits or {}
	for _, affix in ipairs(check.affixes or {}) do
		taken[affix.group] = true
	end
	local roll = math.min(1, math.max(0, tonumber(args.roll) or 0.5))
	local deadline, results, truncated = os.clock() + (tonumber(args.timeLimitSeconds) or 45), {}, nil
	for _, family in ipairs(families(current, source, "", level)) do
		if os.clock() > deadline then
			truncated = true
			break
		end
		if not taken[family.group] then
			local candidate = U.makeItem(current:BuildRaw())
			for _, line in ipairs(family.tiers[1].mod) do
				table.insert(candidate.explicitModLines, { line = line, range = roll })
			end
			candidate:BuildAndParseRaw()
			local gain = evaluate(candidate) - base
			table.insert(results, { request = (source ~= "natural" and source .. ": " or "") .. shown(family.shape),
				mod = shown(table.concat(family.tiers[1].mod, "\n")), group = family.group, affixType = family.affixType,
				gain = U.round(gain, 3), gainPercent = base ~= 0 and U.round(gain / math.abs(base) * 100, 3) or nil,
				fits = counts[family.affixType] < (limits[U.lower(family.affixType) .. "es"] or 3) })
		end
	end
	table.sort(results, function(a, b)
		return a.gain > b.gain
	end)
	return { stat = statTable.stat, slot = slot.slotName, base = current.baseName, itemLevel = level, baseValue = U.round(base, 3),
		prefixes = counts.Prefix, suffixes = counts.Suffix, limits = check.limits, evaluated = #results, truncated = truncated,
		results = U.limit(results, args.limit or 20),
		note = "gain = the stat change from adding the mod's best tier at the item level (rolled at 'roll') to this item; "
			.. "fits = a prefix/suffix of that kind is still free. Pass the chosen 'request' strings to craft_rare." }
end

return M
