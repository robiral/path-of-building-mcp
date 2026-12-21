-- Gem search with kind filters, the imbued support a socket group's item slot carries, spectres and Full DPS.
local U = POBMCP.util
local M = {}

local function isLegacyAwakened(gemData)
	return gemData.grantedEffect.legacy and gemData.grantedEffect.plusVersionOf
end

-- INVARIANT: mirrors GemSelectControl:PopulateGemList's imbued dropdown: a support, not Exceptional, not a legacy
-- Awakened gem, and any second effect it grants is a support too.
local function imbuedProblem(gemData)
	local effect = gemData.grantedEffect
	if not effect.support then
		return "is not a support gem"
	elseif (gemData.tagString or ""):match("Exceptional") then
		return "is an Exceptional support, which cannot be imbued"
	elseif isLegacyAwakened(gemData) then
		return "is a legacy Awakened support, which cannot be imbued"
	elseif gemData.secondaryGrantedEffect and not gemData.secondaryGrantedEffect.support then
		return "grants an active skill, which an imbued support cannot"
	end
end

local KINDS = {
	exceptional = function(gemData)
		return (gemData.tagString or ""):match("Exceptional") ~= nil
	end,
	transfigured = function(gemData)
		return tostring(gemData.variantId or ""):match("Alt%u$") ~= nil
	end,
	awakened = function(gemData)
		return gemData.name:find("^Awakened ") ~= nil
	end,
	vaal = function(gemData)
		return gemData.vaalGem or false
	end,
	imbuable = function(gemData)
		return imbuedProblem(gemData) == nil
	end,
	imbued_only = function(gemData)
		return gemData.grantedEffect.imbuedOnly or false
	end,
}

function M.skills_search_gems(args)
	local kind = args.kind and KINDS[U.lower(args.kind)]
	if args.kind and not kind then
		U.fail("kind must be one of: %s", table.concat(U.sortedKeys(KINDS), ", "))
	end
	local results = {}
	for _, gemData in pairs(U.build().data.gems) do
		local grantedEffect = gemData.grantedEffect
		local isSupport = grantedEffect.support or false
		local text = gemData.name .. " " .. (gemData.tagString or "") .. " " .. (grantedEffect.description or "")
		if (args.support == nil or args.support == isSupport) and U.matches(text, args.query) and not grantedEffect.hideFromGemList
			and (not args.tag or U.matches(gemData.tagString or "", args.tag)) and not grantedEffect.unsupported
			and (not kind or kind(gemData)) then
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
			tags = gemData.tagString and U.clean(gemData.tagString) or nil,
			description = not args.brief and U.clean(gemData.grantedEffect.description) or nil,
			maxLevel = gemData.naturalMaxLevel,
			attributes = { str = gemData.reqStr, dex = gemData.reqDex, int = gemData.reqInt },
			imbuedOnly = gemData.grantedEffect.imbuedOnly or nil,
		})
	end
	return { count = #results, truncated = truncated, gems = out }
end

local function imbuedGem(name)
	local tab = U.build().skillsTab
	local err, gemData = tab:FindSkillGem(tostring(name or ""))
	if not gemData then
		U.fail("%s. Use search_gems(kind='imbuable') for supports that can be imbued.", U.clean(err or ("Unknown gem '" .. tostring(name) .. "'")))
	end
	local problem = imbuedProblem(gemData)
	if problem then
		U.fail("'%s' %s", gemData.name, problem)
	end
	local stored = tab:FindImbuedSupport(gemData.name)
	if not stored or stored.grantedEffect ~= gemData.grantedEffect then
		U.fail("'%s' cannot be stored as an imbued support", gemData.name)
	end
	return stored
end

local function slotHolder(group, slot)
	for index, other in ipairs(U.build().skillsTab.socketGroupList) do
		if other ~= group and other.slot == slot and other.imbuedSupport then
			return index, other.imbuedSupport
		end
	end
end

--- Sets (name), clears ('') or keeps (nil) a group's imbued support; a slot holds one imbued support.
function U.setImbuedSupport(group, value)
	if value == nil then
		return
	elseif value == "" then
		group.imbuedSupport = nil
		return
	end
	if group.source then
		U.fail("Skills granted by items (%s) cannot take an imbued support", tostring(group.source))
	elseif not group.slot then
		U.fail("An imbued support belongs to an item: pass the group's slot (e.g. 'Body Armour')")
	end
	local gemData = imbuedGem(value)
	local index, other = slotHolder(group, group.slot)
	if index then
		U.fail("'%s' already carries imbued support '%s' (group #%d); clear it first", group.slot, other, index)
	end
	group.imbuedSupport = gemData.name
end

--- Moves a group's imbued support to its new slot, or drops it (with a note) when the slot cannot carry it.
function U.moveImbuedSupport(group, oldSlot)
	if not group.imbuedSupport or group.slot == oldSlot then
		return nil
	end
	if group.slot and not slotHolder(group, group.slot) then
		return nil
	end
	local dropped = group.imbuedSupport
	group.imbuedSupport = nil
	return string.format("Imbued support '%s' was removed: %s", dropped,
		group.slot and ("'" .. group.slot .. "' already carries one") or "the group no longer has a slot")
end

--- A warning when the group's imbued support can support none of its active skills.
function U.imbuedWarning(group)
	local gemData = group.imbuedSupport and U.build().skillsTab:FindImbuedSupport(group.imbuedSupport)
	if not gemData or not group.displaySkillList then
		return nil
	end
	for _, activeSkill in ipairs(group.displaySkillList) do
		if calcLib.canGrantedEffectSupportActiveSkill(gemData.grantedEffect, activeSkill, true) then
			return nil
		end
	end
	return string.format("Imbued support '%s' cannot support any active skill in this group", group.imbuedSupport)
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

return M
