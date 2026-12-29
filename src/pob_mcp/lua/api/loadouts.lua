-- PoB Loadouts: named tree, item, skill and config sets switched, copied, renamed and deleted together.
local U = POBMCP.util
local M = {}

local LOADOUT_NOTE = "level, bandit and pantheon are shared by all loadouts"

local function setKinds(build)
	return {
		{ tab = build.itemsTab, sets = build.itemsTab.itemSets, order = build.itemsTab.itemSetOrderList, rename = "RenameItemSet" },
		{ tab = build.skillsTab, sets = build.skillsTab.skillSets, order = build.skillsTab.skillSetOrderList, rename = "RenameSkillSet" },
		{ tab = build.configTab, sets = build.configTab.configSets, order = build.configTab.configSetOrderList, rename = "RenameConfigSet" },
	}
end

local function loadoutNames(build)
	build:SyncLoadouts()
	local names = {}
	for _, entry in ipairs(build.controls.buildLoadouts.list) do
		if not entry:find("^%^7%^7") then
			table.insert(names, entry)
		end
	end
	return names
end

local function isActive(build, loadout)
	return loadout.specId == build.treeTab.activeSpec
		and loadout.itemSetId == build.itemsTab.activeItemSetId
		and loadout.skillSetId == build.skillsTab.activeSkillSetId
		and loadout.configSetId == build.configTab.activeConfigSetId
end

local function loadoutEntries(build)
	local out = {}
	for _, name in ipairs(loadoutNames(build)) do
		local loadout = build:GetLoadoutByName(name) or {}
		table.insert(out, {
			name = name,
			active = isActive(build, loadout),
			specId = loadout.specId,
			itemSetId = loadout.itemSetId,
			skillSetId = loadout.skillSetId,
			configSetId = loadout.configSetId,
		})
	end
	return out
end

local function activeLoadoutName(build)
	for _, entry in ipairs(loadoutEntries(build)) do
		if entry.active then
			return entry.name
		end
	end
	return nil
end

local function findLoadout(build, name, missing)
	local names = loadoutNames(build)
	local found
	for _, candidate in ipairs(names) do
		if candidate == name then
			found = candidate
			break
		end
	end
	for _, candidate in ipairs(found and {} or names) do
		if U.lower(candidate) == U.lower(name) then
			found = candidate
			break
		end
	end
	local loadout = found and build:GetLoadoutByName(found)
	if not (loadout and loadout.specId) then
		U.fail("%s '%s'. Loadouts: %s", missing or "No loadout named", tostring(name), names[1] and table.concat(names, ", ") or "none")
	end
	return found, loadout
end

local function validName(name)
	local clean = (tostring(name or ""):gsub("^%s+", ""):gsub("%s+$", ""))
	if clean == "" then
		U.fail("Loadout name is empty")
	elseif #clean > 60 then
		U.fail("Loadout name is longer than 60 characters")
	elseif clean:find("[{}]") then
		U.fail("Loadout names may not contain braces; PoB reserves {id} for linked sets")
	end
	return clean
end

local function checkUnused(build, name, except)
	local titles = loadoutNames(build)
	for _, title in ipairs(build.treeTab:GetSpecList()) do
		table.insert(titles, title)
	end
	for _, spec in ipairs(build.treeTab.specList) do
		table.insert(titles, spec.title or "Default")
	end
	for _, kind in ipairs(setKinds(build)) do
		for _, id in ipairs(kind.order) do
			table.insert(titles, kind.sets[id].title or "Default")
		end
	end
	for _, title in ipairs(titles) do
		if U.lower(title) == U.lower(name) and title ~= except then
			U.fail("'%s' is already the name of a loadout or of a passive tree, item, skill or config set", name)
		end
	end
end

-- WHY: PoB pairs a lone item, skill or config set with every tree; once a second set exists, a loadout only
-- keeps that set if the set carries the loadout's name.
local function pinSoleSets(build, name)
	if not name or name:find("{", 1, true) then
		return
	end
	for _, kind in ipairs(setKinds(build)) do
		local id = kind.order[1]
		if #kind.order == 1 and (kind.sets[id].title or "Default") ~= name then
			kind.tab[kind.rename](kind.tab, id, name)
		end
	end
