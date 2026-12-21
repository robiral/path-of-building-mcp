-- Whether a rare or magic item's explicit lines can exist together: each line is matched to a prefix or suffix its base
-- can roll (natural, essence, veiled) or have crafted, within the item level's tiers and the affix limits.
local U = POBMCP.util
local M = {}

local RANGE = "%((%d+%.?%d*)%-(%d+%.?%d*)%)"
local NUMBER = "%d+%.?%d*"
-- WHY: a hybrid mod missing its other line costs more than leaving the line unmatched, so the reported problem is the
-- line itself; ranges and limits cost less, so the closest legal reading wins.
local UNCOVERED, HALF, OUTSIDE, OVER = 100, 150, 10, 10
--- Search steps before the legality check settles for the best reading found so far.
U.craftSearchSteps = 50000

local function shapeOf(text)
	return (text:gsub(RANGE, "#"):gsub(NUMBER, "#"))
end
U.modShape = shapeOf

local function rangesOf(text)
	local ranges, at = {}, 1
	while true do
		local s, e, lo, hi = text:find(RANGE, at)
		local ns, ne = text:find(NUMBER, at)
		if not ns then
			return ranges
		end
		if s and s <= ns then
			lo, hi = tonumber(lo), tonumber(hi)
			table.insert(ranges, { math.min(lo, hi), math.max(lo, hi) })
			at = e + 1
		else
			local value = tonumber(text:sub(ns, ne))
			table.insert(ranges, { value, value })
			at = ne + 1
		end
	end
end

