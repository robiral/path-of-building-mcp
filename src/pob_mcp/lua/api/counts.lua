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

local function isMinion(noun, id)
	if not id then
		return namesMinion(noun)
	end
	local env = U.env()
	return env ~= nil and env.minion ~= nil and env.minion.type == id
end

local function minions(out, count, noun, id)
	local each = out.Minion and out.Minion.TotalDPS
	if not (each and isMinion(noun, id)) then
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

-- SAFETY: the main gem's skill part changes only for one misc calculation and is restored even when that throws.
local function partDPS(partName)
	return function(out)
		local skill = U.env().player.mainSkill
		local source = skill.activeEffect.srcInstance
		local index
		for i, part in ipairs(skill.activeEffect.grantedEffect.parts or {}) do
			if part.name == partName then
				index = i
			end
		end
		if not (index and source) then
			return { how = "PoB calculates this in the skill part '" .. partName .. "' of the skill that has it" }
		end
		local previous = source.skillPart
		source.skillPart = index
		local ok, result = pcall(function()
			return U.build().calcsTab:GetMiscCalculator()({}, false)
		end)
		source.skillPart = previous
		if not ok then
			error(result)
		end
		return { values = { skillPart = partName, partIndex = index, partDPS = round(result.TotalDPS),
				currentPartDPS = round(out.TotalDPS) },
			how = string.format("PoB already counts this in the skill part '%s' (PoB's DPS for it here); choose it with "
				.. "set_main_skill part=%d", partName, index) }
	end
end

local function partCount(partName, countKey, totalKey)
	local part = partDPS(partName)
	return function(out, count)
		local result = part(out)
		if result.values then
			result.values[countKey] = count
			result.values[totalKey] = round((result.values.partDPS or 0) * count)
		end
		return result
	end
end

U.addGapEstimates({
	{ "^Lightning strikes (%d+) targets? within [%d%.]+ metres?$", true,
		partCount("Area Hit", "lightningTargets", "partDPSOnThatManyTargets") },
	{ "^Wave causes Shockwaves from up to (%d+) Enemies in each Area$", true,
		partCount("Shockwaves", "shockwavesPerArea", "partDPSIfAllHitOneTarget") },
	{ "^With 40 Intelligence in Radius, Glacial Cascade has an additional Burst$", false, partDPS("Initial Bursts") },
	{ "^Maximum of (%d+) (Clones) that fire .+$", true, minions },
	{ "^Summon Skeletons cannot Summon more than (%d+) Skeleton Warriors?$", false, function(out, count)
		-- WHY: every Skeleton minion's name has "Skeleton" in it, so the warrior is told apart by PoB's id.
		return minions(out, count, "Skeleton Warriors", "RaisedSkeleton")
	end },
	{ "^Fires %d+ secondary Projectiles$", true, partDPS("Combined Average Projectiles") },
	{ "^Kinetic Blast creates %d+ additional explosions$", true, partDPS("Explosions") },
	{ "^Each Spore Pod fires %d+ Thorn Arrows$", true, partDPS("Thorn Arrows") },
	{ "^Causes (%d+) Waves$", true, instances },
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
	{ "^Creates (%d+) [Ff]issures?$", true, instances },
	{ "^Creates (%d+) Bone Spires$", true, instances },
	{ "^Creates (%d+) Ashen Pillars$", true, instances },
	{ "^Creates (%d+) additional Hands$", true, function(out, extra)
		return instances(out, extra + 1)
	end },
	{ "^Ongoing effect ends after (%d+) Aftershocks$", true, instances },
	{ "^With at least 40 Intelligence in Radius, Summon Skeletons can Summon up to (%d+) Skeleton Mages$", false,
		function(out, count)
			-- WHY: PoB's Skeleton Mage is the minion "RaisedSkeletonCaster" ("Summoned Skeleton Caster").
			return minions(out, count, "Skeleton Mages", "RaisedSkeletonCaster")
		end },
	{ "^(%d+)%% chance to detonate an additional corpse$", true, function(out, chance)
		local corpses = 1 + chance / 100
		return { values = { corpsesPerCast = round(corpses), dpsPerCorpse = round(out.TotalDPS),
				dpsIfAllHitOneTarget = round((out.TotalDPS or 0) * corpses) },
			how = "each cast detonates 1 + chance corpses on average; PoB calculates one, so all on one target is the "
				.. "upper bound" }
	end },
	{ "^Orb disappears after (%d+) Strikes$", true, function(out, strikes)
		local hit = out.AverageHit or out.AverageDamage or 0
		return { values = { strikesPerOrb = strikes, damagePerStrike = round(hit), damagePerOrb = round(hit * strikes),
				orbSeconds = (out.Speed or 0) > 0 and round(strikes / out.Speed) or nil },
			how = "each orb strikes at PoB's Speed until this many strikes, so one orb deals this many average hits" }
	end },
})

local INSTANCE_NOUNS = { "Fields?", "Tornados?", "orbs", "Spikes", "Anomalies", "Bone Spires", "Hands" }
local maximums = {}
for _, noun in ipairs(INSTANCE_NOUNS) do
	table.insert(maximums, { "^Maximum (%d+) " .. noun .. "$", true, instances })
end
U.addGapEstimates(maximums)

return M
