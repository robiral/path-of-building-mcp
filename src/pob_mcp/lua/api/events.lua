-- Numbers for lines that act when you use a skill, warcry, guard skill or flask, or are hit, from the build's pools,
-- use rates and the damage it takes.
local U = POBMCP.util
local M = {}

local function round(value)
	return value and U.round(value, 2)
end

local function mainIs(skillType)
	local env = U.env()
	local skill = env and env.player and env.player.mainSkill
	return skill ~= nil and skill.skillTypes[skillType] == true
end

-- WHY: PoB's Speed output is the main skill's uses (attacks or casts) per second, the only use rate it calculates.
local function perSecond(out, perUse, skillType, kind, lines)
	local values = { perUse = round(perUse) }
	if skillType and not mainIs(skillType) then
		return { values = values, how = "make " .. kind .. " skill the main skill (set_main_skill) to get a rate per second" }
	end
	local rate = perUse * (out.Speed or 0)
	values.usesPerSecond, values.perSecond = round(out.Speed), round(rate)
	local mods = {}
	for _, line in ipairs(lines) do
		table.insert(mods, string.format(line, rate))
	end
	return { customMod = table.concat(mods, "\n"), values = values,
		how = "amount per use x the main skill's uses per second (PoB's Speed); add the custom mod while that skill is "
			.. "used continuously" }
end

local function cooldownRate(skillType)
	local rate, names = 0, {}
	for _, skill in ipairs(U.env().player.activeSkillList) do
		local cooldown = skill.skillTypes[skillType] and calcSkillCooldown(skill.skillModList, skill.skillCfg, skill.skillData)
		if cooldown and cooldown > 0 then
			rate = rate + 1 / cooldown
			table.insert(names, skill.activeEffect.grantedEffect.name)
		end
	end
	return rate, names
end

local function onCooldown(perUse, skillType, kind, line)
	local rate, names = cooldownRate(skillType)
	if #names == 0 then
		return { values = { perUse = round(perUse) }, how = "add a " .. kind .. " to the build (add_skill_group) to get a rate" }
	end
	return { customMod = string.format(line, perUse * rate),
		values = { perUse = round(perUse), skills = names, usesPerSecond = round(rate), perSecond = round(perUse * rate) },
		how = "amount per use x uses per second when every " .. kind .. " in the build is used on cooldown (PoB's own "
			.. "cooldowns)" }
end

-- WHY: PoB's TotalDPS counts Speed x dpsMultiplier hits per second (Double Strike's two hits, projectiles set to hit),
-- each landing with HitChance.
function U.hitsPerSecond(out)
	local env = U.env()
	local skill = env and env.player and env.player.mainSkill
	local perUse = skill and skill.skillData.dpsMultiplier or 1
	return (out.Speed or 0) * (out.HitChance or 100) / 100 * perUse
end

local hitsPerSecond = U.hitsPerSecond

-- poedb: Garb of the Ephemeral is the only source of Divine Charges (+10 maximum); reaching the maximum grants Divinity
-- for 10 seconds and removes the charges, which build again meanwhile, so Divinity is up 10 s of every refill.
local DIVINE_CHARGES, DIVINITY_SECONDS = 10, 10

local function divineCharges(out)
	local hits = hitsPerSecond(out)
	if hits <= 0 then
		return { how = "make a skill that hits the main skill (set_main_skill) to get its charge rate" }
	end
	local uptime = math.min(1, DIVINITY_SECONDS * hits / DIVINE_CHARGES)
	local result = { values = { hitsPerSecond = round(hits), secondsToMaximumCharges = round(DIVINE_CHARGES / hits),
			divinityUptime = round(uptime) },
		how = "a charge per hit of the main skill (PoB's Speed x HitChance x hits per use); Divinity lasts 10 s from each "
			.. "refill of the 10 charges, so it is up 10 s of every refill time" }
	if uptime >= 1 then
		result.config = { buffDivinity = true }
	else
		result.customMod = string.format("%d%% more Elemental Damage\n%d%% less Elemental Damage taken",
			math.floor(75 * uptime + 0.5), math.floor(25 * uptime + 0.5))
		result.how = result.how .. "; the custom mod is PoB's Divinity (75% more Elemental Damage, 25% less taken) "
			.. "averaged over that uptime"
	end
	return result
end

local function lastBreath(out, percent)
	local cost = out.ManaCost or 0
	if cost <= 0 then
		return { how = "make a skill with a mana cost the main skill (set_main_skill); Last Breath scales with it" }
	end
	local life = percent / 100 * cost
	return { customMod = string.format("Regenerate %.1f Life per second", life),
		values = { manaCost = round(cost), lifePerSecond = round(life) },
		how = "poedb: Last Breath recovers this share of the last skill's mana cost as life per second for 4 seconds and "
			.. "ends when you are hit; add the custom mod for the flask's effect while the main skill is used at least "
			.. "every 4 seconds" }
