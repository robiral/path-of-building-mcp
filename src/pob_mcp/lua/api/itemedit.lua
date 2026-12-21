-- In-place item editing: anoint, quality, sockets, Eldritch and corruption implicits, a bench craft, Foulborn
-- mutations, timeless seeds and line removal on an item the build already holds.
local U = POBMCP.util
local M = {}

local CHANGES = { "anoint", "quality", "sockets", "eldritch", "craftedMod", "corruptedImplicits", "foulborn", "seed" }

local function target(args)
	local tab = U.build().itemsTab
	if args.id then
		local item = tab.items[tonumber(args.id)]
		return item or U.fail("No item with id %s", tostring(args.id)), nil
	end
	local slot = U.slotFor(args.slot or "")
	local item = tab.items[slot.selItemId or 0]
	if not item then
		U.fail("Nothing equipped in '%s'", slot.slotName)
	end
	return item, slot
end

local function removeLines(item, requests)
	local removed = {}
	for _, query in ipairs(type(requests) == "table" and requests or { requests }) do
		local hit
		for _, list in ipairs({ item.enchantModLines, item.implicitModLines, item.explicitModLines }) do
			for i = #list, 1, -1 do
				if U.matches(list[i].line, query) then
					hit = U.clean(table.remove(list, i).line)
					removed[#removed + 1] = hit
				end
			end
		end
		if not hit then
			U.fail("No line of %s matches '%s'", U.clean(item.name), tostring(query))
		end
	end
	item:BuildAndParseRaw()
	return removed
end

-- WHY: the bench keeps one crafted mod (more with 'Can have up to 3 Crafted Modifiers'); the shortest matching craft wins.
local function addCraft(item, query)
	local crafted, multimod = 0, false
	for _, modLine in ipairs(item.explicitModLines) do
		crafted = crafted + (modLine.crafted and 1 or 0)
		multimod = multimod or modLine.line:find("Can have up to 3 Crafted Modifiers", 1, true) ~= nil
	end
	if crafted >= (multimod and 3 or 1) then
		U.fail("%s already has a crafted modifier; remove it with remove_lines first", U.clean(item.name))
	end
	local best
	for _, mod in pairs(data.masterMods) do
		local text = table.concat(mod, " / ")
		if mod.types and mod.types[item.base.type] and U.matches(text, query) and (not best or #text < #table.concat(best, " / ")) then
			best = mod
		end
	end
	if not best then
		U.fail("No bench craft for %s matches '%s'", item.base.type, tostring(query))
	end
	for _, line in ipairs(best) do
		table.insert(item.explicitModLines, { line = line, crafted = true, modTags = best.modTags, range = 0.5 })
	end
	item:BuildAndParseRaw()
	return table.concat(best, " / ")
end

function M.items_modify(args)
	local item, slot = target(args)
	local requested = {}
	for _, key in ipairs(CHANGES) do
		if args[key] ~= nil then
			requested[#requested + 1] = key
		end
	end
	if not requested[1] and not args.removeLines then
		U.fail("Pass at least one change: %s or remove_lines", table.concat(CHANGES, ", "))
	end
	if (item.corrupted or item.mirrored) and requested[1] then
		U.fail("%s is %s; only remove_lines can change it", U.clean(item.name), item.mirrored and "mirrored" or "corrupted")
	end
	return U.mutate("modify item", function()
		local tab = U.build().itemsTab
		local clone = U.makeItem(item:BuildRaw())
		local result = { slot = slot and slot.slotName or nil }
		if args.removeLines then
			result.removed = removeLines(clone, args.removeLines)
		end
		if args.quality then
			clone.quality = math.max(0, math.min(30, math.floor(tonumber(args.quality) or 0)))
			clone:BuildAndParseRaw()
		end
		if args.craftedMod then
			result.craftedMod = addCraft(clone, args.craftedMod)
		end
		result.applied = U.applyItemOptions(clone, { anoint = args.anoint, sockets = args.sockets, eldritch = args.eldritch,
			corruptedImplicits = args.corruptedImplicits, foulborn = args.foulborn, seed = args.seed, roll = args.roll })
		clone.id = item.id
		tab.items[item.id] = clone
		tab:PopulateSlots()
		tab:AddUndoState()
		if clone.clusterJewel or item.clusterJewel or clone.baseName == "Timeless Jewel" then
			U.build().spec:BuildClusterJewelGraphs()
		end
		result.modified = U.itemSummary(clone, true)
		result.craftCheck = U.craftCheck(clone)
		return result
	end)
end

return M
