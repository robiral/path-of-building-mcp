-- Numbers for lines that set how many minions or damaging instances a skill keeps up, from the main skill's output,
-- and the Configuration that casts a skill on Frostbolt projectiles.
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

local function perUse(noun, perCount)
	return function(out, count)
		local hits = count * perCount
		local hit = out.AverageDamage or 0
		return { values = { [noun .. "sPerUse"] = hits, damagePerHit = round(hit),
				damagePerUseIfAllHitOneTarget = round(hit * hits) },
			how = "PoB calculates one " .. noun .. "'s hit (its average damage, hit chance included); one use spreads them "
				.. "in a spiral around you or the target, so all of them hitting one enemy is the upper bound" }
	end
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

local function constantStat(skill, name)
	for _, entry in ipairs(skill.activeEffect.grantedEffect.constantStats or {}) do
		if entry[1] == name then
			return entry[2]
		end
	end
	return 0
end

local function dominatedSentinels(out, chance)
	local maximum = constantStat(U.env().player.mainSkill, "base_max_number_of_dominated_normal_monsters")
	local rate = U.hitsPerSecond(out) * chance / 100
	local sentinels = math.min(maximum, rate * (out.DurationSecondary or 0))
	local values = { sentinelsPerSecond = round(rate), sentinelSeconds = round(out.DurationSecondary),
		maximumNormalSentinels = maximum, averageSentinels = round(sentinels) }
	local each = out.Minion and out.Minion.TotalDPS
	if each and isMinion(nil, "AxisEliteSoldierDominatingBlow") then
		values.dpsPerSentinel, values.dpsOfAllSentinels = round(each), round(each * sentinels)
	end
	return { values = values, how = "while you hit a Unique enemy, each hit (PoB's hit rate) has this chance to summon a "
		.. "normal Sentinel that lasts the skill's secondary duration, up to the gem's maximum of normal Sentinels" }
end

-- WHY: while you cast continuously at PoB's cast rate, each cast summons 1 + chance spirits on average that last the
-- skill's duration, so the spirits alive are casts x spirits per cast x duration (Little's law), up to the limit.
local function extraRagingSpirits(out, chance)
	local perCast, limit = 1 + chance / 100, out.ActiveMinionLimit or 0
	local alive = math.min(limit, (out.Speed or 0) * perCast * (out.Duration or 0))
	local values = { spiritsPerCast = perCast, castsPerSecond = round(out.Speed), spiritSeconds = round(out.Duration),
		maximumSpirits = limit, spiritsWhileCasting = round(alive) }
	local each = out.Minion and out.Minion.TotalDPS
	if each then
		values.dpsPerSpirit, values.dpsWhileCasting = round(each), round(each * alive)
	end
	return { values = values, how = "PoB calculates one spirit; casting without pause at PoB's cast rate keeps "
		.. "spiritsWhileCasting alive (fewer between casts), each dealing dpsPerSpirit" }
end

local function bladeTrap(out, rotations)
	local hits = 2 * rotations
	return { values = { rotations = rotations, hitsPerTrap = hits, damagePerTrap = round(hits * (out.AverageDamage or 0)),
			dpsAtThrowRate = round(hits * (out.TotalDPS or 0)) },
		how = "two blades circle the trap and each hits an enemy in its path once per rotation, so while the enemy stays "
			.. "in the circle a trap deals 2 x rotations x PoB's average damage (hit chance included); PoB counts one hit "
			.. "per throw" }
end

local function barrageEnds(out, extra)
	local skill = U.env().player.mainSkill
	local added = 2 * extra
	if not (out.ProjectileCount and skill.activeEffect.grantedEffect.name:find("^Barrage")) then
		return { values = { extraProjectilesPerSequence = added },
			how = "make Barrage the main skill (set_main_skill) for the sequence's damage" }
	end
	local each = (out.TotalDPS or 0) / (skill.skillData.dpsMultiplier or 1)
	return { values = { projectilesPerSequence = out.ProjectileCount, extraProjectilesPerSequence = added,
			dpsPerProjectile = round(each), dpsIfAllHitOneTarget = round(each * (out.ProjectileCount + added)) },
		how = "the first and final shots each fire this many more projectiles, so a sequence fires PoB's projectile "
			.. "count + 2 x this; PoB's 'All Projectiles' part counts every projectile of the sequence hitting" }
end

-- SAFETY: PoB reads addMinionList only from supports, so the summon skill gets that list as its minion list for one
-- misc calculation and has it restored even when that throws.
local function grantedMinionOutput(skill)
	local granted = skill.activeEffect.grantedEffect
	local previous = granted.minionList
	granted.minionList = granted.addMinionList
	local ok, result = pcall(function()
		return U.build().calcsTab:GetMiscCalculator()({}, false)
	end)
	granted.minionList = previous
	if not ok then
		error(result)
	end
	return result
