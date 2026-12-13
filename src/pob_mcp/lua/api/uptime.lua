-- Uptime of buffs that hits grant for a base duration (Cruelty from the skill's own hits, Feeding Frenzy from its
-- minions' hits) from PoB's hit rates, and the Configuration values that stand in for it; Corrupting Fever refreshed by
-- the life the main skill spends, and tincture effects lingering for the Mana Burn set in Configuration.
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

U.addGapEstimates({
	{ "^Cruelty has a Base Duration of ([%d%.]+) seconds$", true, cruelty },
	{ "^Feeding Frenzy base Duration is ([%d%.]+) seconds$", true, feedingFrenzy },
	{ "^Buff Duration is refreshed after you spend a total of (%d+) Life$", false, corruptingFever },
	{ "^Tincture Effects Linger on you for ([%d%.]+) seconds per Mana Burn on you when the Tincture was deactivated, up "
		.. "to a maximum of ([%d%.]+) seconds$", false, tincture },
})

return M
