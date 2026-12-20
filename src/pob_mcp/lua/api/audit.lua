-- What a build still lacks before it is finished: PoB's warnings (attributes, reservation, gems beyond an item's sockets),
-- uncapped resistances, unspent or overspent points, empty or impossible gear, free sockets in the main skill's item,
-- empty jewel sockets and lines PoB ignores; auditbuild.lua and auditdefence.lua add the setup and defence checks.
local U = POBMCP.util
local M = {}

local GEAR = { "Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt" }
local FLASKS = { "Flask 1", "Flask 2", "Flask 3", "Flask 4", "Flask 5" }
local ATTRIBUTES = { Strength = "Str", Dexterity = "Dex", Intelligence = "Int", Omniscience = "Omni" }
local RESERVED = "disable an aura with update_skill_group(index, enabled=false) or add reservation efficiency (search_passives('reservation efficiency'))"
local HINTS = {
	{ "^You do not meet the (%a+) requirement", function(attribute)
		local stat = ATTRIBUTES[attribute]
		return string.format("rank_passives(stat='%s') or rank_item_mods(slot, stat='%s') then craft_rare; a base or gem with a lower requirement also works", stat, stat)
	end },
	{ "missing an anoint", "craft_rare(base, mods, enchants=['Allocates <notable>'], equip=true); search_anoints lists the notables" },
	{ "too many gems in your", "an item holds only its sockets (up to 6 on body armours and two-handers, 4 on helmets, gloves and boots, 3 on one-handers and shields): write a longer 'Sockets:' line or move gems with update_skill_group(index, slot=...)" },
	{ "^You do not have enough Unreserved", RESERVED },
	{ "^Your unreserved %a+ is", RESERVED },
	{ "^You do not have enough Accuracy", "rank_passives(stat='Accuracy') or rank_item_mods(slot, stat='Accuracy')" },
	{ "^You do not have enough","raise the pool (rank_passives(stat='Mana') or stat='Life') or lower the cost with fewer or cheaper supports" },
	{ "^Main skill disabled", "set_main_skill to a usable skill, or equip a weapon the skill accepts" },
}

local auditBuild = dofile(POBMCP_API_DIR .. "/auditbuild.lua")
local auditDefence = dofile(POBMCP_API_DIR .. "/auditdefence.lua")

local function modelStatus(model)
	if not model then
		return "no model"
	elseif model.outsideCalc then
		return "outside PoB's calculations"
	elseif model.config or model.customMod then
		return "a set_config/custom_mods model exists"
	end
	return "no model"
end

-- Unparsed lines on allocated ascendancy and Bloodline nodes, each named, apart from data_coverage's other counts.
local function ascendancyLines()
	local out = {}
	for _, node in pairs(U.build().spec.allocNodes) do
		if node.ascendancyName and node.sd and node.type ~= "ClassStart" and node.type ~= "AscendClassStart" then
			for _, entry in ipairs(U.nodeUnsupported(node)) do
				local model = U.modelHints(entry.line, nil, entry.previous, entry.following)
				out[#out + 1] = { name = U.clean(node.dn) .. " (" .. tostring(U.ascendancyName(node)) .. ")", line = entry.line,
					model = modelStatus(model), query = U.clean(node.dn) }
			end
		end
	end
	table.sort(out, function(a, b) return a.name .. a.line < b.name .. b.line end)
	return out
end

local function hint(warning)
	for _, entry in ipairs(HINTS) do
		local found = warning:match(entry[1])
		if found then
			return type(entry[2]) == "function" and entry[2](found) or entry[2]
		end
	end
	return "PoB's own warning"
end

local function equipped(slotName)
	local tab = U.build().itemsTab
	local slot = tab.slots[slotName]
	return slot and slot.selItemId ~= 0 and tab.items[slot.selItemId] or nil
end

local function resistances(add)
	local output, modDB = U.output(), U.env().player.modDB
	for _, elem in ipairs({ "Fire", "Cold", "Lightning", "Chaos" }) do
		-- INVARIANT: the cap is worked out as CalcDefence does, since PoB keeps only the capped and uncapped totals.
		local base = elem == "Chaos" and modDB:Sum("BASE", nil, "ChaosResistMax")
			or modDB:Sum("BASE", nil, elem .. "ResistMax", "ElementalResistMax")
		local max = modDB:Override(nil, elem .. "ResistMax") or math.min(data.misc.MaxResistCap, base)
		local total = output[elem .. "ResistTotal"] or 0
		if total < max and (elem ~= "Chaos" or total < 0) then
			add(elem == "Chaos" and "consider" or "fix", "resistances",
				string.format("%s resistance is %d%% (cap %d%%, %d short)", elem, total, max, max - total),
				"rank_item_mods(slot, stat='TotalEHP') on a slot with a free suffix, then craft_rare")
		end
	end