end

local function livingLightning(out, attacks)
	local skill = U.env().player.mainSkill
	if skill.activeEffect.grantedEffect.name ~= "Summon Living Lightning" then
		return { values = { attacksPerMinion = attacks }, how = "make Summon Living Lightning (in the supported skill's "
			.. "group) the main skill (set_main_skill skill=...) for its minion's damage" }
	end
	local perAttack = (grantedMinionOutput(skill).Minion or {}).AverageDamage or 0
	local perSummon = constantStat(skill, "living_lightning_number_of_minions_to_spawn")
	local summons = (out.Cooldown or 0) > 0 and 1 / out.Cooldown or 0
	return { values = { damagePerAttack = round(perAttack), damagePerMinion = round(attacks * perAttack),
			minionsPerSummon = perSummon, maxSummonsPerSecond = round(summons),
			dpsIfSummonedOnCooldown = round(summons * perSummon * attacks * perAttack) },
		how = "PoB has the Living Lightning minion but never creates it for this skill (it reads addMinionList only from "
			.. "supports), so its damage comes from one calculation with that minion; each minion attacks this many times, "
			.. "and the summon triggers at most once per cooldown when the supported skill hits with lightning" }
end

-- SAFETY: the main group's selected skill changes only for one misc calculation and is restored even when that throws.
local function groupSkillOutput(name)
	local build = U.build()
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	for index, skill in ipairs(group and group.displaySkillList or {}) do
		if skill.activeEffect.grantedEffect.name == name then
			if skill.skillFlags and skill.skillFlags.disable then
				return nil, index, U.clean(skill.disableReason or "disabled")
			end
			local previous = group.mainActiveSkill
			group.mainActiveSkill = index
			local ok, result = pcall(function()
				return build.calcsTab:GetMiscCalculator()({}, false)
			end)
			group.mainActiveSkill = previous
			if not ok then
				error(result)
			end
			return result, index
		end
	end
end

local function grantedSkill(name)
	return function()
		local result, index, disabled = groupSkillOutput(name)
		if disabled then
			return { values = { grantedSkill = name, skillIndex = index }, how = "PoB disables " .. name .. " here: " .. disabled }
		end
		if not result then
			return { how = "PoB adds " .. name .. " to the supported skill's group; make that group the main skill "
				.. "(set_main_skill) for its numbers" }
		end
		return { values = { grantedSkill = name, skillIndex = index, usesPerSecond = round(result.Speed),
				grantedSkillDPS = round(result.TotalDPS), averageDamage = round(result.AverageDamage),
				minionDPS = round(result.Minion and result.Minion.TotalDPS) },
			how = "PoB already calculates " .. name .. ", trigger rate included, as a skill of the supported skill's group; "
				.. "set_main_skill skill='" .. name .. "' shows its breakdown" }
	end
end

local function bowAttackTrigger(out, chance, cooldown)
	local skill = U.env().player.mainSkill
	local tick = data.misc.ServerTickRate
	local rounded = math.ceil(cooldown * tick) / tick
	local bow = skill.skillTypes[SkillType.Attack] and bit.band(skill.skillCfg.flags, ModFlag.Bow) > 0
	if not (bow and (out.Speed or 0) > 0) then
		return { values = { triggerChance = chance, cooldownSeconds = round(rounded) },
			how = "make the bow attack that triggers the spell the main skill (set_main_skill) for its trigger rate" }
	end
	local interval = 1 / out.Speed
	-- WHY: attacks inside the cooldown cannot trigger, then each later attack triggers with the chance, so the mean
	-- time between triggers is the attacks spent on cooldown plus the expected attacks until a success.
	local attacks = math.ceil(rounded / interval) - 1 + 100 / chance
	return { values = { attacksPerSecond = round(out.Speed), triggerChance = chance, cooldownSeconds = round(rounded),
			triggersPerSecond = round(1 / (attacks * interval)) },
		how = "PoB does not trigger the socketed spell for this chance variant; the cooldown is rounded up to server ticks "
			.. "as PoB does (before cooldown recovery), and each attack after it triggers with the chance" }
end

