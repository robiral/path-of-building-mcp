-- Skills: gem lookup, socket groups, imbued supports and main skill selection.
local U = POBMCP.util
local M = {}
local gemTooltip = require("Classes.GemTooltip")

local function skillsTab()
	return U.build().skillsTab
end

local function findGem(name)
	local err, gemData = skillsTab():FindSkillGem(tostring(name or ""))
	if not gemData then
		U.fail("%s. Use search_gems to find exact gem names.", U.clean(err or ("Unknown gem '" .. tostring(name) .. "'")))
	end
	return gemData
end

local function gemTags(gemData)
	return gemData.tagString and U.clean(gemData.tagString) or nil
end

local function makeGem(spec)
	if type(spec) == "string" then
		spec = { name = spec }
	end
	local gemData = findGem(spec.name)
	return {
		nameSpec = gemData.name,
		gemId = gemData.id,
		skillId = gemData.grantedEffectId,
		level = spec.level or gemData.naturalMaxLevel or 20,
		quality = spec.quality or 20,
		enabled = spec.enabled ~= false,
		enableGlobal1 = spec.enableGlobal1 ~= false,
		enableGlobal2 = spec.enableGlobal2 or false,
		count = spec.count or 1,
	}
end

local function groupGems(list)
	local gems = {}
	for _, spec in ipairs(list or {}) do
		local gem = makeGem(spec)
		if U.build().data.gems[gem.gemId].grantedEffect.imbuedOnly then
			U.fail("'%s' is only obtainable as an imbued support; pass imbued_support", gem.nameSpec)
		end
		table.insert(gems, gem)
	end
	return gems
end

local function minionSet(gem)
	local gemData = gem.gemData
	local effect = gemData and (gemData.grantedEffect.minionHasItemSet and gemData.grantedEffect
		or gemData.secondaryGrantedEffect and gemData.secondaryGrantedEffect.minionHasItemSet and gemData.secondaryGrantedEffect)
	if not effect then
		return nil
	end
	local tab = U.build().itemsTab
	local id = tab.itemSets[gem.skillMinionItemSet or 0] and gem.skillMinionItemSet or tab.itemSetOrderList[1]
	return { id = id, title = tab.itemSets[id].title or "Default", assigned = gem.skillMinionItemSet ~= nil }
end

local function gemEntry(gem)
	local gemData = gem.gemData
	return {
		minionItemSet = minionSet(gem),
		name = gemData and gemData.name or gem.nameSpec,
		level = gem.level,
		quality = gem.quality,
		enabled = gem.enabled,
		support = gemData and gemData.grantedEffect.support or false,
		count = gem.count ~= 1 and gem.count or nil,
		error = gem.errMsg and U.clean(gem.errMsg) or nil,
	}
end

local function activeSkillEntry(activeSkill, index, isMain)
	local effect = activeSkill.activeEffect
	local entry = { index = index, name = effect.grantedEffect.name, main = isMain or nil }
	local supports = {}
	for _, applied in ipairs(activeSkill.effectList or {}) do
		if applied.grantedEffect.support then
			table.insert(supports, applied.grantedEffect.name)
		end
	end
	entry.supportedBy = supports
	if effect.grantedEffect.parts and #effect.grantedEffect.parts > 1 then
		entry.parts = {}
		for i, part in ipairs(effect.grantedEffect.parts) do
			table.insert(entry.parts, i .. ": " .. part.name)
		end
		entry.selectedPart = effect.srcInstance and effect.srcInstance.skillPart or 1
	end
	if activeSkill.skillFlags and activeSkill.skillFlags.disable then
		entry.disabled = U.clean(activeSkill.disableReason or "disabled")
	end
	if activeSkill.minionList and #activeSkill.minionList > 0 then
		entry.minions = {}
		for _, id in ipairs(activeSkill.minionList) do
			local minion = U.build().data.minions[id]
			table.insert(entry.minions, minion and minion.name or id)
		end
	end
	return entry
end

