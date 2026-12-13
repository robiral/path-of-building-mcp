-- Numbers for lines that carry a skill's damage to more enemies (several targets, splash, spreading ailments) and for
-- totem life lines, from the main skill's single-target output.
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

local function targets(out, count)
	local each = out.TotalDPS or 0
	return { values = { targets = count, hitDPSPerTarget = round(each), hitDPSOnAPackOfThatSize = round(each * count) },
		how = "PoB calculates one target; each enemy in range up to this many takes the same hit, so a pack that size takes "
			.. "this many times the hit DPS (fewer enemies, fewer targets)" }
end

local SPLASH_STAT = "support_melee_splash_damage_+%_final_for_splash"

local function splashModifier()
	local env = U.env()
	local skill = env and env.player and env.player.mainSkill
	for _, effect in ipairs(skill and skill.effectList or {}) do
		local granted = effect.grantedEffect
		for index, stat in ipairs(granted.stats or {}) do
			local level = granted.levels[effect.level]
			if stat == SPLASH_STAT and level and level[index] then
				return level[index]
			end
		end
	end
	return 0
end

local function splash(out)
	local percent = splashModifier()
	local factor = 1 + percent / 100
	return { values = { splashHitDPSPerSurroundingEnemy = round((out.TotalDPS or 0) * factor),
			splashDamageMultiplier = round(factor) },
		how = "PoB calculates the struck target only; each enemy in the splash area takes the hit again at "
			.. (percent == 0 and "full damage" or string.format("%d%% %s damage", math.abs(percent), percent < 0 and "less"
				or "more")) .. " (the splash supports' modifier at their gem level)" }
end

local function meleeSplash(out)
	if not mainIs(SkillType.Melee) then
		return { how = "make a melee skill the main skill (set_main_skill) to get its splash damage" }
	end
	return splash(out)
end

local function spread(ignite, shock)
	return function(out)
		local values, missing = {}, {}
		if ignite then
			local dps = out.IgniteDPS or 0
			if dps > 0 then
				values.igniteDPSOnEachOtherEnemy = round(dps)
			else
				missing[#missing + 1] = "ignite DPS (give the main skill a chance to ignite)"
			end
		end
		if shock then
			local effect = out.CurrentShock or 0
			if effect > 0 then
				values.shockEffectOnEachOtherEnemy = round(effect)
			else
				missing[#missing + 1] = "shock (set_config enemy shocked, or a chance to shock)"
			end
		end
		local how = "PoB models one enemy; each other enemy in the radius gets the same ailment, so this adds to the pack"
		if #missing > 0 then
			how = how .. "; PoB gives the main skill no " .. table.concat(missing, " or ")
		end
		return { values = values, how = how }
	end
end

local function totems(out, fn)
	if not out.TotemLife then
		return { how = "make a totem skill the main skill (set_main_skill) to get its totems' life" }
	end
	return fn(out.TotemLife)
end

U.addGapEstimates({
	{ "^Hits up to (%d+) Enemies$", true, targets },
	{ "^Fires tendrils at up to (%d+) Targets?$", true, targets },
	{ "^Casts Lines at up to (%d+) Enemies$", true, targets },
	{ "^Throws Chains at up to (%d+) targets in range$", true, targets },
	{ "^Fires extra Projectiles at up to (%d+) surrounding Enemies$", true, targets },
	{ "^Call down Holy Hammers on up to (%d+) enemies struck$", true, targets },
	{ "^Fires up to (%d+) Arrows at different targets$", true, targets },
	{ "^(%d+) maximum Beam Targets?$", true, targets },
	{ "^Pulse has (%d+)%% increased Area of Effect per ([%d%.]+)s of Stun Duration, up to (%d+)%%$", true,
		function(out, increase, step, cap)
			local seconds = out.EnemyStunDuration or (out.MainHand and out.MainHand.EnemyStunDuration) or 0
			-- WHY: the epsilon keeps a duration that is an exact multiple of the step from flooring one step short.
			local area = math.min(cap, increase * math.floor(seconds / step + 1e-9))
			return { values = { enemyStunSeconds = round(seconds), pulseAreaIncrease = area },
				how = "the pulse comes when the hit stuns; each whole step of PoB's enemy stun duration (EnemyStunDuration) "
					.. "adds this increase, up to the cap, which widens the 'Pulse' part's area and changes no damage number" }
		end },
	{ "^Supported Skills deal %d+%% less Splash Damage to surrounding targets$", true, splash },
	{ "^Supported Skills deal Splash Damage to surrounding targets$", true, splash },
	{ "^Melee Strike Skills deal Splash Damage to surrounding targets$", false, meleeSplash },
	{ "^Ignites you inflict spread to other Enemies", false, spread(true) },
	{ "^Ignites you inflict during Effect spread to other Enemies", false, spread(true) },
	{ "^Ignites you inflict with this weapon spread to other Enemies", false, spread(true) },
	{ "^Ignites caused by Supported Skills spread to other Enemies", true, spread(true) },
	{ "^Shocks you inflict spread to other Enemies", false, spread(false, true) },
	{ "^Shocks you inflict during Effect spread to other Enemies", false, spread(false, true) },
	{ "^Elemental Ailments inflicted by Supported Skills spread to other enemies", true, spread(true, true) },
	{ "^Totems Regenerate ([%d%.]+)%% of Life per second$", false, function(out, percent)
		return totems(out, function(life)
			return { values = { totemLife = round(life), totemLifeRegenPerSecond = round(life * percent / 100) },
				how = "PoB calculates totem life but no totem regeneration" }
		end)
	end },
	{ "^Totems Reflect (%d+)%% of their maximum Life as Fire Damage to Enemies within [%d%.]+ metres when Hit$", false,
		function(out, percent)
			return totems(out, function(life)
				return { values = { totemLife = round(life), fireDamagePerHitOnATotem = round(life * percent / 100) },
					how = "PoB calculates no reflected damage; each hit on a totem deals this to enemies nearby" }
			end)
		end },
})

return M
