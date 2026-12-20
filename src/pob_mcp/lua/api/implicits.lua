-- Item authoring shared by craft_rare, equip_unique and modify_item: Eldritch, corrupted and vestigial implicits,
-- anoints, sockets, Foulborn mutations and timeless jewel seeds, each applied to an item object then re-parsed.
local U = POBMCP.util
local M = {}

local RANGE = "%(%-?%d+%.?%d*%-%-?%d+%.?%d*%)"
local ELDRITCH_TYPES = { Helmet = true, ["Body Armour"] = true, Gloves = true, Boots = true }
local ELDRITCH = {
	exarch = { type = "Exarch", key = "cleansing", header = "Searing Exarch Item" },
	eater = { type = "Eater", key = "tangle", header = "Eater of Worlds Item" },
}
local BLOCKING_INFLUENCES = { "shaper", "elder", "adjudicator", "basilisk", "crusader", "eyrie" }
local SEED_WORDS = { "blood of", "leadership over", "service of", "glorify", "Commissioned", "Remembrancing" }

local function textOf(mod)
	return table.concat(mod, " / ")
end

local function modLines(mod, flags, roll)
	local out = {}
	for _, line in ipairs(mod) do
		local entry = { line = line, modTags = mod.modTags, range = line:find(RANGE) and roll or nil }
		for key, value in pairs(flags or {}) do
			entry[key] = value
		end
		out[#out + 1] = entry
	end
	return out
end

-- WHY: a request names words of a mod; the shortest wording carrying them wins, as craft_rare picks families.
local function choose(pool, query, what)
	local best
	for _, entry in ipairs(pool) do
		local text = textOf(entry.mod)
		if U.matches(text, query) and (not best or #text < #textOf(best.mod) or (#text == #textOf(best.mod) and entry.id < best.id)) then
			best = entry
		end
	end
	if best then
		return best
	end
	local options = {}
	for _, entry in ipairs(pool) do
		options[#options + 1] = textOf(entry.mod)
	end
	table.sort(options)
	U.fail("No %s matches '%s'. Options include: %s", what, tostring(query), table.concat(U.limit(options, 12), " | "))
end

local function parseRequest(request)
	local kind, tier, query = tostring(request):match("^%s*(%a+)%s*(%d*)%s*:%s*(.-)%s*$")
	kind = U.lower(kind)
	if not ELDRITCH[kind] or query == "" then
		U.fail("Eldritch request '%s' must look like 'exarch: attack speed' or 'eater 5: maximum life'", tostring(request))
	end
	return kind, tonumber(tier), query
end

--- Adds Searing Exarch and Eater of Worlds implicits ('exarch: words', 'eater 4: words'; the number is the grade, 6 best).
function U.applyEldritch(item, requests, roll)
	if not ELDRITCH_TYPES[item.base.type] or item.rarity == "UNIQUE" then
		U.fail("Eldritch implicits only roll on non-unique helmets, body armours, gloves and boots, not %s (%s)", item.baseName, U.lower(item.rarity))
	end
	for _, key in ipairs(BLOCKING_INFLUENCES) do
		if item[key] then
			U.fail("%s carries a Shaper, Elder or Conqueror influence, which Eldritch implicits replace", U.clean(item.name))
		end
	end
	local picks, done = {}, {}
	for _, request in ipairs(type(requests) == "table" and requests or { requests }) do
		local kind, tier, query = parseRequest(request)
		if done[kind] then
			U.fail("An item has one %s implicit", kind)
		end
		tier = tier or 6
		local pool = {}
		for id, mod in pairs(data.itemMods.Eldritch) do
			if mod.type == ELDRITCH[kind].type and tonumber(id:match("(%d+)$")) == tier and item:GetModSpawnWeight(mod) > 0 then
				pool[#pool + 1] = { id = id, mod = mod }
			end
		end
		local chosen = choose(pool, query, kind .. " implicit (grade " .. tier .. ") on " .. item.base.type)
		for i = #item.implicitModLines, 1, -1 do
			if item.implicitModLines[i][kind] then
				table.remove(item.implicitModLines, i)
			end
		end
		for _, line in ipairs(modLines(chosen.mod, { [kind] = true }, roll)) do
			table.insert(item.implicitModLines, line)
		end
		item[ELDRITCH[kind].key], done[kind] = true, true
		picks[#picks + 1] = { kind = kind, grade = tier, mod = textOf(chosen.mod) }
	end
	item:BuildAndParseRaw()
	return picks
end

local function corruptCap(item)
	local cap = item.corruptImplicitCount or 2
	for _, modLine in ipairs(item.implicitModLines) do
		for _, mod in ipairs(modLine.vestigial and modLine.modList or {}) do
			cap = cap - (mod.name == "CorruptImplicitCount" and 1 or 0)
		end
	end
	return cap
end

--- Replaces the base implicits with corruption implicits and marks the item corrupted.
function U.applyCorruptedImplicits(item, requests, roll)
	requests = type(requests) == "table" and requests or { requests }
	local cap = corruptCap(item)
	if #requests > cap then
		U.fail("%s takes at most %d corruption implicits", U.clean(item.name), cap)
	end
	local pool = {}
	for id, mod in pairs(item.affixes or {}) do
		if mod.type == "Corrupted" and item:GetModSpawnWeight(mod) > 0 then
			pool[#pool + 1] = { id = id, mod = mod }
		end
	end
	local kept, picks, groups = {}, {}, {}
	for _, modLine in ipairs(item.implicitModLines) do
		if modLine.vestigial then
			kept[#kept + 1] = modLine
		end
	end
	for _, request in ipairs(requests) do
		local chosen = choose(pool, request, "corruption implicit on " .. item.baseName)
		if groups[chosen.mod.group] then
			U.fail("'%s' and '%s' share a mod group", request, groups[chosen.mod.group])
		end
		groups[chosen.mod.group] = request
		for _, line in ipairs(modLines(chosen.mod, nil, roll)) do
			kept[#kept + 1] = line
		end
		picks[#picks + 1] = textOf(chosen.mod)
	end
	item.implicitModLines, item.corrupted = kept, true
	item:BuildAndParseRaw()
	return picks
end

--- Parses 'R-G-B B' socket text (R, G, B, W and A for abyssal; '-' links) within the base's socket limit.
function U.applySockets(item, text)
	local limit = item.base.socketLimit
	if not limit then
		U.fail("%s has no sockets", item.baseName)
	end
	local sockets, group = {}, 0
	local spec = tostring(text):upper():gsub("^%s+", ""):gsub("%s+$", "")
	for index = 1, #spec do
		local char = spec:sub(index, index)
		if char:match("[RGBWA]") then
			sockets[#sockets + 1] = { color = char, group = group }
		elseif char == " " then
			group = group + 1
		elseif char ~= "-" then
			U.fail("Socket text '%s' may only hold R, G, B, W, A, '-' links and spaces", tostring(text))
		end
	end
	if #sockets == 0 or #sockets > limit then
		U.fail("%s takes 1 to %d sockets; '%s' has %d", item.baseName, limit, tostring(text), #sockets)
	end
	item.sockets = sockets
	item:BuildAndParseRaw()
end

--- Anoints an item with a notable ('Allocates X'), replacing its first anoint.
function U.applyAnoint(item, name)
	if item.base.cannotBeAnointed or not (item.canBeAnointed or item.base.type == "Amulet") then
		U.fail("%s cannot be anointed", U.clean(item.name))
	end
	local found
	for _, node in pairs(U.build().spec.tree.nodes) do
		if node.type == "Notable" and U.lower(node.dn) == U.lower(name) and not node.ascendancyName then
			found = node
		end
	end
	if not found then
		U.fail("No notable named '%s' to anoint (search_anoints lists them)", tostring(name))
	end
	for i, modLine in ipairs(item.enchantModLines) do
		if modLine.line:find("^Allocates ") then
			table.remove(item.enchantModLines, i)
			break
		end
	end
	table.insert(item.enchantModLines, 1, { crafted = true, line = "Allocates " .. found.dn })
	item:BuildAndParseRaw()
	return found.dn
end

--- Mutates a unique's Foulborn lines: all of them for true, else the lines matching each request's words.
function U.applyFoulborn(item, requests)
	local pending = {}
	for _, modLine in ipairs(item.explicitModLines) do
		if modLine.modId and modLine.newModId and not modLine.mutated and item:CheckModLineVariant(modLine) then
			pending[#pending + 1] = { modId = modLine.modId, newModId = modLine.newModId, line = modLine.line }
		end
	end
	if not pending[1] then
		U.fail("%s has no Foulborn mutation left to apply", U.clean(item.name))
	end
	local chosen = {}
	for _, entry in ipairs(pending) do
		local wanted = requests == true
		for _, query in ipairs(type(requests) == "table" and requests or {}) do
			wanted = wanted or U.matches(entry.line, query)
		end
		if wanted and not chosen[entry.modId] then
			chosen[entry.modId] = true
			item:MutateMod(entry.modId, entry.newModId, true)
		end
	end
	if not next(chosen) then
		local lines = {}
		for _, entry in ipairs(pending) do
			lines[#lines + 1] = U.clean(entry.line)
		end
		U.fail("No Foulborn line matches; mutable lines: %s", table.concat(lines, " | "))
	end
	return U.sortedKeys(chosen)
end

--- Adds the unique's vestigial implicit matching the words.
function U.applyVestigial(item, query)
	if item.rarity ~= "UNIQUE" or not data.vestigialUniqueBaseTypes[item.base.type] then
		U.fail("Only unique helmets, body armours, gloves, boots and shields can be Vestigial")
	end
	local pool = {}
	for id, mod in pairs(data.itemMods.Vestigial) do
		if data.vestigialModMappings[id] == item.title then
			pool[#pool + 1] = { id = id, mod = mod }
		end
	end
	if not pool[1] then
		U.fail("%s has no vestigial implicit", item.title)
	end
	local chosen = choose(pool, query == true and "" or query, "vestigial implicit for " .. item.title)
	for _, line in ipairs(modLines(chosen.mod, { vestigial = true }, 0.5)) do
		table.insert(item.implicitModLines, line)
	end
	item:BuildAndParseRaw()
	return textOf(chosen.mod)
end

--- Sets a timeless jewel's seed within its range (Elegant Hubris seeds are multiples of 20).
function U.applySeed(item, seed)
	local kind = isValueInArray(data.timelessJewelTypes, item.title)
	seed = tonumber(seed)
	if not kind then
		U.fail("%s is not a timeless jewel", U.clean(item.name))
	end
	local scale = item.title == "Elegant Hubris" and 20 or 1
	local low, high = data.timelessJewelSeedMin[kind] * scale, data.timelessJewelSeedMax[kind] * scale
	if not seed or seed % scale ~= 0 or seed < low or seed > high or seed ~= math.floor(seed) then
		U.fail("%s seeds run from %d to %d%s", item.title, low, high, scale > 1 and " in steps of 20" or "")
	end
	local changed = false
	for _, modLine in ipairs(item.explicitModLines) do
		for _, word in ipairs(SEED_WORDS) do
			if modLine.line:find(word, 1, true) then
				local replaced, count = modLine.line:gsub(RANGE, tostring(seed), 1)
				if count == 0 then
					replaced, count = modLine.line:gsub("%d+", tostring(seed), 1)
				end
				modLine.line, modLine.range, changed = replaced, nil, changed or count > 0
			end
		end
	end
	if not changed then
		U.fail("%s has no seed line to set", U.clean(item.name))
	end
	item:BuildAndParseRaw()
	return seed
end

return M