end

local function upfrontShield(out)
	local cost = (out.ManaCost or 0) + (out.LifeCost or 0) + (out.ESCost or 0)
	local result = perSecond(out, cost / 3, SkillType.Spell, "a spell", { "Regenerate %.1f Energy Shield per second" })
	if result.customMod then
		result.how = "every third cast gives back its upfront cost (PoB's ManaCost + LifeCost + ESCost) as Energy Shield, "
			.. "so a third of it per cast x the main spell's casts per second"
	end
	return result
end

local function coruscating(out, seconds)
	local removed = math.max((out.Life or 0) - 1, 0)
	local result = { values = { lifeRemovedPerUse = round(removed) },
		how = "each use takes Life down to 1, so it removes maximum Life - 1 from full" }
	if seconds then
		result.values.energyShieldPerSecond = round(removed / seconds)
		result.customMod = string.format("Regenerate %.1f Energy Shield per second", removed / seconds)
		result.how = result.how .. string.format(" and regenerates that as Energy Shield over %d seconds (the custom mod "
			.. "for that window)", seconds)
	end
	return result
end

local function perEvent(pool, poolName, event)
	return function(out, percent)
		local maximum = (pool == "MinionLife" and (out.Minion and out.Minion.Life) or out[pool]) or 0
		return { values = { perEvent = round(percent / 100 * maximum), [poolName] = round(maximum) },
			how = string.format("%g%% of this build's maximum %s each %s; PoB has no rate for that event, so multiply by "
				.. "how often it happens for a rate", percent, poolName, event) }
	end
end

local ENEMY_DAMAGE_TYPES = { "Physical", "Lightning", "Cold", "Fire", "Chaos" }

local function monsterSpread()
	local counts, spread, most = {}, 0, 0
	for _, monster in pairs(data.spectres) do
		local value = monster.damageSpread
		if value then
			counts[value] = (counts[value] or 0) + 1
			if counts[value] > most then
				spread, most = value, counts[value]
			end
		end
	end
	return spread, most
end

-- WHY: a monster hit rolls uniformly between base x (1 - spread) and base x (1 + spread) (PoB rolls minion hits the same
-- way); keeping the worse of two rolls averages base x (1 - spread/3), the better base x (1 + spread/3).
local function enemyLuck(sign, types)
	return function(out)
		local spread, monsters = monsterSpread()
		local factor = 1 + sign * spread / 3
		local result = { values = { monsterDamageSpread = spread, monstersWithThatSpread = monsters,
				enemyHitDamageMultiplier = U.round(factor, 4) },
			how = string.format("poedb: Lucky rolls twice and keeps the better, Unlucky the worse; PoB's monster data rolls "
				.. "most monster hits within +-%g%%, so the average enemy hit becomes x%.4f", spread * 100, factor) }
		if out then
			local tab = U.build().configTab
			local input, placeholder = tab.configSets[tab.activeConfigSetId].input, tab.placeholder
			result.config = {}
			for _, damageType in ipairs(types) do
				local var = "enemy" .. damageType .. "Damage"
				local current = tonumber(input[var]) or tonumber(placeholder[var])
				if current and current > 0 then
					result.config[var] = round(current * factor)
				end
			end
			result.how = result.how .. "; config scales the configured enemy hit damage by that (set it while the "
				.. "line's condition holds)"
		end
		return result
	end
end

local REFLECT = "PoB calculates no reflected damage; this is dealt to the attacker each time the line's event happens, "
	.. "before the attacker's mitigation"

local function reflected(_, low, high, damageType)
	return { values = { perEvent = round((low + high) / 2), minimum = low, maximum = high, damageType = damageType },
		how = REFLECT }
end

