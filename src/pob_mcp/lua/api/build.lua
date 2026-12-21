-- Build lifecycle: create, load, export, character settings, history and snapshots.
local U = POBMCP.util
local M = {}

local ACT_LEVELS = { { 1, 0 }, { 12, 2 }, { 22, 4 }, { 32, 6 }, { 40, 7 }, { 44, 9 }, { 50, 12 }, { 54, 15 }, { 60, 18 }, { 64, 20 }, { 67, 23 } }
local LAB_LEVELS = { { 33, 2 }, { 55, 4 }, { 68, 6 }, { 75, 8 } }

local function questPointsAt(level)
	local points = 0
	for _, act in ipairs(ACT_LEVELS) do
		if level >= act[1] then
			points = act[2]
		end
	end
	return points
end

local function ascendancyPointsAt(level)
	local points = 0
	for _, lab in ipairs(LAB_LEVELS) do
		if level >= lab[1] then
			points = lab[2]
		end
	end
	return points
end

local function findClass(tree, name)
	local lname = U.lower(name)
	for className, classId in pairs(tree.classNameMap) do
		if className:lower() == lname then
			return classId
		end
	end
	local entry
	for ascName, value in pairs(tree.ascendNameMap) do
		if type(ascName) == "string" and ascName:lower() == lname and value.classId ~= "alternate_ascendancies" then
			entry = value
		end
	end
	return entry and entry.classId, entry
end

local function findAscendancy(spec, name)
	local lname = U.lower(name)
	if lname == "" or lname == "none" then
		return 0
	end
	for ascendClassId, ascendClass in pairs(spec.curClass.classes) do
		if U.lower(ascendClass.name) == lname or U.lower(ascendClass.id) == lname then
			return ascendClassId
		end
	end
	local names = {}
	for id, ascendClass in pairs(spec.curClass.classes) do
		if id ~= 0 then
			table.insert(names, ascendClass.name)
		end
	end
	U.fail("Unknown ascendancy '%s' for %s. Options: %s", name, spec.curClassName, table.concat(names, ", "))
end

local function findSecondaryAscendancy(tree, name)
	local lname = U.lower(name)
	if lname == "" or lname == "none" then
		return 0
	end
	for id, ascendClass in pairs(tree.alternate_ascendancies or {}) do
		if U.lower(ascendClass.name) == lname or U.lower(ascendClass.id) == lname then
			return id
		end
	end
	U.fail("Unknown secondary (bloodline) ascendancy '%s'", name)
end

function M.build_info()
	local build = U.build()
	local spec = build.spec
	local used, ascUsed, secondaryUsed, sockets = spec:CountAllocNodes()
	local output = U.output()
	local extra = output.ExtraPoints or 0
	local level = build.characterLevel
	local mainGroup = build.skillsTab.socketGroupList[build.mainSocketGroup]
	local mainSkill = U.env().player.mainSkill
	local config = build.configTab.input
	return {
		name = build.buildName,
		className = spec.curClassName,
		ascendancy = spec.curAscendClassName,
		secondaryAscendancy = spec.curSecondaryAscendClass and spec.curSecondaryAscendClass.name or nil,
		level = level,
		levelAutoMode = build.characterLevelAutoMode,
		treeVersion = spec.treeVersion,
		passivePoints = { used = used, availableAtLevel = math.min(level - 1, 99) + questPointsAt(level) + extra, maxAtLevel100 = 99 + 23 + extra },
		ascendancyPoints = { used = ascUsed, availableAtLevel = ascendancyPointsAt(level), max = 8 },
		secondaryAscendancyPoints = secondaryUsed,
		jewelSocketsAllocated = sockets,
		bandit = config.bandit or "None",
		pantheonMajorGod = config.pantheonMajorGod or "None",
		pantheonMinorGod = config.pantheonMinorGod or "None",
		mainSocketGroup = build.mainSocketGroup,
		mainSkillGroupLabel = mainGroup and (mainGroup.displayLabel or mainGroup.label) or nil,
		mainSkill = mainSkill and mainSkill.activeEffect and mainSkill.activeEffect.grantedEffect.name or nil,
		sidebar = U.sidebar(),
		warnings = U.warnings(),
		historyDepth = #U.history,
	}
end