end

local function activate(build, loadout)
	build.treeTab:SetActiveSpec(loadout.specId, true)
	build.itemsTab:SetActiveItemSet(loadout.itemSetId, true)
	build.skillsTab:SetActiveSkillSet(loadout.skillSetId, true)
	build.configTab:SetActiveConfigSet(loadout.configSetId, false, true)
	build:SyncLoadouts()
end

--- Item sets and passive trees, other than the active ones, that still equip an item.
function U.otherItemUsers(itemId)
	local build, users = U.build(), {}
	local tab = build.itemsTab
	for _, id in ipairs(tab.itemSetOrderList) do
		local set = tab.itemSets[id]
		for slotName, state in pairs(id ~= tab.activeItemSetId and set or {}) do
			if type(state) == "table" and state.selItemId == itemId then
				table.insert(users, { kind = "itemSet", id = id, title = set.title or "Default", slot = slotName })
			end
		end
	end
	for index, spec in ipairs(build.treeTab.specList) do
		for nodeId, id in pairs(index ~= build.treeTab.activeSpec and spec.jewels or {}) do
			if id == itemId then
				table.insert(users, { kind = "passiveTree", id = index, title = spec.title or "Default", socketNode = nodeId })
			end
		end
	end
	return users
end

function U.setItems(itemSet, spec)
	local tab, out, side = U.build().itemsTab, {}, {}
	for _, slot in ipairs(tab.orderedSlots) do
		local state = not slot.nodeId and itemSet[slot.slotName]
		local id = slot.nodeId and spec.allocNodes[slot.nodeId] and spec.jewels[slot.nodeId] or state and state.selItemId
		local item = id and tab.items[id]
		if item then
			local shown, secondary = U.setSlotShown(slot, itemSet, spec)
			if shown or secondary then
				local entry = U.itemSummary(item, true)
				entry.slot = slot.slotName
				table.insert(shown and out or side, entry)
			end
		end
	end
	return out, side[1] and side or nil
end

--- One loadout's items and skills, read without switching to it; the active loadout when no name is given.
function M.build_loadout_read(args)
	local build = U.build()
	local name, loadout
	if args.name == nil or args.name == "" then
		name = activeLoadoutName(build)
		if not name then
			U.fail("No loadout is active (the active tree, item, skill and config sets do not form one); pass a name")
		end
		loadout = build:GetLoadoutByName(name)
	else
		name, loadout = findLoadout(build, args.name, "Unknown loadout")
	end
	local skillSet = build.skillsTab.skillSets[loadout.skillSetId]
	local live = loadout.skillSetId == build.skillsTab.activeSkillSetId
	local skills = {}
	for index, group in ipairs(skillSet and skillSet.socketGroupList or {}) do
		table.insert(skills, U.skillGroupEntry(group, index, live))
	end
	local itemSet = build.itemsTab.itemSets[loadout.itemSetId] or {}
	local spec = build.treeTab.specList[loadout.specId]
	local items, side = U.setItems(itemSet, spec)
	return { loadout = name, items = items, sideItems = side, skills = skills, overrides = U.tattooOverrides(spec) or {} }
end

--- An item set id from its id or title.
function U.findItemSet(ref)
	local tab, titles = U.build().itemsTab, {}
	local id = tonumber(ref)
	if id and tab.itemSets[id] then
		return id
	end
	for _, setId in ipairs(tab.itemSetOrderList) do
		local title = tab.itemSets[setId].title or "Default"
		if U.lower(title) == U.lower(ref) then
			return setId
		end
		table.insert(titles, setId .. ": " .. title)
	end
	U.fail("No item set '%s'. Item sets: %s", tostring(ref), table.concat(titles, ", "))
end

