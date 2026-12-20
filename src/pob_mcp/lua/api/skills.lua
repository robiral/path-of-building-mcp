-- Skills: gem lookup, socket groups, main skill selection, spectres and per-skill DPS.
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

local function gemEntry(gem)
	local gemData = gem.gemData
	return {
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
	local out = {}
	for index, group in ipairs(skillsTab().socketGroupList) do
		table.insert(out, groupEntry(group, index))
	end
	return { mainSocketGroup = U.build().mainSocketGroup, groups = out }
end

function M.skills_search_gems(args)
	local results = {}
	for _, gemData in pairs(U.build().data.gems) do
		local grantedEffect = gemData.grantedEffect
		local isSupport = grantedEffect.support or false
		local text = gemData.name .. " " .. (gemData.tagString or "") .. " " .. (grantedEffect.description or "")
		if (args.support == nil or args.support == isSupport) and U.matches(text, args.query)
			and (not args.tag or U.matches(gemData.tagString or "", args.tag)) and not grantedEffect.unsupported then
			table.insert(results, gemData)
		end
	end
	table.sort(results, function(a, b)
		local ea, eb = U.lower(a.name) == U.lower(args.query), U.lower(b.name) == U.lower(args.query)
		if ea ~= eb then
			return ea
		end
		return a.name < b.name
	end)
	local limited, truncated = U.limit(results, args.limit or 30)
	local out = {}
	for _, gemData in ipairs(limited) do
		table.insert(out, {
			name = gemData.name,
			support = gemData.grantedEffect.support or false,
			tags = gemTags(gemData),
			description = not args.brief and U.clean(gemData.grantedEffect.description) or nil,
			maxLevel = gemData.naturalMaxLevel,
			attributes = { str = gemData.reqStr, dex = gemData.reqDex, int = gemData.reqInt },
		})
	end
	return { count = #results, truncated = truncated, gems = out }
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

function U.indexOf(list, value)
	for i, v in ipairs(list) do
		if v == value then
			return i
		end
	end
end

function M.skills_add_group(args)
	return U.mutate("add skill group", function()
		local tab = skillsTab()
		local gems = {}
		for _, spec in ipairs(args.gems or {}) do
			table.insert(gems, makeGem(spec))
		end
		if #gems == 0 then
			U.fail("Provide at least one gem")
		end
		local group = {
			label = args.label or "",
			slot = args.slot,
			enabled = args.enabled ~= false,
			includeInFullDPS = args.includeInFullDPS or false,
			mainActiveSkill = 1,
			mainActiveSkillCalcs = 1,
			gemList = gems,
		}
		tab:ProcessSocketGroup(group)
		table.insert(tab.socketGroupList, group)
		if args.setMain or #tab.socketGroupList == 1 then
			U.build().mainSocketGroup = #tab.socketGroupList
		end
		tab:AddUndoState()
		return { index = #tab.socketGroupList }
	end)
end

function M.skills_update_group(args)
	return U.mutate("update skill group", function()
		local tab = skillsTab()
		local group = groupAt(args.index)
		if args.gems then
			local gems = {}
			for _, spec in ipairs(args.gems) do
				table.insert(gems, makeGem(spec))
			end
			group.gemList = gems
		end
		for _, key in ipairs({ "label", "slot", "enabled", "includeInFullDPS" }) do
			if args[key] ~= nil then
				group[key] = args[key]
			end
		end
		if args.slot == "" then
			group.slot = nil
		end
		tab:ProcessSocketGroup(group)
		resolveMain(group, args)
		tab:AddUndoState()
		return { index = tonumber(args.index) }
	end)
end

function M.skills_remove_group(args)
	return U.mutate("remove skill group", function()
		local tab = skillsTab()
		local _, index = groupAt(args.index)
		table.remove(tab.socketGroupList, index)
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

local function findSpectre(name)
	local spectres, wanted, named, close = U.build().data.spectres, U.lower(name), {}, {}
	if name and spectres[name] then
		return name
	end
	for id, minion in pairs(spectres) do
		if U.lower(minion.name) == wanted or U.lower(id) == wanted then
			table.insert(named, id)
		elseif U.matches(minion.name .. " " .. id, name) then
			table.insert(close, minion.name .. " (" .. id .. ")")
		end
	end
	table.sort(named)
	table.sort(close)
	if #named > 1 then
		U.fail("'%s' names %d spectres; pass one of these ids: %s", tostring(name), #named, table.concat(named, ", "))
	elseif not named[1] then
		U.fail("Spectre '%s' not found. Candidates: %s", tostring(name), table.concat(U.limit(close, 15), "; "))
	end
	return named[1]
end

function M.skills_add_spectre(args)
	return U.mutate("add spectre", function()
		local build = U.build()
		local found = findSpectre(args.name)
		if not isValueInTable(build.spectreList, found) then
			table.insert(build.spectreList, found)
		end
		return { spectreList = build.spectreList }
	end)
end

function M.skills_full_dps()
	local output = U.output()
	local out = {}
	for _, skill in ipairs(output.SkillDPS or {}) do
		table.insert(out, { name = skill.name, dps = U.round(skill.dps, 1), count = skill.count, total = U.round(skill.dps * skill.count, 1), part = skill.skillPart, source = skill.source, trigger = skill.trigger })
	end
	return { fullDPS = U.round(output.FullDPS, 1), fullDotDPS = U.round(output.FullDotDPS, 1), skills = out }
end

U.skillGroupEntry = groupEntry

return M
