-- Numbers for lines that change how often one enemy is hit or how impales pay out: Spell Cascade's extra areas, Call
-- of Steel and the impale removal mastery, Steel Spirit's damage that grows with each Spectral Throw hit, and the
-- guaranteed critical strike on every fourth Retaliation skill.
local U = POBMCP.util
local M = {}

local function round(value)
	return value and U.round(value, 2)
end

local function extraAreas(count)
	return function(out)
		return { customMod = string.format("%d%% more Damage", count * 100),
			values = { hitsPerCastOnOneTarget = 1 + count, pobDPS = round(out.TotalDPS),
				dpsIfEveryAreaHits = round((out.TotalDPS or 0) * (1 + count)) },
			how = string.format("PoB counts the targeted area only; a target large enough to stand in all %d extra areas is hit "
				.. "%d times per cast (upper bound, as against a large boss): add the custom mod only for such a target and only "
				.. "while this is the main skill", count, 1 + count) }
	end
end

-- WHY: PoB's impale damage per hit is impaleStoredHitAvg x (ImpaleModifier - 1) over all stacks (the modifier is
-- stacks x stored damage), already weighted by impale chance and the enemy's physical damage reduction and combined
-- across both hands, as PoB's own ImpaleDPS uses it.
local function impale(out)
	local perHit = (out.impaleStoredHitAvg or 0) * ((out.ImpaleModifier or 1) - 1)
	if perHit > 0 then
		return perHit / out.ImpaleStacks, out.ImpaleStacks
	end
end

local NO_IMPALE = { how = "make a skill that impales the main skill (set_main_skill); the number of impales comes from "
	.. "the 'Impales on enemy' option (set_config)" }

local function payout(perStack, stacks)
	return perStack * stacks * (stacks + 1) / 2
end

local function callOfSteel(out, percent)
	local perStack, stacks = impale(out)
	if not perStack then
		return NO_IMPALE
	end
	local reflected = payout(perStack, stacks)
	return { values = { impales = stacks, impaleDamagePerHitEach = round(perStack), reflectedPerUseOnOneEnemy = round(reflected),
		addedByThisLine = round(reflected * percent / 100) },
		how = "poedb: Call of Steel reflects each removed impale's damage multiplied by the hits it has left; with the "
			.. "impales staggered at 1..n hits left that is damage per impale x n(n+1)/2 per enemy, which this line raises "
			.. "by its percent (with no other increase to reflected damage)" }
end

local function removal(out)
	local perStack, stacks = impale(out)
	if not perStack then
		return NO_IMPALE
	end
	return { values = { impales = stacks, impaleDamagePerHitEach = round(perStack), burstPerRemoval = round(payout(perStack, stacks)),
		sustainedChange = 0 },
		how = "the removing hit pays every impale's remaining hits at once (damage per impale x n(n+1)/2 with impales "
			.. "staggered at 1..n hits left); each impale still deals its damage once per hit it lasts, so sustained impale "
			.. "DPS does not change: the gain is burst, and damage the impales would lose to expiry or overkill" }
end

local function steelSpirit(_, percent)
	local skill = U.env().player.mainSkill
	if not (skill and skill.activeEffect.grantedEffect.name:find("^Spectral Throw")) then
		return { how = "make Spectral Throw the main skill (set_main_skill) to apply this line" }
	end
	local average = percent / 2
	return { customMod = string.format("%d%% increased Damage", math.floor(average)),
		values = { hitsOnOneTarget = 2, increasedOnSecondHit = percent, averageIncreased = average },
		how = "a Spectral Throw projectile hits a target going out and coming back, the second hit with this much more "
			.. "increased damage; the custom mod is the average of the two hits (exact for one target, needs 40 Dexterity "
			.. "allocated in the jewel's radius; projectiles that pierce other enemies first gain more)"
			.. (average % 1 > 0 and "; PoB's custom mods take whole percents, so it rounds the average down" or "") }
end

-- WHY: with the main skill as the only Retaliation skill you use, every fourth use crits for sure and the other three
-- roll PoB's crit chance, so a hit averages a quarter of the crit damage and three quarters of PoB's crit-weighted
-- damage (CritEffect = 1 - chance + chance x CritMultiplier, as PoB's own hit damage uses it).
local function guaranteedCrit(every)
	return function(out)
		local skill = U.env().player.mainSkill
		if not (skill and skill.skillTypes[SkillType.Retaliation]) then
			return { how = "make a Retaliation skill the main skill (set_main_skill) for its numbers" }
		end
		local effect, share = out.CritEffect or 1, 1 / every
		local multiplier = (share * (out.CritMultiplier or 1) + (1 - share) * effect) / effect
		return { values = { averageCritChance = round(share * 100 + (1 - share) * (out.CritChance or 0)),
				hitDamageMultiplier = U.round(multiplier, 3), pobDPS = round(out.TotalDPS),
				dpsWithGuaranteedCrits = round((out.TotalDPS or 0) * multiplier) },
			how = "hit damage only, while the main skill is the only Retaliation skill you use (others share the count); "
				.. "ailments that depend on critical strikes are not raised" }
	end
end

U.addGapEstimates({
	{ "^Every fourth Retaliation Skill you use always Critically Strikes$", false, guaranteedCrit(4) },
	{ "^Supported Area of Effect Skills also affect areas in front of and behind the targeted area$", true, extraAreas(2) },
	{ "^Supported Area of Effect Skills also affect areas in front of, behind,", true, extraAreas(4) },
	{ "^Call of Steel causes (%d+)%% increased Reflected Damage$", false, callOfSteel },
	{ "^Impales removed this way multiply their Reflected Damage for this Hit by the number of Hits they have left$", false,
		removal },
	{ "^With at least 40 Dexterity in Radius, each Spectral Throw Projectile gains (%d+)%% increased Damage each time it Hits$",
		false, steelSpirit },
})

return M
