-- Numbers for lines that set how many minions or damaging instances a skill keeps up, from the main skill's output.
local U = POBMCP.util
local M = {}

local function round(value)
	return value and U.round(value, 2)
end

local HOW = "PoB calculates one instance; Full DPS (full_dps) multiplies a skill by its gem count, so give this gem "
	.. "count %d (update_skill_group gems=[{name, count}]) to add them up"

local RARITY = { normal = true, magic = true, rare = true, unique = true, summoned = true }

-- INVARIANT: the per-minion DPS belongs to the minion PoB is calculating, so every word of the line's minion name
-- (plurals and rarity aside) must be in that minion's name; a skill with several minion types otherwise gets the
-- wrong minion's numbers.
local function namesMinion(noun)
	local env = U.env()
	local data = env and env.minion and env.minion.minionData
	local name = data and data.name and data.name:lower()
	if not name then
		return false
	end
	for word in noun:lower():gmatch("%a+") do
		local single = word:gsub("ies$", "y"):gsub("s$", "")
		if #single >= 3 and not RARITY[single] and word ~= "of" and not name:find(single, 1, true) then
			return false
		end
	end
	return true
end

local function minions(out, count, noun)
	local each = out.Minion and out.Minion.TotalDPS
	if not (each and namesMinion(noun)) then
		return { values = { count = count },
			how = string.format(HOW, count) .. "; for its DPS make the skill main with this minion selected "
				.. "(set_main_skill minion=..., if list_skills shows PoB has it)" }
	end
	return { values = { count = count, dpsPerMinion = round(each), dpsOfAllMinions = round(each * count) },
		how = string.format(HOW, count) .. " (every minion attacking)" }
end

local function instances(out, count)
	return { values = { count = count, dpsPerInstance = round(out.TotalDPS),
			dpsIfAllHitOneTarget = round((out.TotalDPS or 0) * count) },
		how = string.format(HOW, count) .. "; all of them on one target is the upper bound" }
end

U.addGapEstimates({
	{ "^Maximum (%d+) Summoned (.+)$", true, minions },
	{ "^Maximum (%d+) (Raised Zombies)$", true, minions },
	{ "^Maximum (%d+) Ascended (Sentinels? of %a+)$", true, minions },
	{ "^Summons (%d+) (.+)$", true, minions },
	{ "^Summon (%d+) additional Skeletons with Summon Skeletons$", false, function(_, count)
		return { values = { additionalSkeletons = count }, how = string.format(HOW, count) .. " more on Summon Skeletons" }
	end },
	{ "^Animates up to (%d+) (Weapons)$", true, minions },
	{ "^Maximum (%d+) %a+ at a time$", true, instances },
	{ "^Maximum of (%d+) %a+ at a time$", true, instances },
	{ "^Maximum (%d+) Storms$", true, instances },
	{ "^Causes (%d+) Bursts$", true, instances },
	{ "^Each wave has (%d+) Bursts$", true, instances },
	{ "^Has (%d+) Flames$", true, instances },
	{ "^Call down (%d+) Holy Hammers per Hammerfall$", true, instances },
	{ "^Creates (%d+) Fissures$", true, instances },
	{ "^Creates (%d+) Bone Spires$", true, instances },
	{ "^Creates (%d+) Ashen Pillars$", true, instances },
})

return M