local function groupEntry(group, index, live)
	local build = U.build()
	live = live ~= false
	local entry = {
		index = index,
		label = group.label ~= "" and group.label or nil,
		displayLabel = U.clean(group.displayLabel),
		slot = group.slot,
		imbuedSupport = group.imbuedSupport,
		enabled = group.enabled,
		includeInFullDPS = group.includeInFullDPS or false,
		source = group.source,
		main = live and index == build.mainSocketGroup or nil,
		gems = {},
		activeSkills = {},
	}
	for _, gem in ipairs(group.gemList) do
		table.insert(entry.gems, gemEntry(gem))
	end
	for i, activeSkill in ipairs(live and group.displaySkillList or {}) do
		table.insert(entry.activeSkills, activeSkillEntry(activeSkill, i, index == build.mainSocketGroup and i == (group.mainActiveSkill or 1)))
	end
	return entry
end

local function groupAt(index)
	local list = skillsTab().socketGroupList
	local group = list[tonumber(index) or -1]
	if not group then
		U.fail("No skill group #%s (there are %d). Use list_skills.", tostring(index), #list)
	end
	return group, tonumber(index)
end

function M.skills_list()
	local out, warnings = {}, {}
	local sets = #U.build().itemsTab.itemSetOrderList
	for index, group in ipairs(skillsTab().socketGroupList) do
		local entry = groupEntry(group, index)
		for _, gem in ipairs(entry.gems) do
			if gem.minionItemSet and not gem.minionItemSet.assigned and sets > 1 then
				table.insert(warnings, string.format("Group #%d: %s equips its minion with item set '%s' by default; assign one with minion_item_set",
					index, gem.name, gem.minionItemSet.title))
			end
		end
		table.insert(out, entry)
	end
	return { mainSocketGroup = U.build().mainSocketGroup, groups = out, warnings = warnings[1] and warnings or nil }
end

-- Fills a Tooltip with PoB's gem tooltip; unsupported stat lines carry colorCodes.UNSUPPORTED.
function U.gemTooltip(tooltip, gemData, level, quality)
	local instance = makeGem({ name = gemData.name, level = level, quality = quality })
	instance.gemData = gemData
	gemTooltip.AddGemTooltip(tooltip, U.build(), instance)
	return instance
end

function M.skills_gem_info(args)
	local gemData = findGem(args.name)
	local instance
	local lines = U.tooltipLines(function(tooltip)
		instance = U.gemTooltip(tooltip, gemData, args.level, args.quality)
	end)
	local grantedEffect = gemData.grantedEffect
	return {
		name = gemData.name,
		support = grantedEffect.support or false,
		tags = gemTags(gemData),
		maxLevel = gemData.naturalMaxLevel,
		level = instance.level,
		quality = instance.quality,
		tooltip = lines,
	}
end

local function resolveMain(group, args)
	if args.setMain then
		U.build().mainSocketGroup = U.indexOf(skillsTab().socketGroupList, group)
	end
end

local function groupSlot(name)
	if name == nil or name == "" then
		return name
	end
	local slot = U.slotFor(name)
	if slot.nodeId then
		U.fail("'%s' is a jewel socket; gems go in an item slot such as 'Body Armour'", slot.slotName)
	end
	return slot.slotName
end

local function finishGroup(result, group)
	skillsTab():RebuildImbuedSupportBySlot()
	local warnings = {}
	for _, text in ipairs({ result.note or false, U.imbuedWarning(group) or false }) do
		warnings[#warnings + 1] = text or nil
	end
	result.note, result.warnings = nil, warnings[1] and warnings or nil
	return result
end

function U.indexOf(list, value)
	for i, v in ipairs(list) do
		if v == value then
			return i
		end
	end
end

function M.skills_add_group(args)
	local group
	local result = U.mutate("add skill group", function()
		local tab = skillsTab()
		local gems = groupGems(args.gems)
		if #gems == 0 then
			U.fail("Provide at least one gem")
		end
		group = {
			label = args.label or "",
			slot = groupSlot(args.slot),
			enabled = args.enabled ~= false,
			includeInFullDPS = args.includeInFullDPS or false,
			mainActiveSkill = 1,
			mainActiveSkillCalcs = 1,
			gemList = gems,
		}
		U.setImbuedSupport(group, args.imbuedSupport)
		tab:ProcessSocketGroup(group)
		table.insert(tab.socketGroupList, group)
		tab:RebuildImbuedSupportBySlot()
		if args.setMain or #tab.socketGroupList == 1 then
			U.build().mainSocketGroup = #tab.socketGroupList
		end
		tab:AddUndoState()
		return { index = #tab.socketGroupList }
	end)
	return finishGroup(result, group)
end

function M.skills_update_group(args)
	local group = groupAt(args.index)
	local result = U.mutate("update skill group", function()
		local tab = skillsTab()
		if args.gems then
			local sets = {}
			for _, gem in ipairs(group.gemList) do
				sets[U.lower(gem.nameSpec)] = sets[U.lower(gem.nameSpec)] or { gem.skillMinionItemSet, gem.skillMinionItemSetCalcs }
			end
			group.gemList = groupGems(args.gems)
			for _, gem in ipairs(group.gemList) do
				local kept = sets[U.lower(gem.nameSpec)] or {}
				gem.skillMinionItemSet, gem.skillMinionItemSetCalcs = kept[1], kept[2]
			end
		end
		local oldSlot = group.slot
		for _, key in ipairs({ "label", "enabled", "includeInFullDPS" }) do
			if args[key] ~= nil then
				group[key] = args[key]
			end
		end
		if args.slot ~= nil then
			local slotName = groupSlot(args.slot)
			group.slot = slotName ~= "" and slotName or nil
		end
		local note = args.imbuedSupport == nil and U.moveImbuedSupport(group, oldSlot) or nil
		U.setImbuedSupport(group, args.imbuedSupport)
		tab:ProcessSocketGroup(group)
		resolveMain(group, args)
		tab:AddUndoState()
		return { index = tonumber(args.index), note = note }
	end)
	return finishGroup(result, group)
end

function M.skills_remove_group(args)
	return U.mutate("remove skill group", function()
		local tab = skillsTab()
		local _, index = groupAt(args.index)
		table.remove(tab.socketGroupList, index)
		tab:RebuildImbuedSupportBySlot()
		local build = U.build()
		if build.mainSocketGroup >= index then
			build.mainSocketGroup = math.max(1, build.mainSocketGroup - 1)
		end
		tab:AddUndoState()
		return { removed = index, remaining = #tab.socketGroupList }
	end)
end

local function pickIndex(list, ref, label)
	local index = tonumber(ref)
	if index and list[index] then
		return index
	end
	for i, value in ipairs(list) do
		if U.lower(label(value)) == U.lower(ref) or U.matches(label(value), ref) then
			return i
		end
	end
	U.fail("Could not find '%s'", tostring(ref))
end

function M.skills_set_main(args)
	return U.mutate("set main skill", function()
		local build = U.build()
		local tab = skillsTab()
		local index = pickIndex(tab.socketGroupList, args.group or build.mainSocketGroup, function(g)
			return (g.displayLabel or g.label or "") .. " " .. table.concat((function()
				local names = {}
				for _, gem in ipairs(g.gemList) do names[#names + 1] = gem.nameSpec end
				return names
			end)(), " ")
		end)
		build.mainSocketGroup = index
		local group = tab.socketGroupList[index]
		local skills = group.displaySkillList or {}
		if args.skill then
			group.mainActiveSkill = pickIndex(skills, args.skill, function(s)
				return s.activeEffect.grantedEffect.name
			end)
		end
		local activeSkill = skills[group.mainActiveSkill or 1]
		local src = activeSkill and activeSkill.activeEffect.srcInstance
		if src then
			if args.part then
				src.skillPart = pickIndex(activeSkill.activeEffect.grantedEffect.parts or {}, args.part, function(p)
					return p.name
				end)
			end
			if args.stages then src.skillStageCount = args.stages end
			if args.mines then src.skillMineCount = args.mines end
			if args.minion then
				local ids = activeSkill.minionList or {}
				src.skillMinion = ids[isValueInArray(ids, args.minion) or pickIndex(ids, args.minion, function(id)
					local minion = build.data.minions[id]
					return minion and minion.name or id
				end)]
			end
			if args.minionItemSet then
				if not activeSkill.activeEffect.grantedEffect.minionHasItemSet then
					U.fail("'%s' does not equip its minion from an item set", activeSkill.activeEffect.grantedEffect.name)
				end
				src.skillMinionItemSet = U.findItemSet(args.minionItemSet)
			end
			if args.minionSkill then
				if not activeSkill.minion then
					U.fail("'%s' has no minion, so minionSkill does not apply", activeSkill.activeEffect.grantedEffect.name)
				end
				src.skillMinionSkill = pickIndex(activeSkill.minion.activeSkillList, args.minionSkill, function(s)
					return s.activeEffect.grantedEffect.name
				end)
			end
		end
		return { mainSocketGroup = index }
	end)
end

U.skillGroupEntry = groupEntry

return M