function M.build_list_classes()
	local tree = U.build().spec.tree
	local out = {}
	for classId, class in pairs(tree.classes) do
		local ascendancies = {}
		for id, ascendClass in pairs(class.classes) do
			if id ~= 0 then
				table.insert(ascendancies, ascendClass.name)
			end
		end
		table.sort(ascendancies)
		table.insert(out, { classId = classId, name = class.name, base = { str = class.base_str, dex = class.base_dex, int = class.base_int }, ascendancies = ascendancies })
	end
	table.sort(out, function(a, b)
		return a.classId < b.classId
	end)
	local secondary = {}
	for _, ascendClass in pairs(tree.alternate_ascendancies or {}) do
		table.insert(secondary, ascendClass.name)
	end
	table.sort(secondary)
	return { classes = out, secondaryAscendancies = secondary }
end

local function applyCharacter(args)
	local build = U.build()
	local spec = build.spec
	local changed = {}
	if args.className then
		local classId, ascEntry = findClass(spec.tree, args.className)
		if not classId then
			U.fail("Unknown class '%s'", args.className)
		end
		if classId ~= spec.curClassId then
			if spec:CountAllocNodes() > 0 and not spec:IsClassConnected(classId) and not args.resetTree then
				U.fail("Changing class to %s would reset the passive tree. Pass resetTree=true to confirm.", args.className)
			end
			spec:SelectClass(classId)
			table.insert(changed, "class")
		end
		if ascEntry and not args.ascendancy then
			args.ascendancy = ascEntry.ascendClass.name
		end
	end
	if args.ascendancy then
		spec:SelectAscendClass(findAscendancy(spec, args.ascendancy))
		table.insert(changed, "ascendancy")
	end
	if args.secondaryAscendancy then
		spec:SelectSecondaryAscendClass(findSecondaryAscendancy(spec.tree, args.secondaryAscendancy))
		table.insert(changed, "secondaryAscendancy")
	end
	if args.level then
		build.characterLevel = math.min(math.max(math.floor(args.level), 1), 100)
		build.characterLevelAutoMode = false
		build.controls.characterLevel:SetText(build.characterLevel)
		table.insert(changed, "level")
	end
	if args.levelAutoMode ~= nil then
		build.characterLevelAutoMode = args.levelAutoMode and true or false
	end
	local config = build.configTab.input
	for _, key in ipairs({ "bandit", "pantheonMajorGod", "pantheonMinorGod" }) do
		if args[key] then
			config[key] = U.configCoerce(U.configIndex()[key].data, args[key])
			table.insert(changed, key)
		end
	end
	build.configTab:BuildModList()
	return changed
end

function M.build_new(args)
	U.transaction("new build", function()
		U.main():SetMode("BUILD", false, args.name or "New build")
		U.frame()
		U.frame()
		applyCharacter({ className = args.className or "Scion", ascendancy = args.ascendancy, level = args.level or 1, bandit = args.bandit, resetTree = true })
	end)
	return M.build_info()
end

function M.build_load_xml(args)
	if not args.xml or not args.xml:find("<PathOfBuilding", 1, true) then
		U.fail("Expected Path of Building XML (root element <PathOfBuilding>)")
	end
	U.transaction("load build", function()
		U.loadXML(args.xml, args.name)
	end)
	return M.build_info()
end

function M.build_export(args)
	local party = U.build().partyTab
	local previous = party.enableExportBuffs
	if args.exportPartyBuffs then
		party.enableExportBuffs = true
		U.recalc()
	end
	local ok, xml = pcall(U.saveXML)
	if args.exportPartyBuffs then
		party.enableExportBuffs = previous
		U.recalc()
	end
	if not ok then
		error(xml, 0)
	end
	return { xml = xml, name = U.build().buildName, partyBuffsExported = args.exportPartyBuffs or nil }
end

function M.build_set_character(args)
	return U.mutate("set character", function()
		return { changed = applyCharacter(args) }
	end)
end

