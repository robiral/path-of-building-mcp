-- Support gem ranking: each support that can apply to a socket group's active skills is put in the group (or in place
-- of one of its gems) and evaluated with PoB's misc calculator, as PoB's gem list sorts gems by DPS.
local U = POBMCP.util
local M = {}

local function groupFor(args)
	local build = U.build()
	local list = build.skillsTab.socketGroupList
	local index = tonumber(args.group) or build.mainSocketGroup
	local group = list[index]
	if not group then
		U.fail("No skill group #%s (there are %d). Use list_skills.", tostring(args.group or index), #list)
	end
	if not (group.displaySkillList and group.displaySkillList[1]) then
		U.fail("Skill group #%d has no active skill for a support to apply to", index)
	end
	return group, index
end

local function position(group, ref)
	if ref == nil then
		return nil
	end
	for i, gem in ipairs(group.gemList) do
		if i == tonumber(ref) or (gem.gemData and U.lower(gem.gemData.name) == U.lower(ref)) then
			return i
		end
	end
	U.fail("The group has no gem '%s'; list_skills shows its gems", tostring(ref))
end

local function candidates(group, args, swapped)
	local present = {}
	for i, gem in ipairs(group.gemList) do
		if gem.gemData and i ~= swapped then
			present[gem.gemData.grantedEffect.id] = true
		end
	end
	local out = {}
	for _, gemData in pairs(U.build().data.gems) do
		local effect = gemData.grantedEffect
		if effect.support and not effect.unsupported and not present[effect.id] and (args.includeLegacy or not effect.legacy)
			and U.matches(gemData.name .. " " .. (gemData.tagString or ""), args.query) then
			for _, activeSkill in ipairs(group.displaySkillList) do
				if calcLib.canGrantedEffectSupportActiveSkill(effect, activeSkill) then
					out[#out + 1] = gemData
					break
				end
			end
		end
	end
	table.sort(out, function(a, b)
		return a.name < b.name
	end)
	return out
end

local function needs(effect)
	local player = U.env().player
	local weapon = player.weaponData1 and player.weaponData1.type or "None"
	if effect.weaponTypes and not effect.weaponTypes[weapon] then
		return table.concat(U.sortedKeys(effect.weaponTypes), ", ")
	end
end

local GEM_SOCKETS = { R = true, G = true, B = true, W = true }

-- INVARIANT: counted as CalcSetup does: enabled gems of enabled groups in the slot against its non-abyssal sockets;
-- item-granted skills carry no gem data, since CalcSetup rebuilds their groups from the item on every pass.
function U.socketUse(slotName)
	local build = U.build()
	local slot = slotName and build.itemsTab.slots[slotName]
	local item = slot and slot.selItemId ~= 0 and build.itemsTab.items[slot.selItemId]
	if not item then
		return nil
	end
	local gems, sockets = 0, 0
	for _, group in ipairs(build.skillsTab.socketGroupList) do
		if group.enabled and group.slot == slotName then
			for _, gem in ipairs(group.gemList) do
				gems = gems + ((gem.gemData and gem.enabled) and 1 or 0)
			end
		end
	end
	for _, socket in ipairs(item.sockets) do
		sockets = sockets + (GEM_SOCKETS[socket.color] and 1 or 0)
	end
	return gems, sockets
end

local SOCKET_COLOURS = { "R", "G", "B" }

-- INVARIANT: mirrors CalcSetup's getMatchingSocketQuality: the gem at 'at' sits in the socket after every gem that
-- groups earlier in the list put in the same slot.
local function socketQualityAt(group, at)
	local build = U.build()
	local slot = group.slot and build.itemsTab.slots[group.slot]
	local item = slot and slot.selItemId ~= 0 and build.itemsTab.items[slot.selItemId]
	local sockets = item and item.sockets
	if not sockets then
		return function() return 0 end
	end
	local offset = 0
	for _, other in ipairs(build.skillsTab.socketGroupList) do
		if other == group then
			break
		elseif other.slot == group.slot then
			offset = offset + #other.gemList
		end
	end
	local socket = sockets[offset + at]
	return function(gemData)
		local colour = SOCKET_COLOURS[gemData.grantedEffect.color or 0]
		local matches = sockets.colourAlwaysMatches or (socket and colour and socket.color == colour)
		return matches and data.misc.MatchingSocketQualityBonus or 0
	end
end

function M.skills_rank_supports(args)
	local group, index = groupFor(args)
	local swapped = position(group, args.replace)
	local statTable = U.powerStat(args.stat or "CombinedDPS")
	local useFull = statTable.stat == "FullDPS"
	local calcFunc = U.powerCalculator()
	local base = U.powerOf(calcFunc({}, useFull), statTable)
	local at = swapped or #group.gemList + 1
	local socketQuality = socketQualityAt(group, at)
	local original = group.gemList[at]
	local results, deadline, truncated = {}, os.clock() + (tonumber(args.timeLimitSeconds) or 45), nil
	-- SAFETY: each candidate sits in the group only while the calculator runs; the original gem list is restored even on error.
	local ok, err = pcall(function()
		for _, gemData in ipairs(candidates(group, args, swapped)) do
			if os.clock() > deadline then
				truncated = true
				break
			end
			group.gemList[at] = { nameSpec = gemData.name, gemId = gemData.id, skillId = gemData.grantedEffectId, gemData = gemData,
				level = tonumber(args.level) or gemData.naturalMaxLevel or 20, quality = tonumber(args.quality) or 20,
				enabled = true, enableGlobal1 = true, enableGlobal2 = false, count = 1 }
			local gain = U.powerOf(calcFunc({}, useFull), statTable) - base
			results[#results + 1] = { name = gemData.name, gain = U.round(gain, 3),
				gainPercent = base ~= 0 and U.round(gain / math.abs(base) * 100, 3) or nil, tags = U.clean(gemData.tagString or ""),
				needsWeapon = needs(gemData.grantedEffect), trigger = gemData.grantedEffect.isTrigger or nil,
				socketQuality = socketQuality(gemData) }
		end
	end)
	group.gemList[at] = original
	if not ok then
		error(err, 0)
	end
	table.sort(results, function(a, b)
		return a.gain > b.gain
	end)
	local used, sockets = U.socketUse(group.slot)
	return { stat = statTable.stat, group = index, baseValue = U.round(base, 3), gems = #group.gemList, sockets = sockets,
		freeSockets = sockets and sockets - used,
		replaces = swapped and group.gemList[swapped].gemData.name or nil, evaluated = #results, truncated = truncated,
		results = U.limit(results, args.limit or 20),
		note = (swapped and "gain = the stat change from swapping that gem for each support"
			or "gain = the stat change from adding each support to the group; when its item's sockets are full pass replace=<gem>")
			.. ". trigger=true supports are rated at PoB's trigger rate, as if their condition (being stunned, taking damage, "
			.. "breaking ward) came as often as the cooldown allows: check that with set_config first. socketQuality is the "
			.. "quality each support gets from a socket of its colour; one with 0 would gain more after recolouring." }
end

return M