U.addGapEstimates({
	{ "^Damage of Enemies Hitting you is Unlucky", false, enemyLuck(-1, ENEMY_DAMAGE_TYPES), static = true },
	{ "^Physical Damage of Enemies Hitting you is Unlucky", false, enemyLuck(-1, { "Physical" }), static = true },
	{ "^Damage of Hits against you is Lucky$", false, enemyLuck(1, ENEMY_DAMAGE_TYPES), static = true },
	{ "^Lightning Damage of Enemies Hitting you is Lucky$", false, enemyLuck(1, { "Lightning" }), static = true },
	{ "^Four seconds after each Hit you take, lose Life equal to (%d+)%% of the Damage taken from that Hit$", false,
		function(_, percent)
			return { values = { lifeLostPerDamageTaken = 1 + percent / 100 },
				how = string.format("each hit costs its damage now and %d%% of it again as Life 4 seconds later, so over "
					.. "more than 4 seconds you lose lifeLostPerDamageTaken x the hit damage PoB shows taken; PoB's "
					.. "maximum hit is right (the loss comes later), its sustained damage taken is that much too low",
					percent) }
		end, static = true },
	{ "^Reflects (%d+) (%a+) Damage to [%a ]*Attackers", false, function(_, amount, damageType)
		return reflected(nil, amount, amount, damageType)
	end, static = true },
	{ "^Reflects (%d+) to (%d+) (%a+) Damage to [%a ]*Attackers", false, reflected, static = true },
	{ "^(%d+)%% of Melee Physical Damage taken reflected to Attacker$", false, function(out, percent)
		local taken = out.PhysicalTakenHit or 0
		return { values = { physicalTakenPerHit = round(taken), perHit = round(percent / 100 * taken) },
			how = REFLECT .. "; the share of the physical damage PoB says you take from the configured enemy hit "
				.. "(Configuration enemy damage)" }
	end },
	{ "^Lose (%d+) Mana when you use a Skill$", false, function(out, mana)
		local result = { customMod = string.format("Skills Cost +%d Mana", mana), values = { perUse = mana },
			how = "a flat loss on every skill use that cost modifiers do not change; PoB counts 'Skills Cost +N Mana' the "
				.. "same way (added after cost multipliers), though a real cost also stops a skill you cannot pay for" }
		if out then
			result.values.usesPerSecond, result.values.perSecond = round(out.Speed), round(mana * (out.Speed or 0))
		end
		return result
	end, static = true },
	{ "^Lose (%d+)%% of Mana when you use an Attack Skill$", false, function(out, percent)
		return perSecond(out, percent / 100 * (out.Mana or 0), SkillType.Attack, "an attack", { "Lose %.1f Mana per second" })
	end },
	{ "^Lose (%d+)%% of Life and Energy Shield when you use a Chaos Skill$", false, function(out, percent)
		local result = perSecond(out, percent / 100 * (out.Life or 0), SkillType.Chaos, "a chaos",
			{ "Lose %.1f Life per second" })
		local shield = percent / 100 * (out.EnergyShield or 0) * (out.Speed or 0)
		if result.customMod and shield > 0 then
			result.customMod = result.customMod .. string.format("\nLose %.1f Energy Shield per second", shield)
			result.values.energyShieldPerSecond = round(shield)
		end
		return result
	end },
	{ "^Sacrifice (%d+)%% of your Life when you Use or Trigger a Spell Skill$", false, function(out, percent)
		local life = percent / 100 * (out.Life or 0)
		local result = perSecond(out, life, SkillType.Spell, "a spell", { "Lose %.1f Life per second" })
		result.customMod = string.format("Spell Skills Cost +%d Life", math.floor(life + 0.5))
		result.how = "a share of current Life (of maximum Life when full) on every spell use; PoB counts it as a life cost "
			.. "added after cost multipliers ('Spell Skills Cost +N Life'), and perSecond is that x the main spell's uses"
		return result
	end },
	{ "^(%d+)%% chance to Recover (%d+)%% of Mana when you use a Skill", false, function(out, chance, percent)
		return perSecond(out, chance / 100 * percent / 100 * (out.Mana or 0), nil, "a",
			{ "Regenerate %.1f Mana per second" })
	end },
	{ "^Recover (%d+)%% of Life when you use a Warcry$", false, function(out, percent)
		return onCooldown(percent / 100 * (out.Life or 0), SkillType.Warcry, "warcry", "Regenerate %.1f Life per second")
	end },
	{ "^Recover (%d+)%% of Mana over %d+ seconds? when you use a Guard Skill$", false, function(out, percent)
		return onCooldown(percent / 100 * (out.Mana or 0), SkillType.Guard, "guard skill", "Regenerate %.1f Mana per second")
	end },
	{ "^Recover (%d+)%% of Life on use$", false, perEvent("Life", "life", "flask use") },
	{ "^Recover (%d+)%% of Life when you use a [%a ]*Flask$", false, perEvent("Life", "life", "flask use") },
	{ "^Removes (%d+)%% of Life when Used$", false, perEvent("Life", "life", "flask use") },
	{ "^You take (%d+)%% of your maximum Life as Chaos Damage on use$", false, perEvent("Life", "life", "flask use") },
	{ "^Removes (%d+)%% of your maximum Energy Shield on use$", false,
		perEvent("EnergyShield", "energyShield", "flask use") },
	{ "^Recover (%d+)%% of Life when Supported Skills Cull an Enemy$", false, perEvent("Life", "life", "cull") },
	{ "^Recover (%d+)%% of Energy Shield over %d+ seconds? when you take Physical Damage from an Enemy Hit$", false,
		perEvent("EnergyShield", "energyShield", "enemy hit that deals physical damage") },
	{ "^Regenerate (%d+)%% Life over one second when hit", false, perEvent("Life", "life", "hit taken") },
	{ "^Minions Recover (%d+)%% of Life on Minion Death$", false, perEvent("MinionLife", "minionLife", "minion death") },
	{ "^Allies within [%d%.]+ metres Recover (%d+)%% of your Maximum Life when you Die$", false,
		perEvent("Life", "life", "death, for each ally") },
	{ "^Supported Skills Sacrifice all but (%d+)%% of your maximum Life and Energy Shield on Use$", false,
		function(out, kept)
			local share = 1 - kept / 100
			return { values = { lifePerUse = round(share * (out.Life or 0)),
					energyShieldPerUse = round(share * (out.EnergyShield or 0)) },
				how = string.format("each use takes you down to %d%% of maximum Life and Energy Shield, losing up to "
					.. "these amounts from full", kept) }
		end },
	{ "^Every ([%d%.]+) seconds, Recover 1 Life for every ([%d%.]+) Life Recovery per second from Regeneration$", false,
		function(out, interval, step)
			local regen = out.LifeRegen or 0
			local perSecond = regen / step / interval
			return { customMod = string.format("Regenerate %.1f Life per second", perSecond),
				values = { lifeRegenPerSecond = round(regen), perEvent = round(regen / step), perSecond = round(perSecond) },
				how = string.format("every %g seconds you recover (regeneration per second / %g) Life, averaged per second; "
					.. "the custom mod adds it as regeneration", interval, step) }
		end },
	{ "^Gain a Divine Charge on Hit$", false, divineCharges },
	{ "^%+%d+ to maximum Divine Charges$", false, divineCharges },
	{ "^Maximum Bitterblood is equal to your Maximum Life$", false, function(out)
		local perSecond = (out.LifeCost or 0) * (out.Speed or 0)
		return { values = { maximumBitterblood = round(out.Life), bitterbloodPerSecond = round(perSecond),
				secondsToMaximum = perSecond > 0 and round(out.Life / perSecond) or nil },
			how = "Bitterblood is gained equal to Life spent (poedb), so the main skill's Life cost x uses per second fills "
				.. "it up to maximum Life" }
	end },
	{ "^Maximum Baryatic Tension is equal to (%d+)%% of maximum Life$", false, function(out, percent)
		return { values = { maximumBaryaticTension = round(out.Life * percent / 100) },
			how = "this share of PoB's maximum Life" }
	end },
	{ "^Grants Last Breath when you Use a Skill during Effect, for (%d+)%% of Mana Cost$", false, lastBreath },
	{ "^Spells cause you to gain Energy Shield equal to their Upfront$", false, upfrontShield },
	{ "^Cost every third time you Pay it$", false, upfrontShield },
	{ "^(%d+)%% chance to Restore your Ward on Hit$", false, function(out, chance)
		local restores = hitsPerSecond(out) * chance / 100
		return { values = { ward = round(out.Ward or 0), restoresPerSecond = round(restores) },
			how = "chance x the main skill's hits per second (PoB's Speed x HitChance x hits per use); each restore refills "
				.. "PoB's Ward" }
	end },
	{ "^Restores Ward on use$", false, function(out)
		return { values = { wardRestoredPerUse = round(out.Ward or 0),
				wardRechargeDelaySeconds = round(out.WardRechargeDelay) },
			how = "the flask refills Ward to PoB's maximum Ward at once, instead of after Ward's recharge delay once broken" }
	end },
	{ "^Removes all but one Life on use$", false, function(out)
		return coruscating(out)
	end },
	{ "^Removed life is Regenerated as Energy Shield over (%d+) seconds$", false, coruscating },
	{ "^Grants Malachai's Endurance, Frenzy and Power for (%d+) seconds each, in sequence$", false, function(_, seconds)
		return { values = { uptimeEach = round(1 / 3), cycleSeconds = 3 * seconds },
			how = "the three buffs take turns, so each is up a third of the time; scale its effect by that" }
	end, static = true },
	{ "^Gain (%d+) Valour when you Warcry, if able$", false, function(_, valour)
		local rate, names = cooldownRate(SkillType.Warcry)
		if #names == 0 then
			return { values = { perWarcry = valour }, how = "add a warcry to the build (add_skill_group) to get a rate" }
		end
		return { values = { perWarcry = valour, warcries = names, warcriesPerSecond = round(rate),
				valourPerSecond = round(valour * rate) },
			how = "valour per warcry x warcries per second with every warcry used on PoB's cooldown" }
	end },
	{ "^Gain a Void Charge every ([%d%.]*) ?seconds?$", false, function(out, interval)
		local charges = 1 / (tonumber(interval) or 1)
		local values = { voidChargesPerSecond = round(charges) }
		if mainIs(SkillType.Attack) then
			values.attacksPerSecond, values.voidShotsPerSecond = round(out.Speed), round(math.min(out.Speed or 0, charges))
		end
		return { values = values, how = "each arrow fired with a non-triggered skill consumes a charge to trigger Void Shot, "
			.. "so Void Shots per second are the main attack's rate capped by the charge rate" }
	end },
	{ "^Gain (%d+)%% increased Area of Effect for (%d+) seconds after Spending a total of (%d+) Mana$", false,
		function(out, increase, seconds, mana)
			local spent = (out.ManaCost or 0) * (out.Speed or 0)
			local uptime = math.min(1, seconds * spent / mana)
			return { customMod = string.format("%d%% increased Area of Effect", math.floor(increase * uptime + 0.5)),
				values = { manaSpentPerSecond = round(spent), uptime = round(uptime) },
				how = "the main skill's mana cost x uses per second fills the total; the buff lasts its seconds from "
					.. "each fill, so its uptime is min(1, seconds x mana per second / total) and the custom mod averages it" }
		end },
	{ "^Gain (%d+) Momentum when you Use a Supported Skill$", true, function(out, perUse)
		local env = U.env()
		local skill = env.player.mainSkill
		local maximum = skill.skillModList:Sum("BASE", skill.skillCfg, "MomentumStacksMax")
		local usesPerCycle = maximum / perUse
		return { values = { maximumMomentum = maximum,
				pobAverageMomentum = env.player.modDB:Sum("BASE", nil, "Multiplier:MomentumStacks"),
				usesPerSecond = round(out.Speed), swiftnessPerSecond = usesPerCycle > 0 and round((out.Speed or 0) / usesPerCycle) },
			how = "PoB already averages the Momentum stacks (MomentumStacks in Configuration overrides it); each time this "
				.. "many uses reach the maximum, Momentum resets and Swiftness is granted" }
	end },
	{ "^Gain (%d+) Vaal Souls? per second$", false, function(out, souls)
		local cycle = (out.SoulGainPreventionDuration or 0) + (out.SoulCost or 0) / souls
		if cycle <= 0 then
			return { values = { soulsPerSecond = souls }, how = "make a Vaal skill the main skill (set_main_skill) for its "
				.. "uses per minute from this soul rate" }
		end
		return { values = { soulsPerSecond = souls, soulCost = out.SoulCost,
				soulGainPreventionSeconds = round(out.SoulGainPreventionDuration), secondsPerUse = round(cycle),
				usesPerMinute = round(60 / cycle), uptime = out.Duration and round(math.min(1, out.Duration / cycle)) },
			how = "after each use no souls are gained for PoB's Soul Gain Prevention, then the soul cost refills at this "
				.. "rate (souls from kills come on top); uptime is the skill's duration over that cycle" }
	end },
	{ "^When a Minion within %d+ metres dies, gain Rotten Bulwark equal to (%d+)%% of its maximum Life$", false,
		perEvent("MinionLife", "minionLife", "nearby minion death") },
	{ "^Every (%d+) seconds, gain one of the following for (%d+) seconds:$", false, function(_, interval, seconds)
		return { values = { options = 6, uptimeEach = round(seconds / interval / 6) },
			how = "one of Bound Fate's six effects is picked for each window, so on average each is up a sixth of the "
				.. "time; scale each effect by that" }
	end, static = true },
	{ "^Explosion deals Base Fire Damage equal to (%d+)%% of the Monster's maximum Life$", false, function(_, percent)
		local level = math.min(U.env().enemyLevel, #data.monsterLifeTable)
		local life = data.monsterLifeTable[level] * (data.mapLevelLifeMult[level] or 1)
		return { values = { enemyLevel = level, normalMonsterLife = round(life),
				explosionBaseFireDamage = round(percent / 100 * life) },
			how = "PoB's life of a normal monster at the enemy level (monsterLifeTable x map level life multiplier); magic, "
				.. "rare and unique monsters have more life and larger explosions" }
	end },
})

return M