local function addFamily(families, wanted, mod, source, crafted)
	local shapes, any = {}, false
	for _, line in ipairs(mod) do
		local shape = shapeOf(line)
		shapes[#shapes + 1] = shape
		any = any or wanted[crafted][shape]
	end
	if not any then
		return
	end
	local key = (crafted and "crafted " or "") .. mod.group
	local family = families[key]
	if not family then
		family = { key = key, group = mod.group, affixType = mod.type, crafted = crafted, shapes = {}, order = {}, sources = {} }
		families[key] = family
	end
	family.sources[source] = true
	for index, line in ipairs(mod) do
		local ranges, slot = rangesOf(line), family.shapes[shapes[index]]
		if not slot then
			family.shapes[shapes[index]] = ranges
			table.insert(family.order, { shape = shapes[index], text = line })
		else
			for k, range in ipairs(ranges) do
				if slot[k] then
					slot[k][1], slot[k][2] = math.min(slot[k][1], range[1]), math.max(slot[k][2], range[2])
				end
			end
		end
	end
end

local function families(item, wanted)
	local out, level = {}, item.itemLevel or 100
	for _, mod in pairs(item.affixes or {}) do
		if (mod.type == "Prefix" or mod.type == "Suffix") and (mod.level or 0) <= level and item:GetModSpawnWeight(mod) > 0 then
			addFamily(out, wanted, mod, "natural", false)
		end
	end
	for _, essence in pairs(data.essences) do
		local mod = essence.mods and data.itemMods.Item[essence.mods[item.base.type] or ""]
		if mod then
			addFamily(out, wanted, mod, "essence", false)
		end
	end
	for _, mod in pairs(data.veiledMods) do
		if item:GetModSpawnWeight(mod) > 0 then
			addFamily(out, wanted, mod, "veiled", false)
		end
	end
	for _, mod in pairs(data.masterMods) do
		if mod.types and mod.types[item.base.type] and mod.group then
			addFamily(out, wanted, mod, "crafted", true)
		end
	end
	-- WHY: Bestiary crafts carry zero spawn weight on purpose; the bench applies them whatever the base's tags, as rare.lua does.
	for _, mod in pairs(data.beastCraft) do
		if mod.group then
			addFamily(out, wanted, mod, "beastcraft", true)
		end
	end
	return out
end

-- WHY: the game shows one line per stat, summing every mod that carries it, so repeated lines are read as one.
local function explicitLines(item)
	local lines, byShape, extra = {}, {}, { Prefix = 0, Suffix = 0 }
	for _, modLine in ipairs(item.explicitModLines or {}) do
		if item:CheckModLineVariant(modLine) and not modLine.custom and not modLine.mutated then
			local text = modLine.line
			if modLine.range or modLine.corruptedRange then
				text = itemLib.applyRange(text, modLine.range or main.defaultItemAffixQuality, modLine.valueScalar,
					modLine.corruptedRange)
			end
			text = U.clean(text)
			local sign, count, kind = text:match("^([%+%-])(%d+) (%a+) Modifiers? allowed$")
			if kind and extra[kind] then
				extra[kind] = extra[kind] + (sign == "-" and -1 or 1) * tonumber(count)
			end
			local crafted, shape, values = modLine.crafted or false, shapeOf(text), {}
			for _, range in ipairs(rangesOf(text)) do
				values[#values + 1] = range[1]
			end
			local key = tostring(crafted) .. shape
			local same = byShape[key]
			if same then
				same.text = same.text .. " + " .. text
				for k, value in ipairs(values) do
					same.values[k] = (same.values[k] or 0) + value
				end
			else
				byShape[key] = { text = text, shape = shape, values = values, crafted = crafted }
				table.insert(lines, byShape[key])
			end
		end
	end
	return lines, extra
end

local function limits(item, extra)
	local each = item.rarity == "MAGIC" and 1 or ((item.type == "Jewel" or item.type == "Graft") and 2 or 3)
	return { Prefix = each + extra.Prefix, Suffix = each + extra.Suffix }
end

-- INVARIANT: a line is covered by at most two chosen families, since the game merges at most a mod and a hybrid mod
-- carrying the same stat into one line.
local function search(lines, limit, craftLimit)
	local chosen, best = {}, nil
	local function unmatched(line)
		for _, family in ipairs(line.candidates) do
			for _, other in pairs(chosen) do
				if other.group == family.group then
					return string.format("'%s' would be a %s%s mod, but the item already has a %s mod", line.text,
						family.crafted and "crafted " or "", family.group, family.group)
				end
			end
		end
		if line.candidates[1] then
			return string.format("'%s' only comes with the hybrid %s mod, whose other line is missing", line.text,
				line.candidates[1].group)
		end
		return string.format("'%s' is not a %s this base can have", line.text,
			line.crafted and "bench craft" or "prefix or suffix (natural, essence or veiled)")
	end
	local function covering(line)
		local list = {}
		for _, family in pairs(chosen) do
			if family.crafted == line.crafted and family.shapes[line.shape] then
				list[#list + 1] = family
			end
		end
		return list
	end
	local function evaluate()
		local cost, issues, counts, crafted = 0, {}, { Prefix = 0, Suffix = 0 }, 0
		for _, family in pairs(chosen) do
			counts[family.affixType] = (counts[family.affixType] or 0) + 1
			crafted = crafted + (family.crafted and 1 or 0)
			for _, part in ipairs(family.order) do
				local present = false
				for _, line in ipairs(lines) do
					present = present or (line.shape == part.shape and line.crafted == family.crafted)
				end
				if not present then
					cost = cost + HALF
					issues[#issues + 1] = string.format("the %s mod (%s) also needs the line '%s'", family.group,
						family.affixType, part.text)
				end
			end
		end
		for _, line in ipairs(lines) do
			local cover = covering(line)
			if #cover == 0 then
				cost = cost + UNCOVERED
				issues[#issues + 1] = unmatched(line)
			else
				local groups = {}
				for _, family in ipairs(cover) do
					groups[#groups + 1] = family.group
				end
				for k, value in ipairs(line.values) do
					local lo, hi = 0, 0
					for _, family in ipairs(cover) do
						local range = family.shapes[line.shape][k] or { 0, 0 }
						lo, hi = lo + range[1], hi + range[2]
					end
					if value < lo - 1e-6 or value > hi + 1e-6 then
						cost = cost + OUTSIDE
						issues[#issues + 1] = string.format("'%s' is outside the %s range %g-%g at this item level", line.text,
							table.concat(groups, " + "), lo, hi)
						break
					end
				end
			end
		end
		for kind, count in pairs(counts) do
			if count > (limit[kind] or 0) then
				cost = cost + OVER * (count - limit[kind])
				issues[#issues + 1] = string.format("needs %d %ses; this item can have %d", count, kind:lower(), limit[kind])
			end
		end
		if crafted > craftLimit then
			cost = cost + OVER
			issues[#issues + 1] = string.format("has %d crafted mods; only %d without 'Can have up to 3 Crafted Modifiers'",
				crafted, craftLimit)
		end
		if not best or cost < best.cost then
			local picked = {}
			for _, family in pairs(chosen) do
				picked[#picked + 1] = family
			end
			best = { cost = cost, issues = issues, families = picked, counts = counts }
		end
	end
	local skipped = 0
	local function bound()
		local cost, counts = skipped * UNCOVERED, { Prefix = 0, Suffix = 0 }
		for _, family in pairs(chosen) do
			counts[family.affixType] = (counts[family.affixType] or 0) + 1
		end
		for kind, count in pairs(counts) do
			cost = cost + OVER * math.max(0, count - (limit[kind] or 0))
		end
		return cost
	end
	local function free(family)
		for _, other in pairs(chosen) do
			if other.group == family.group then
				return false
			end
		end
		return true
	end
	local steps, truncated = 0, false
	local function visit(i)
		steps = steps + 1
		truncated = truncated or (steps > U.craftSearchSteps and best ~= nil)
		if truncated or (best and bound() >= best.cost) then
			return
		end
		local line = lines[i]
		if not line then
			return evaluate()
		end
		local cover = #covering(line)
		if cover > 0 then
			visit(i + 1)
		end
		for a = 1, cover < 2 and #line.candidates or 0 do
			local first = line.candidates[a]
			if free(first) then
				chosen[first.key] = first
				visit(i + 1)
				for b = a + 1, cover == 0 and #line.candidates or 0 do
					local second = line.candidates[b]
					if free(second) then
						chosen[second.key] = second
						visit(i + 1)
						chosen[second.key] = nil
					end
				end
				chosen[first.key] = nil
			end
		end
		if cover == 0 then
			skipped = skipped + 1
			visit(i + 1)
			skipped = skipped - 1
		end
	end
	visit(1)
	return best, truncated
end

local function check(item)
	if not item or not item.base or not item.affixes or (item.rarity ~= "RARE" and item.rarity ~= "MAGIC") or item.clusterJewel then
		return nil
	end
	local lines, extra = explicitLines(item)
	local wanted = { [true] = {}, [false] = {} }
	for _, line in ipairs(lines) do
		wanted[line.crafted][line.shape] = true
	end
	local all = families(item, wanted)
	local multimod = false
	for _, line in ipairs(lines) do
		line.candidates = {}
		multimod = multimod or line.text == "Can have up to 3 Crafted Modifiers"
		for _, family in pairs(all) do
			if family.crafted == line.crafted and family.shapes[line.shape] then
				table.insert(line.candidates, family)
			end
		end
		table.sort(line.candidates, function(a, b) return a.key < b.key end)
	end
	local limit = limits(item, extra)
	local best, truncated = search(lines, limit, multimod and 3 or 1)
	local affixes = {}
	for _, family in ipairs(best.families) do
		local sources = {}
		for source in pairs(family.sources) do
			sources[#sources + 1] = source
		end
		table.sort(sources)
		affixes[#affixes + 1] = { group = family.group, affixType = family.affixType, sources = sources }
	end
	table.sort(affixes, function(a, b) return a.affixType .. a.group < b.affixType .. b.group end)
	return {
		legal = best.cost == 0, prefixes = best.counts.Prefix, suffixes = best.counts.Suffix,
		limits = { prefixes = limit.Prefix, suffixes = limit.Suffix }, itemLevel = item.itemLevel, affixes = affixes,
		issues = best.issues[1] and best.issues or nil, truncated = truncated or nil,
		note = not item.itemLevel and "no 'Item Level:' line, so every tier counts; add one to check tiers" or nil,
	}
end

--- Whether a rare or magic item's explicit lines fit the mods its base can have, or nil for other items.
function U.craftCheck(item)
	local ok, result = pcall(check, item)
	-- SAFETY: equipping never fails because of the check; a failure is reported in its place.
	return ok and result or (not ok and { error = tostring(result) }) or nil
end

return M
