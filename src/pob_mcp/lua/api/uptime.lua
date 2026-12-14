-- Uptime of buffs that hits grant for a base duration (Cruelty from the skill's own hits, Feeding Frenzy from its
-- minions' hits) from PoB's hit rates, and the Configuration values that stand in for it; the phantasms Summon Phantasm
-- keeps up from hits on a rare or unique enemy; life recovered as held Fortification expires; Corrupting Fever
-- refreshed by the life the main skill spends, and tincture effects lingering for the Mana Burn set in Configuration;
-- a flask kept up by charges gained when hit and the Bark that spell hits remove, both at PoB's enemy hit rate; and the
-- skeletons From Dust keeps alive.
local U = POBMCP.util
local M = {}

local function round(value, places)
	return value and U.round(value, places or 2)
end

local function duration(base)
	local skill = U.env().player.mainSkill
	return base * calcLib.mod(skill.skillModList, skill.skillCfg, "Duration")
end

local function effectStat(stat)
	for _, effect in ipairs(U.env().player.mainSkill.effectList) do
		local granted = effect.grantedEffect
		for i, id in ipairs(granted.stats or {}) do
			if id == stat then
				return granted.levels[effect.level][i]
			end
		end
	end
end

local function cruelty(out, base)
	local hits = U.hitsPerSecond(out)
	if hits <= 0 then
		return { how = "PoB gives the main skill no hit rate, so Cruelty's uptime is unknown" }
	end
	local seconds = duration(base)
	local uptime = math.min(1, hits * seconds)
	local result = { values = { hitsPerSecond = round(hits), durationSeconds = round(seconds), uptime = round(uptime, 3) },
		how = "every hit grants Cruelty for durationSeconds, so it is up hitsPerSecond x durationSeconds of the time (at "
			.. "most all of it); below full uptime, config sets PoB's Cruelty to its average" }
	if uptime < 1 then
		local current = tonumber(U.build().configTab.input.overrideCruelty) or 40
		result.config = { overrideCruelty = math.floor(current * uptime) }
	end
	return result
end

local function feedingFrenzy(out, base)
	local minion = out.Minion
	if not minion then
		return { how = "select the minion of the skill Feeding Frenzy supports (set_main_skill minion=...) for its hit rate" }
	end
	local chance = effectStat("minion_grant_puppet_master_buff_to_parent_on_hit_%")
	local seconds = duration(base)
	local hits = (minion.Speed or 0) * (minion.HitChance or 100) / 100 * (out.ActiveMinionLimit or 1)
	local uptime = 1 - (1 - chance / 100) ^ (hits * seconds)
	return { config = uptime >= 0.9 and { feedingFrenzyFeedingFrenzyActive = true } or nil,
		values = { chancePerHit = chance, minionHitsPerSecond = round(hits), durationSeconds = round(seconds),
			uptime = round(uptime, 3) },
		how = "each minion hit has chancePerHit to grant Feeding Frenzy for durationSeconds, so it is down only while no "
			.. "hit in that time grants it: uptime = 1 - (1 - chance)^(hits x duration), every minion attacking; config "
			.. "turns it on from 90% uptime" }
end

-- poedb: "Phantasms last 15 seconds" (Summon Phantasm Support).
local PHANTASM_SECONDS = 15

local function cappedPoissonMean(mean, cap)
	local p, below, expected = math.exp(-mean), 0, 0
	for k = 0, cap - 1 do
		expected = expected + k * p
		below = below + p
		p = p * mean / (k + 1)
	end
	return expected + cap * (1 - below)
end

local function constantStat(stat)
	for _, effect in ipairs(U.env().player.mainSkill.effectList) do
		for _, pair in ipairs(effect.grantedEffect.constantStats or {}) do
			if pair[1] == stat then
				return pair[2]
			end
		end
	end
end

-- WHY: PoB shows only the first half of the gem's two summon lines, which reads the same for kills and for hits on rare
-- or unique enemies; the hit line is the one carrying the gem's constant hit chance.
local function phantasms(out, chance)
	if chance ~= constantStat("chance_to_summon_support_ghost_on_hitting_rare_or_unique_%") then
		return nil
	end
	local skill = U.env().player.mainSkill
	local minion = skill.minion
	local ownMinion = minion and minion.type ~= "SummonedPhantasm"
	if not ownMinion and #(skill.minionList or {}) > 1 then
		return { how = "select the supported skill's own minion (set_main_skill minion=...) for its hit rate" }
	end
	local own = skill.skillFlags.hit and U.hitsPerSecond(out) or 0
	local minions = ownMinion and out.Minion
		and (out.Minion.Speed or 0) * (out.Minion.HitChance or 100) / 100 * (out.ActiveMinionLimit or 1) or 0
	local cap = out.ActivePhantasmLimit or 0
	if own + minions <= 0 then
		return { how = "PoB gives the supported skill and its minions no hit rate, so the phantasm count is unknown" }
	end
	local summoned = (own + minions) * chance / 100 * PHANTASM_SECONDS
	local average = cappedPoissonMean(summoned, cap)
	local result = { values = { hitsPerSecond = round(own + minions), phantasmSeconds = PHANTASM_SECONDS,
			summonedPerDuration = round(summoned), maximumPhantasms = cap, averagePhantasms = round(average) },
		how = "against one rare or unique enemy each hit of the skill or its minions summons a phantasm with this chance, "
			.. "and a phantasm lasts phantasmSeconds (duration modifiers that reach it in game would raise the count), so "
			.. "the phantasms alive are a Poisson count with mean summonedPerDuration capped at the maximum, assuming new "
			.. "ones replace the oldest; PoB counts the maximum" }
	local count = math.floor(average + 0.5)
	if count < cap then
		result.customMod = string.format("Maximum number of Summoned Phantasms is %d", count)
		result.how = result.how .. ", so the custom mod sets PoB's count to the rounded average"
	end
	return result
end

local function corruptingFever(out, life)
	local fever
	for _, skill in ipairs(U.env().player.activeSkillList) do
		if skill.activeEffect.grantedEffect.name == "Corrupting Fever" then
			fever = skill
		end
	end
	if not fever then
		return { how = "add Corrupting Fever (add_skill_group) for its buff duration" }
	end
	local seconds = fever.skillData.duration * calcLib.mod(fever.skillModList, fever.skillCfg, "Duration")
	local spent = out.LifePerSecondCost or 0
	local refresh = spent > 0 and life / spent or nil
	return { values = { buffSeconds = round(seconds), lifeSpentPerSecond = round(spent), secondsToRefresh = round(refresh),
		keptUpByMainSkill = refresh ~= nil and refresh <= seconds },
		how = "the buff lasts buffSeconds and restarts once you have spent this much life; the main skill spends "
			.. "lifeSpentPerSecond (PoB's life cost per second), so it keeps the buff up without recasting when "
			.. "secondsToRefresh is at most buffSeconds (PoB counts the buff as up while the skill is enabled)" }
end

local function tincture(_, perStack, most)
	local stacks = tonumber(U.build().configTab.input.multiplierManaBurnStacks) or 0
	return { values = { manaBurnStacks = stacks, lingerSeconds = math.min(perStack * stacks, most) },
		how = "Mana Burn stacks from Configuration (multiplierManaBurnStacks) when the tincture ends; PoB counts the "
			.. "tincture as active, and its effects stay lingerSeconds after you deactivate it" }
end

-- WHY: poedb: "Fortification lasts 6 seconds" from the hit that grants it (PoB's FortifyDuration), so the stacks you
-- hold turn over once per duration: on average held / duration are lost each second (Little's law).
local function fortificationLost(out, life)
	local held, seconds = out.RemovableFortification, out.FortifyDuration
	if not held or not seconds or seconds <= 0 then
		return { how = "PoB has you without Fortification: set buffFortification (and overrideFortification for fewer "
			.. "than the maximum stacks) in Configuration" }
	end
	local perSecond = held / seconds * life
	return { customMod = string.format("Regenerate %.1f Life per second", perSecond),
		values = { fortificationHeld = held, fortificationSeconds = round(seconds),
			fortificationLostPerSecond = round(held / seconds), lifePerSecond = round(perSecond) },
		how = "each Fortification lasts fortificationSeconds, so holding fortificationHeld stacks above any minimum (which "
			.. "is never lost) loses them at fortificationHeld / fortificationSeconds per second, each recovering the "
			.. "line's Life; the custom mod adds it as regeneration, so PoB also applies regeneration rate modifiers to it" }
end

local CATEGORIES = { "Melee", "Projectile", "Spell", "SpellProjectile" }
local KINDS = { Melee = "attack", Projectile = "attack", Spell = "spell", SpellProjectile = "spell" }

-- WHY: PoB's enemy acts once per enemySkillTime (the enemy speed in Configuration) and a hit lands unless evasion,
-- dodge or avoidance stops it (the category's NotHitChance; Average splits the enemy evenly over the four typed
-- categories). poedb does not say whether a blocked hit counts as being Hit, so the lower number also takes out block
-- chance.
local function hitsTaken(out, kind)
	local env = U.env()
	local configured = env.configInput.enemyDamageType or "Average"
	local seconds = out.enemySkillTime
	if not seconds or seconds <= 0 then
		return 0, 0
	end
	local categories = configured == "Average" and CATEGORIES or { configured }
	local unblockable = env.enemy.modDB:Flag(nil, "CannotBeBlocked")
	local most, least = 0, 0
	for _, category in ipairs(categories) do
		if not kind or KINDS[category] == kind then
			local landed = (1 - (out[category .. "NotHitChance"] or 0) / 100) / seconds / #categories
			local block = (category == "Melee" or category == "Untyped") and out.EffectiveBlockChance
				or out["Effective" .. category .. "BlockChance"]
			most, least = most + landed, least + landed * (1 - (unblockable and 0 or block or 0) / 100)
		end
	end
	return most, least
end

-- WHY: the charge arithmetic is PoB's own (its Iron Flask check): charges gained scale by the flask's gain modifier and
-- increased Flask Charges gained, a use by increased Flask Charges used; Flask Effect Duration scales the effect.
local function chargesWhenHit(out, charges)
	local flask = U.equippedFlaskWith("Charges when you are Hit by an Enemy")
	if not flask then
		return { how = "equip the flask (equip_unique) for its charges and duration" }
	end
	local modDB = U.env().player.modDB
	local gained = charges * flask.flaskData.gainMod * (1 + modDB:Sum("INC", nil, "FlaskChargesGained") / 100)
	local used = flask.flaskData.chargesUsed * (1 + modDB:Sum("INC", nil, "FlaskChargesUsed") / 100)
	local seconds = flask.flaskData.duration * (1 + modDB:Sum("INC", nil, "FlaskDuration") / 100)
	local most, least = hitsTaken(out)
	local function uptime(hits)
		return round(math.min(1, hits * gained * seconds / used), 3)
	end
	return { values = { hitsPerSecond = round(most), unblockedHitsPerSecond = round(least),
			chargesPerHit = round(gained), chargesPerUse = round(used), effectSeconds = round(seconds),
			uptime = uptime(most), uptimeIfBlockedHitsDoNotCount = uptime(least) },
		how = "PoB's enemy hits you hitsPerSecond (one attack or cast per enemy speed in Configuration, less what you "
			.. "evade, dodge or avoid), each giving chargesPerHit; a use costs chargesPerUse for effectSeconds, so these "
			.. "charges alone keep the flask up hits x charges x seconds / chargesPerUse of the time (kills add more); "
			.. "PoB counts the flask as up while it is active (set_flask_active)" }
end

-- poedb: Barkskin gains 2 Bark each second unless an enemy Attack hit you recently (4 seconds); a hit removes 1.
local BARK_PER_SECOND = 2

-- WHY: while the enemy acts at most BARK_PER_SECOND times a second, no more Bark is missing than regrows in a second,
-- so each lost Bark is back within a second and the Bark missing on average is at most the hits per second (Little's
-- law).
local function barkLostToSpells(out)
	local most = U.env().player.modDB:Sum("BASE", nil, "Multiplier:BarkskinMaxStacks")
	if most <= 0 then
		return { how = "allocate the Warden node granting Barkskin for its Bark" }
	end
	local spells, unblocked = hitsTaken(out, "spell")
	local attacks = hitsTaken(out, "attack")
	local actions = out.enemySkillTime and out.enemySkillTime > 0 and 1 / out.enemySkillTime or 0
	local result = { values = { spellHitsPerSecond = round(spells), unblockedSpellHitsPerSecond = round(unblocked),
		attackHitsPerSecond = round(attacks), barkRegrowthPerSecond = BARK_PER_SECOND, maximumBark = most } }
	if attacks > 0 then
		result.how = "the configured enemy (enemyDamageType) also attacks, and Barkskin stops regrowing for 4 seconds "
			.. "after an attack hit, so Bark falls with or without spells; set barkskinStacks (set_config) for the Bark "
			.. "you expect, or enemyDamageType Spell for an enemy that only casts"
	elseif unblocked >= BARK_PER_SECOND then
		result.config = { barkskinStacks = 0 }
		result.how = "spell hits remove Bark faster than Barkskin regrows it, so it runs out: config sets barkskinStacks 0"
	elseif actions <= BARK_PER_SECOND then
		result.values.barkHeldAtLeast = round(most - spells)
		result.values.barkHeldAtMost = most
		result.how = "Barkskin regrows each Bark a spell hit removes within a second, so on average you hold between "
			.. "barkHeldAtLeast and barkHeldAtMost; set barkskinStacks (set_config) in that range"
	else
		result.how = "the enemy acts more often than Barkskin regrows Bark, so Bark can fall further than one second of "
			.. "hits; set barkskinStacks (set_config) for the Bark you expect"
	end
	return result
end

local function equippedSum(pattern)
	local total = 0
	for _, item in pairs(U.env().player.itemList or {}) do
		for _, mod in ipairs(item.explicitModLines or {}) do
			if item:CheckModLineVariant(mod) then
				total = total + (tonumber(U.clean(mod.line):match(pattern)) or 0)
			end
		end
	end
	return total
end

-- WHY: PoB applies neither From Dust line (skeletons per cast, a cooldown). Each cast's skeletons last the skill's
-- duration, so casting without pause keeps per cast / time between casts x duration alive (Little's law) up to PoB's
-- limit; the count per cast sets how many casts refill it.
local function skeletons(out)
	local skill = U.env().player.mainSkill
	if not (skill and skill.activeEffect.grantedEffect.name == "Summon Skeletons") then
		return { how = "make Summon Skeletons the main skill (set_main_skill) for its skeleton count" }
	end
	local perCast = (out.SummonedMinionsPerCast or 0)
		+ equippedSum("^Summon (%d+) additional Skeletons with Summon Skeletons$")
	local interval = math.max(1 / out.Speed, (out.Cooldown or 0)
		+ equippedSum("^%+(%d+) seconds? to Summon Skeleton Cooldown$"))
	local limit = out.ActiveMinionLimit or 0
	local alive = math.min(limit, perCast / interval * (out.Duration or 0))
	local values = { skeletonsPerCast = perCast, secondsBetweenCasts = round(interval),
		skeletonSeconds = round(out.Duration), maximumSkeletons = limit, skeletonsWhileCasting = round(alive),
		castsToReachMaximum = perCast > 0 and math.ceil(limit / perCast) or nil }
	local each = out.Minion and out.Minion.TotalDPS
	if each then
		values.dpsPerSkeleton, values.dpsWhileCasting = round(each), round(each * alive)
	end
	return { values = values, how = "both From Dust lines together: PoB calculates one skeleton; casting without pause "
		.. "at secondsBetweenCasts keeps skeletonsWhileCasting alive, and castsToReachMaximum casts summon the limit" }
end

U.addGapEstimates({
	{ "^Summon (%d+) additional Skeletons with Summon Skeletons$", false, skeletons },
	{ "^%+(%d+) seconds? to Summon Skeleton Cooldown$", false, skeletons },
	{ "^Gain (%d+) Charges when you are Hit by an Enemy$", false, chargesWhenHit },
	{ "^Lose 1 Bark when Hit by Enemy Spell Damage$", false, barkLostToSpells },
	{ "^Recover (%d+) Life for each Fortification lost$", false, fortificationLost },
	{ "^Cruelty has a Base Duration of ([%d%.]+) seconds$", true, cruelty },
	{ "^Feeding Frenzy base Duration is ([%d%.]+) seconds$", true, feedingFrenzy },
	{ "^Buff Duration is refreshed after you spend a total of (%d+) Life$", false, corruptingFever },
	{ "^(%d+)%% chance to Summon a Phantasm when Supported Skills, or Non%-Phantasm Minions$", true, phantasms },
	{ "^Tincture Effects Linger on you for ([%d%.]+) seconds per Mana Burn on you when the Tincture was deactivated, up "
		.. "to a maximum of ([%d%.]+) seconds$", false, tincture },
})

return M