--- One item set's gear, read without switching to it (jewels come from the active passive tree).
function M.build_item_set_read(args)
	local build = U.build()
	local id = U.findItemSet(args.nameOrId or args.name or args.id or build.itemsTab.activeItemSetId)
	local itemSet = build.itemsTab.itemSets[id]
	local items, side = U.setItems(itemSet, build.spec)
	return { itemSet = { id = id, title = itemSet.title or "Default" }, items = items, sideItems = side }
end

function M.build_loadout_list()
	local build = U.build()
	return { loadouts = loadoutEntries(build), sets = POBMCP.handlers.build_loadouts(), note = LOADOUT_NOTE }
end

function M.build_loadout_new(args)
	local build = U.build()
	local name = validName(args.name)
	checkUnused(build, name)
	local sourceName, source
	if not args.blank then
		if args.copyFrom then
			sourceName, source = findLoadout(build, args.copyFrom)
		else
			sourceName = activeLoadoutName(build)
			if not sourceName then
				U.fail("No loadout is active (the active tree, item, skill and config sets do not form one); pass copyFrom or blank=true")
			end
			source = build:GetLoadoutByName(sourceName)
		end
		local spec = build.treeTab.specList[source.specId]
		if spec.treeVersion ~= latestTreeVersion then
			U.fail("Loadout '%s' uses an older passive tree (%s); PoB can only copy loadouts on the current tree. Convert it in PoB or pass blank=true", sourceName, (treeVersions[spec.treeVersion] or {}).display or tostring(spec.treeVersion))
		end
	end
	return U.mutate("new loadout " .. name, function()
		pinSoleSets(build, sourceName or activeLoadoutName(build))
		if source then
			build:CopyLoadout(sourceName, name)
		else
			build:NewLoadout(name)
		end
		return { created = name, copiedFrom = sourceName, loadouts = loadoutEntries(build) }
	end)
end

function M.build_loadout_switch(args)
	local build = U.build()
	local name, loadout = findLoadout(build, args.name)
	return U.mutate("switch loadout " .. name, function()
		activate(build, loadout)
		return { active = name, loadouts = loadoutEntries(build) }
	end)
end

function M.build_loadout_rename(args)
	local build = U.build()
	local oldName = findLoadout(build, args.name)
	local link = oldName:match("(%{[%w,]+%})$")
	local wanted = tostring(args.newName or "")
	if link and wanted:sub(-#link) == link then
		wanted = wanted:sub(1, -#link - 1)
	end
	local newName = validName(wanted)
	newName = link and (newName .. " " .. link) or newName
	if newName == oldName then
		U.fail("Loadout '%s' already has that name", oldName)
	end
	checkUnused(build, newName, oldName)
	return U.mutate("rename loadout " .. oldName, function()
		build:RenameLoadout(oldName, newName)
		return { renamed = oldName, to = newName, loadouts = loadoutEntries(build) }
	end)
end

function M.build_loadout_delete(args)
	local build = U.build()
	local name = findLoadout(build, args.name)
	local names = loadoutNames(build)
	if #names <= 1 then
		U.fail("'%s' is the only loadout; a build needs at least one", name)
	end
	local nextName = activeLoadoutName(build)
	for _, candidate in ipairs(names) do
		if candidate ~= name and (nextName == nil or nextName == name) then
			nextName = candidate
		end
	end
	local target = build:GetLoadoutByName(nextName)
	local nextSpec = build.treeTab.specList[target.specId]
	return U.mutate("delete loadout " .. name, function()
		-- WHY: deleting a tree shifts the later tree ids, which PoB's link table for linked names still holds, so PoB
		-- activates nothing ("\1none" names no set) and the next loadout is found by its tree and its stable set ids.
		build:DeleteLoadout(name, "\1none")
		local specId = U.indexOf(build.treeTab.specList, nextSpec)
		if not specId then
			U.fail("Deleting '%s' also removed the passive tree of loadout '%s'", name, nextName)
		end
		activate(build, { specId = specId, itemSetId = target.itemSetId, skillSetId = target.skillSetId, configSetId = target.configSetId })
		return { deleted = name, active = nextName, loadouts = loadoutEntries(build) }
	end)
end

return M