function M.build_undo(args)
	local steps = math.max(args.steps or 1, 1)
	if #U.history == 0 then
		U.fail("Nothing to undo")
	end
	local entry
	for _ = 1, math.min(steps, #U.history) do
		entry = table.remove(U.history)
	end
	U.loadXML(entry.xml, U.build().buildName)
	U.recalc()
	return { undone = entry.label, remaining = #U.history, info = M.build_info() }
end

function M.build_history()
	local out = {}
	for i = #U.history, 1, -1 do
		table.insert(out, U.history[i].label)
	end
	return { undoStack = out }
end

function M.build_snapshot(args)
	local name, number = args.name, #U.sortedKeys(U.snapshots)
	while not name or (not args.name and U.snapshots[name]) do
		number = number + 1
		name = "snapshot " .. number
	end
	U.snapshots[name] = { xml = U.saveXML(), stats = U.statSnapshot() }
	return { saved = name, snapshots = U.sortedKeys(U.snapshots) }
end

function M.build_restore(args)
	local snap = U.snapshots[args.name or ""]
	if not snap then
		U.fail("No snapshot named '%s'. Existing: %s", tostring(args.name), table.concat(U.sortedKeys(U.snapshots), ", "))
	end
	U.transaction("restore " .. args.name, function()
		U.loadXML(snap.xml, U.build().buildName)
	end)
	return M.build_info()
end

function M.build_compare(args)
	local snap = U.snapshots[args.name or ""]
	if not snap then
		U.fail("No snapshot named '%s'", tostring(args.name))
	end
	local other = args.other and U.snapshots[args.other]
	if args.other and not other then
		U.fail("No snapshot named '%s'", tostring(args.other))
	end
	local after = other and other.stats or U.statSnapshot()
	return {
		from = args.name,
		to = args.other or "current build",
		changes = U.statDiff(snap.stats, after, args.limit or 80),
	}
end

local function setList(sets, order, active, title)
	local out = {}
	for _, id in ipairs(order) do
		local set = sets[id]
		table.insert(out, { id = id, title = set and (set.title or title) or title, active = id == active })
	end
	return out
end

function M.build_loadouts()
	local build = U.build()
	local specs = {}
	for index, spec in ipairs(build.treeTab.specList) do
		table.insert(specs, { id = index, title = spec.title or "Default", active = index == build.treeTab.activeSpec })
	end
	return {
		passiveTrees = specs,
		itemSets = setList(build.itemsTab.itemSets, build.itemsTab.itemSetOrderList, build.itemsTab.activeItemSetId, "Default"),
		skillSets = setList(build.skillsTab.skillSets, build.skillsTab.skillSetOrderList, build.skillsTab.activeSkillSetId, "Default"),
		configSets = setList(build.configTab.configSets, build.configTab.configSetOrderList, build.configTab.activeConfigSetId, "Default"),
	}
end

function M.build_set_loadout(args)
	local build = U.build()
	return U.mutate("switch loadout", function()
		if args.passiveTree then
			if not build.treeTab.specList[args.passiveTree] then
				U.fail("No passive tree #%s", tostring(args.passiveTree))
			end
			build.treeTab:SetActiveSpec(args.passiveTree)
		end
		if args.itemSet then
			if not build.itemsTab.itemSets[args.itemSet] then
				U.fail("No item set #%s", tostring(args.itemSet))
			end
			build.itemsTab:SetActiveItemSet(args.itemSet)
		end
		if args.skillSet then
			if not build.skillsTab.skillSets[args.skillSet] then
				U.fail("No skill set #%s", tostring(args.skillSet))
			end
			build.skillsTab:SetActiveSkillSet(args.skillSet)
		end
		if args.configSet then
			if not build.configTab.configSets[args.configSet] then
				U.fail("No config set #%s", tostring(args.configSet))
			end
			build.configTab:SetActiveConfigSet(args.configSet)
		end
		return { loadouts = M.build_loadouts() }
	end)
end

function M.build_notes(args)
	local notesTab = U.build().notesTab
	if args.text then
		U.checkpoint("edit notes")
		local current = notesTab.controls.edit.buf or ""
		notesTab.controls.edit:SetText(args.append and current ~= "" and (current .. "\n" .. args.text) or args.text)
		notesTab.modFlag = true
	end
	return { notes = notesTab.controls.edit.buf }
end

local function decodeCharacterJson(text, field)
	if text == nil then
		return nil
	end
	local decoded, _, err = require("dkjson").decode(tostring(text))
	if type(decoded) ~= "table" then
		U.fail("%s is not a JSON object%s", field, err and (": " .. err) or "")
	end
	return decoded
end

function M.build_import_character(args)
	local build = U.build()
	local items, passives = decodeCharacterJson(args.itemsJson, "itemsJson"), decodeCharacterJson(args.passivesJson, "passivesJson")
	U.transaction("import character", function()
		if items then
			build.importTab:ImportItemsAndSkills(items, true, true)
		end
		if passives then
			build.importTab:ImportPassiveTreeAndJewels(passives)
		end
	end)
	return M.build_info()
end

return M
