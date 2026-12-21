-- 3.30 Viscera: search PoB's Viscera database and equip one in a Wickerman slot.
local U = POBMCP.util
local M = {}

local SLOTS = { viscera_head = "Head", viscera_body = "Body", viscera_arm = "Arm", viscera_leg = "Leg" }

local function visceraList()
	local db = U.main().visceraDB
	if not db or db.loading then
		U.fail("Path of Building has not finished loading its Viscera database; try again")
	end
	return db.list
end

local function slotOf(item)
	for tag, slot in pairs(SLOTS) do
		if item.base.tags[tag] then
			return slot
		end
	end
end

local function tierOf(name)
	return name:find("^Lesser ") and "lesser" or name:find("^Greater ") and "greater" or "normal"
end

local function lines(item)
	local out = {}
	for _, list in ipairs({ item.implicitModLines, item.explicitModLines }) do
		for _, modLine in ipairs(list) do
			out[#out + 1] = U.clean(modLine.line)
		end
	end
	return out
end

local function entry(name, item)
	return { name = name, base = item.baseName, slot = slotOf(item), tier = tierOf(name), lines = lines(item) }
end

function M.viscera_search(args)
	local slot, tier = args.slot and U.lower(args.slot), args.tier and U.lower(args.tier)
	if tier and tier ~= "lesser" and tier ~= "normal" and tier ~= "greater" then
		U.fail("tier must be lesser, normal or greater")
	end
	local results = {}
	for name, item in pairs(visceraList()) do
		local found = entry(name, item)
		local text = name .. " " .. item.baseName .. " " .. table.concat(found.lines, " ")
		if U.matches(text, args.query) and (not slot or U.lower(found.slot) == slot) and (not tier or found.tier == tier) then
			table.insert(results, found)
		end
	end
	table.sort(results, function(a, b)
		return a.name < b.name
	end)
	local limited, truncated = U.limit(results, args.limit or 30)
	return { count = #results, truncated = truncated, viscera = limited }
end

local function findViscera(name)
	local list, wanted, close = visceraList(), U.lower(name), {}
	for key, item in pairs(list) do
		if U.lower(key) == wanted then
			return key, item
		elseif U.matches(key .. " " .. item.baseName, name) then
			close[#close + 1] = key
		end
	end
	table.sort(close)
	if #close == 1 then
		return close[1], list[close[1]]
	end
	U.fail("Viscera '%s' %s", tostring(name), close[1] and ("is ambiguous: " .. table.concat(U.limit(close, 12), ", ")) or "not found; use search_viscera")
end

function M.viscera_equip(args)
	local version = U.build().spec.treeVersion
	if not tostring(version):find("3_30") then
		U.fail("Viscera go in Wickerman slots, which exist only on the 3.30 passive tree (this build uses %s)",
			(treeVersions[version] or {}).display or tostring(version))
	end
	local name, template = findViscera(args.name or "")
	local roll = math.min(1, math.max(0, tonumber(args.roll) or 0.5))
	return U.mutate("equip viscera", function()
		local item = new("Item"):Item(template:BuildRaw())
		for _, list in ipairs({ item.implicitModLines, item.explicitModLines }) do
			for _, modLine in ipairs(list) do
				modLine.range = roll
			end
		end
		item:BuildAndParseRaw()
		local slot, previous = U.equipItem(item, args.slot or slotOf(item))
		return { equipped = U.itemSummary(item, true), viscera = name, slot = slot.slotName,
			replaced = previous and U.clean(previous.name) or nil }
	end)
end

return M
