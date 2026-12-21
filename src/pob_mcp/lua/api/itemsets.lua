-- Item sets beside the player's gear: minion item sets (Animate Guardian and other minions that wear items) and the
-- weapon swap.
local U = POBMCP.util
local M = {}

local function itemsTab()
	return U.build().itemsTab
end

-- INVARIANT: matches the name Build:SyncLoadouts gives a tree, which a paired item set must carry once a second
-- item set exists.
local function loadoutTitle(spec)
	local title = spec.title or "Default"
	if not title:find("{", 1, true) and spec.treeVersion ~= latestTreeVersion then
		title = "[" .. treeVersions[spec.treeVersion].display .. "] " .. title
	end
	return title
end

-- WHY: with one item set PoB pairs it with every tree (Build.lua 'oneItem'); a second set unpairs it, so the player's
-- set takes its tree's name first, or is cloned once per tree when several trees used it.
local function keepLoadouts(splitLoadouts)
	local tab, specs = itemsTab(), U.build().treeTab.specList
	if #tab.itemSetOrderList ~= 1 then
		return nil
	end
	local player = tab.itemSets[tab.itemSetOrderList[1]]
	if #specs > 1 and not splitLoadouts then
		U.fail("The build has %d passive trees sharing one item set; a second item set would break their loadouts. "
			.. "Pass split_loadouts=true to give each tree its own copy of the gear first.", #specs)
	end
	tab:RenameItemSet(player.id, loadoutTitle(specs[1]))
	local copies = {}
	for index = 2, #specs do
		local copy = tab:NewItemSet(nil, loadoutTitle(specs[index]))
		for slotName, state in pairs(player) do
			if type(state) == "table" and copy[slotName] then
				copy[slotName] = { selItemId = state.selItemId, active = state.active }
			end
		end
		copy.useSecondWeaponSet = player.useSecondWeaponSet
		copies[#copies + 1] = { id = copy.id, title = copy.title }
	end
	return { renamed = player.title, copies = copies[1] and copies or nil }
end

local function sourceItem(args)
	local tab = itemsTab()
	if args.id then
		local item = tab.items[tonumber(args.id)]
		if not item then
			U.fail("No item with id %s", tostring(args.id))
		end
		return item
	elseif args.unique then
		return U.makeItem(U.findUnique(args.unique).raw)
	elseif args.itemText then
		return U.makeItem(tostring(args.itemText):gsub("\r\n", "\n"))
	end
end

local function equipInSet(set, item, slotName)
	local tab = itemsTab()
	tab:AddItem(item, true)
	if not slotName then
		for _, slot in ipairs(tab.orderedSlots) do
			if not slot.nodeId and not slotName and tab:IsItemValidForSlot(item, slot.slotName, set) then
				slotName = (set[slot.slotName].selItemId or 0) == 0 and slot.slotName or nil
			end
		end
	else
		slotName = U.slotFor(slotName).slotName
	end
	if not slotName or not set[slotName] or not tab:IsItemValidForSlot(item, slotName, set) then
		U.fail("%s (%s) has no free valid slot%s in item set '%s'", U.clean(item.name), item.type, slotName and (" '" .. slotName .. "'") or "", set.title)
	end
	set[slotName].selItemId = item.id
	if set == tab.activeItemSet then
		tab.slots[slotName]:SetSelItemId(item.id)
	end
	return slotName
end

local function setSummary(id)
	local tab, items = itemsTab(), {}
	local set = tab.itemSets[id]
	for _, slot in ipairs(tab.orderedSlots) do
		local item = not slot.nodeId and set[slot.slotName] and tab.items[set[slot.slotName].selItemId or 0]
		if item then
			items[#items + 1] = { slot = slot.slotName, item = U.clean(item.name), id = item.id }
		end
	end
	local users = {}
	for index, group in ipairs(U.build().skillsTab.socketGroupList) do
		for _, gem in ipairs(group.gemList) do
			if gem.skillMinionItemSet == id then
				users[#users + 1] = string.format("#%d %s", index, gem.nameSpec)
			end
		end
	end
	return { id = id, title = set.title or "Default", active = id == tab.activeItemSetId, items = items, minionGems = users[1] and users or nil }
end

local function assign(args)
	local id = U.findItemSet(args.name)
	local list = U.build().skillsTab.socketGroupList
	local group = list[tonumber(args.group) or -1]
	if not group then
		U.fail("No skill group #%s (there are %d)", tostring(args.group), #list)
	end
	local assigned = {}
	for _, gem in ipairs(group.gemList) do
		local gemData = gem.gemData
		if gemData and (gemData.grantedEffect.minionHasItemSet or (gemData.secondaryGrantedEffect or {}).minionHasItemSet) then
			gem.skillMinionItemSet, gem.skillMinionItemSetCalcs = id, id
			assigned[#assigned + 1] = gem.nameSpec
		end
	end
	if not assigned[1] then
		U.fail("Group #%s has no gem whose minion wears an item set (e.g. Animate Guardian)", tostring(args.group))
	end
	return { assigned = assigned, itemSet = setSummary(id) }
end

function M.items_minion_set(args)
	local tab, action = itemsTab(), U.lower(args.action or "list")
	if action == "list" then
		local sets = {}
		for _, id in ipairs(tab.itemSetOrderList) do
			sets[#sets + 1] = setSummary(id)
		end
		return { itemSets = sets }
	end
	return U.mutate("minion item set " .. action, function()
		if action == "create" then
			local name = tostring(args.name or ""):gsub("^%s+", ""):gsub("%s+$", "")
			if name == "" or name:find("[{}]") or name:match("^%d+$") then
				U.fail("Pass a name (not blank, all digits or containing braces) for the new item set")
			end
			for _, id in ipairs(tab.itemSetOrderList) do
				if U.lower(tab.itemSets[id].title or "Default") == U.lower(name) then
					U.fail("Item set '%s' already exists", name)
				end
			end
			local loadouts = keepLoadouts(args.splitLoadouts)
			local set = tab:NewItemSet(nil, name)
			local item = sourceItem(args)
			local slot = item and equipInSet(set, item, args.slot)
			tab:PopulateSlots()
			tab:AddUndoState()
			local result = { created = setSummary(set.id), equippedSlot = slot, loadouts = loadouts }
			if args.group then
				result.assigned = assign({ name = set.id, group = args.group }).assigned
			end
			return result
		end
		local id = U.findItemSet(args.name)
		local set = tab.itemSets[id]
		if action == "equip" then
			local item = sourceItem(args) or U.fail("Pass item_text, unique or item_id to equip")
			local slot = equipInSet(set, item, args.slot)
			tab:PopulateSlots()
			tab:AddUndoState()
			return { equippedSlot = slot, itemSet = setSummary(id) }
		elseif action == "unequip" then
			local slotName = U.slotFor(args.slot or "").slotName
			if not set[slotName] or (set[slotName].selItemId or 0) == 0 then
				U.fail("Nothing equipped in '%s' of item set '%s'", slotName, set.title or "Default")
			end
			set[slotName].selItemId = 0
			if set == tab.activeItemSet then
				tab.slots[slotName]:SetSelItemId(0)
			end
			tab:PopulateSlots()
			tab:AddUndoState()
			return { unequipped = slotName, itemSet = setSummary(id) }
		elseif action == "assign" then
			return assign(args)
		end
		U.fail("Unknown action '%s' (list, create, equip, unequip or assign)", action)
	end)
end

function M.items_weapon_swap(args)
	local wanted = tonumber(args.set)
	if wanted ~= 1 and wanted ~= 2 then
		U.fail("set must be 1 or 2")
	end
	return U.mutate("weapon swap", function()
		local build, tab = U.build(), itemsTab()
		local second = wanted == 2
		if (tab.activeItemSet.useSecondWeaponSet or false) == second then
			return { weaponSet = wanted, changed = false }
		end
		tab.activeItemSet.useSecondWeaponSet = second
		tab:AddUndoState()
		build.buildFlag = true
		local list = build.skillsTab.socketGroupList
		local main = list[build.mainSocketGroup]
		if main and main.slot and tab.slots[main.slot] and tab.slots[main.slot].weaponSet == (second and 1 or 2) then
			for index, group in ipairs(list) do
				if group.slot and tab.slots[group.slot] and tab.slots[group.slot].weaponSet == wanted then
					build.mainSocketGroup = index
					break
				end
			end
		end
		return { weaponSet = wanted, changed = true, mainSocketGroup = build.mainSocketGroup }
	end)
end

return M