-- WHY: PoB's 'Cast on Frostbolt?' option is how it applies a skill's cast-on-Frostbolt modifiers, and only Frostbolt
-- projectiles in the build can be cast on.
local function castOnFrostbolt(var)
	return function(_, most)
		local env = U.env()
		for _, skill in ipairs(env and env.player.activeSkillList or {}) do
			if skill.activeEffect.grantedEffect.name:find("^Frostbolt") then
				return { config = { [var] = true }, values = { frostboltsPerCast = most },
					how = "with Frostbolt in the build this skill is cast on its projectiles: apply config (set_config) so "
						.. "PoB uses the skill's cast-on-Frostbolt modifiers; an enemy inside several of the up to "
						.. "frostboltsPerCast areas is hit by each, which PoB does not count" }
			end
		end
		return { how = "add Frostbolt (add_skill_group) to cast this skill on its projectiles; PoB's 'Cast on Frostbolt?' "
			.. "option then applies the skill's cast-on-Frostbolt modifiers" }
	end
end

U.addGapEstimates({
	{ "^Can expand from up to (%d+) Frostbolt Projectiles$", false, castOnFrostbolt("iceNovaCastOnFrostbolt") },
	{ "^Can explode from up to (%d+) Frostbolt Projectiles$", false, castOnFrostbolt("vortexCastOnFrostbolt") },
	{ "^(%d+)%% chance to Trigger a Socketed Spell when you Attack with a Bow, with a ([%d%.]+) second Cooldown$", false,
		bowAttackTrigger },
	{ "^Supported Attacks Trigger Windburst on Hit", false, grantedSkill("Windburst") },
	{ "^This Skill is Triggered by Supported Attack Skills$", false, grantedSkill("Windburst") },
	{ "^This Skill is Triggered when a Supported Skill deals Lightning Damage with a Hit$", false,
		grantedSkill("Summon Living Lightning") },
	{ "^Trigger Summon Living Lightning when a Supported$", false, grantedSkill("Summon Living Lightning") },
	{ "^Supported Skills Trigger Kinetic Flux on Critical Strike$", false, grantedSkill("Kinetic Flux") },
	{ "^Supported Offerings Trigger Summon Hiveborn when used$", false, grantedSkill("Summon Hiveborn") },
	{ "^This Skill is Triggered when Projectiles from Kinetic Rain explode$", false, grantedSkill("Kinetic Anomaly") },
	{ "^Living Lightning Minions Attack (%d+) times? before dissipating$", false, livingLightning },
	{ "^(%d+)%% Chance to Summon a Normal Sentinel of Dominance on Hitting$", true, dominatedSentinels },
	{ "^(%d+)%% chance to summon an extra Minion$", true, extraRagingSpirits },
	{ "^The first and final shots of the sequence fire (%d+) additional Projectiles simultaneously$", true, barrageEnds },
	{ "^With at least 40 Dexterity in Radius, Barrage fires an additional (%d+) projectiles simultaneously on the first "
		.. "and final attacks$", false, barrageEnds },
	{ "^Rotates (%d+) times?$", true, bladeTrap },
	{ "^Rotates %+(%d+) times? if Dual Wielding$", true, function(out, extra)
		if not U.env().player.modDB.conditions.DualWielding then
			return { values = { extraRotations = 0 }, how = "applies only while dual wielding, which this build is not" }
		end
		local result = bladeTrap(out, extra)
		result.how = "while dual wielding, each extra rotation adds 2 hits per trap: " .. result.how
		return result
	end },
	{ "^Lightning strikes (%d+) targets? within [%d%.]+ metres?$", true,
		partCount("Area Hit", "lightningTargets", "partDPSOnThatManyTargets") },
	{ "^Aura makes Smite strike %+(%d+) targets? with lightning$", false, function(out, count)
		if U.env().player.mainSkill.activeEffect.grantedEffect.name ~= "Smite" then
			return { values = { extraLightningTargets = count },
				how = "make Smite the main skill (set_main_skill) for its 'Area Hit' DPS on the extra target" }
		end
		return partCount("Area Hit", "lightningTargets", "partDPSOnThatManyTargets")(out, count)
	end },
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
	{ "^With at least 40 Dexterity in Radius, Animate Weapon can Animate up to (%d+) Ranged Weapons$", false,
		function(out, count)
			return minions(out, count, "Ranged Weapons", "AnimatedWeapon")
		end },
	{ "^(%d+) Bolts$", true, perUse("bolt", 1) },
	{ "^Fires (%d+) Projectiles in a spiral$", true, perUse("projectile", 1) },
	{ "^Fires (%d+) Projectiles in each of two mirrored spirals$", true, perUse("projectile", 2) },
	{ "^Fires (%d+) Shard Projectiles in a Spiral while flying, then ends$", true, perUse("shard", 1) },
	{ "^Holy Hammers cascade up to (%d+) times$", true,
		partCount("Other Hammers", "cascades", "partDPSIfEveryCascadeHits") },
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