end

local function points(add)
	local info = POBMCP.handlers.build_info()
	for _, kind in ipairs({ { "passivePoints", "passive", "allocate_passives (rank_passives finds the best)" },
		{ "ascendancyPoints", "ascendancy", "search_passives(ascendancy=...) then allocate_passives" } }) do
		local used, available = info[kind[1]].used, info[kind[1]].availableAtLevel
		if used < available then
			add("fix", "passives", string.format("%d of %d %s points are unspent", available - used, available, kind[2]), kind[3])
		elseif used > available then
			add("fix", "passives", string.format("%d %s points used; a level %d character has %d", used, kind[2], info.level, available),
				"deallocate_passives (rank_passives mode='remove' finds the weakest) or raise the level")
		end
	end
end

local function gear(add)
	local weapon = equipped("Weapon 1")
	local info = weapon and data.weaponTypeInfo[weapon.base.type]
	for _, slotName in ipairs(GEAR) do
		local item = equipped(slotName)
		local offHand = slotName == "Weapon 2" and weapon and weapon.base.type ~= "Bow" and not (info and info.oneHand)
		if not item and not offHand then
			add(slotName == "Weapon 2" and "consider" or "fix", "items", slotName .. " is empty",
				"craft_rare(base, mods, equip=true) or equip_unique")
		end
	end
	local empty = {}
	for _, slotName in ipairs(FLASKS) do
		if not equipped(slotName) then
			empty[#empty + 1] = slotName
		end
	end
	if empty[1] then
		add("consider", "items", table.concat(empty, ", ") .. (empty[2] and " are" or " is") .. " empty",
			"craft_rare(base='Quicksilver Flask', mods=[...], rarity='magic', equip=true) or equip_unique")
	end
	local tab, spec = U.build().itemsTab, U.build().spec
	for _, slot in ipairs(tab.orderedSlots) do
		local item = slot.selItemId ~= 0 and tab.items[slot.selItemId] or nil
		local check = item and U.craftCheck(item)
		if check and check.legal == false then
			add("fix", "items", string.format("%s: '%s' could not exist: %s", slot.slotName, U.clean(item.name),
				table.concat(check.issues or {}, "; ")), "rewrite it with craft_rare")
		end
		if slot.nodeId and spec.allocNodes[slot.nodeId] and not item then
			add("consider", "jewels", slot.slotName .. " is allocated but empty", "equip a jewel there or free the point")
		end
	end
end

local function sockets(add)
	local build = U.build()
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	local used, total = U.socketUse(group and group.slot)
	if used and used < total then
		add("consider", "skills", string.format("%s has %d free socket%s for the main skill's supports", group.slot, total - used,
			total - used == 1 and "" or "s"), "rank_supports() ranks what to add; update_skill_group(index, gems=[...]) adds it")
	end
end

function M.build_audit()
	local found = { fix = {}, consider = {} }
	local function add(kind, area, issue, how)
		table.insert(found[kind], { area = area, issue = issue, how = how })
	end
	for _, warning in ipairs(U.warnings()) do
		add("fix", "warnings", warning, hint(warning))
	end
	if not U.build().skillsTab.socketGroupList[1] then
		add("fix", "skills", "the build has no skills", "add_skill_group(gems, set_main=true)")
	end
	sockets(add)
	resistances(add)
	points(add)
	gear(add)
	local coverage = POBMCP.handlers.data_coverage({ scope = "build", limit = 1 })
	local ignored = 0
	for kind, count in pairs(coverage.counts or {}) do
		ignored = ignored + (kind == "ascendancy" and 0 or count.unsupported)
	end
	for _, check in ipairs({ auditBuild, auditDefence }) do
		local ok, err = pcall(check, add, { ascendancy = ascendancyLines() })
		if not ok then
			add("consider", "audit", "an audit check failed: " .. U.clean(type(err) == "table" and err.message or tostring(err)),
				"report it; the other findings stand")
		end
	end
	if ignored > 0 then
		add("consider", "coverage", string.format("%d stat line%s on the build %s not calculated by PoB", ignored,
			ignored == 1 and "" or "s", ignored == 1 and "is" or "are"), "unsupported_mechanics(scope='build') shows each with a model or estimate")
	end
	return { finished = not found.fix[1], fix = found.fix, consider = found.consider }
end

return M
