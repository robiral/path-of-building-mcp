-- Rankers for the build's extra skills and pantheon: auras, heralds, curses, guards and warcries the build does not
-- use yet, each tried in a temporary socket group, and every pantheon god tried in the configuration.
local U = POBMCP.util
local M = {}

local KINDS = {
	aura = { SkillType.Aura }, herald = { SkillType.Herald }, curse = { SkillType.Hex }, guard = { SkillType.Guard },
	warcry = { SkillType.Warcry },
}

local function hasType(effect, types)
	for _, skillType in ipairs(types) do
		if effect.skillTypes and effect.skillTypes[skillType] then
			return true
		end
	end
	return false
end

local function usedEffects()
	local used = {}
	for _, group in ipairs(U.build().skillsTab.socketGroupList) do
		for _, gem in ipairs(group.enabled ~= false and group.gemList or {}) do
			used[gem.gemData and gem.gemData.grantedEffect or "none"] = true
		end
	end
	return used
end

local function candidates(types, args)
	local used, out = usedEffects(), {}
	for _, gemData in pairs(U.build().data.gems) do
		local effect = gemData.grantedEffect
		if not effect.support and not effect.unsupported and not gemData.vaalGem and not used[effect] and (args.includeLegacy or not effect.legacy)
			and hasType(effect, types) and U.matches(gemData.name, args.query) then
			out[#out + 1] = gemData
		end
	end
	table.sort(out, function(a, b) return a.name < b.name end)
	return out
end

local function activeCurses()
	local count = 0
	for _, skill in ipairs(U.env().player.activeSkillList) do
		count = count + ((not skill.skillFlags.disable and skill.skillTypes[SkillType.Hex]) and 1 or 0)
	end
	return count
end

function M.calc_rank_gems(args)
	local kind = U.lower(args.kind or "aura")
	local types = KINDS[kind] or U.fail("kind must be one of: aura, herald, curse, guard, warcry")
	local ctx, list = U.rankContext(args), U.build().skillsTab.socketGroupList
	local curses, limit = activeCurses(), U.output().EnemyCurseLimit
	local group = { label = "pob-mcp rank_gems", enabled = true, slotEnabled = true, includeInFullDPS = false, mainActiveSkill = 1, gemList = {} }
	local rows = {}
	local level, quality = tonumber(args.level), tonumber(args.quality) or 20
	table.insert(list, group)
	-- SAFETY: the temporary group is removed again even when a calculation fails.
	local ok, err = pcall(function()
		for _, gemData in ipairs(candidates(types, args)) do
			group.gemList[1] = { nameSpec = gemData.name, gemId = gemData.id, skillId = gemData.grantedEffectId, gemData = gemData,
				level = level or gemData.naturalMaxLevel or 20, quality = quality, enabled = true,
				enableGlobal1 = true, enableGlobal2 = false, count = 1 }
			if ctx.budget.expired() then
				ctx.truncated = true
				break
			end
			ctx.evaluated = ctx.evaluated + 1
			local output = ctx.calc({}, ctx.useFull)
			local fits = (output.ManaUnreserved or 0) >= 0 and (output.LifeUnreserved or 0) >= 0
			rows[#rows + 1] = { name = gemData.name, gain = U.powerOf(output, ctx.stat) - ctx.base, fits = fits,
				manaUnreserved = U.round(output.ManaUnreserved, 1), lifeUnreserved = U.round(output.LifeUnreserved, 1),
				replacesCurse = kind == "curse" and limit and curses >= limit or nil }
		end
	end)
	table.remove(list, U.indexOf(list, group))
	if not ok then
		error(err, 0)
	end
	return U.rankResult(ctx, rows, args.limit, { kind = kind, curses = kind == "curse" and { active = curses, limit = limit } or nil,
		note = "gain = the stat change from adding the gem in its own group (" .. (level and "level " .. level or "max level")
			.. ", " .. quality .. " quality, unsocketed); fits = mana and "
			.. "life stay unreserved-positive with it. replacesCurse marks curses past the enemy's curse limit. Add with add_skill_group." })
end

local function unsupported(god)
	local count = 0
	for _, soul in ipairs(god.souls or {}) do
		for _, soulMod in ipairs(soul.mods or {}) do
			local list, extra = modLib.parseMod(soulMod.line)
			count = count + ((not list or extra) and 1 or 0)
		end
	end
	return count
end

function M.calc_rank_pantheons(args)
	args.stat = args.stat or "TotalEHP"
	local ctx, input, rows = U.rankContext(args), U.build().configTab.input, {}
	local saved = { pantheonMajorGod = input.pantheonMajorGod, pantheonMinorGod = input.pantheonMinorGod }
	-- SAFETY: each god is set in the configuration only while the calculator runs; both choices are restored on error.
	local ok, err = pcall(function()
		for _, id in ipairs(U.sortedKeys(U.build().data.pantheons)) do
			local god = U.build().data.pantheons[id]
			local key = god.isMajorGod and "pantheonMajorGod" or "pantheonMinorGod"
			input[key] = id
			local gain = U.rankScore(ctx, {})
			input[key] = saved[key]
			if gain then
				rows[#rows + 1] = { god = id, name = god.souls[1].name, kind = god.isMajorGod and "major" or "minor",
					current = saved[key] == id or nil, gain = gain, unsupported = unsupported(god) }
			end
		end
	end)
	input.pantheonMajorGod, input.pantheonMinorGod = saved.pantheonMajorGod, saved.pantheonMinorGod
	if not ok then
		error(err, 0)
	end
	return U.rankResult(ctx, rows, 40, { current = { major = saved.pantheonMajorGod, minor = saved.pantheonMinorGod },
		note = "gain = the stat change from switching that slot (major or minor) to the god with every soul upgraded; "
			.. "unsupported = soul lines PoB does not calculate. Apply with set_character(pantheon_major=..., pantheon_minor=...)." })
end

return M
