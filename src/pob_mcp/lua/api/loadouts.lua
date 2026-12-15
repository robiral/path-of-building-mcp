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

local function findLoadout(build, name)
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
		U.fail("No loadout named '%s'. Loadouts: %s", tostring(name), names[1] and table.concat(names, ", ") or "none")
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
			U.fail("Loadout '%s' uses an older passive tree (%s); PoB can only copy loadouts on the current tree. Convert it in PoB or pass blank=true", sourceName, treeVersions[spec.treeVersion].display)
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
	local pobNext
	for _, candidate in ipairs(names) do
		if candidate ~= name then
			nextName = (nextName == nil or nextName == name) and candidate or nextName
			pobNext = pobNext or (not candidate:find("{", 1, true) and candidate) or nil
		end
	end
	return U.mutate("delete loadout " .. name, function()
		-- WHY: DeleteLoadout looks the next loadout up before re-syncing links, so a linked name can point past the
		-- shortened tree list; any unlinked name is safe because the real next loadout is activated below.
		build:DeleteLoadout(name, nextName:find("{", 1, true) and pobNext or nextName)
		build:SyncLoadouts()
		local nextLoadout = build:GetLoadoutByName(nextName)
		if not (nextLoadout and nextLoadout.specId) then
			U.fail("Deleted '%s' but could not find loadout '%s' afterwards; use undo", name, nextName)
		end
		activate(build, nextLoadout)
		return { deleted = name, active = nextName, loadouts = loadoutEntries(build) }
	end)
end

return M
