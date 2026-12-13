-- Numbers for lines PoB leaves out of its calculation, worked out from the current build's own output.
local U = POBMCP.util
local M = {}

local function round(value)
	return value and U.round(value, 2)
end

local function mainEffect()
	local env = U.env()
	local skill = env and env.player and env.player.mainSkill
	return skill and skill.activeEffect
end

-- WHY: a gem line describes that gem's skill, so PoB's output only measures it while that skill is the main skill.
local function isMain(name)
	local effect = mainEffect()
	local gem = effect and effect.srcInstance and effect.srcInstance.gemData
	return effect ~= nil and (effect.grantedEffect.name == name or gem ~= nil and gem.name == name)
end

local function hitDamage(out)
	return out.AverageDamage or out.AverageHit or 0
end

local function rate(out, interval)
	local hits = 1 / interval
	return {
		values = { hitsPerSecond = round(hits), averageHit = round(hitDamage(out)), pobDPS = round(out.TotalDPS),
			dpsIfEveryImpactHits = round(hitDamage(out) * hits) },
		how = "average damage per hit x 1/interval, while PoB's TotalDPS counts one hit per cast; every impact on one "
			.. "target is the upper bound, and impacts spread over an area reach a single target less often",
	}
end

local function extraHits(out, extra)
	return {
		customMod = string.format("%d%% more Damage", extra * 100),
		values = { hitsPerUseOnOneTarget = 1 + extra, pobDPS = round(out.TotalDPS),
			dpsIfEveryHitLands = round((out.TotalDPS or 0) * (1 + extra)) },
		how = string.format("one target can be hit 1 + %d times per use; the custom mod multiplies its damage by that "
			.. "count (upper bound, when every extra hit lands), so add it only while this is the main skill", extra),
	}
end

local function debuffShare(out, percent)
	return percent / 100 * (out.TotalDot or 0)
end

local function multiplier(name)
	local env = U.env()
	return (env.itemModDB and env.itemModDB.multipliers[name]) or env.player.modDB.multipliers[name] or 0
end

local function plagueBearerStats()
	for _, skill in ipairs(U.env().player.activeSkillList) do
		local effect = skill.activeEffect
		if effect.grantedEffect.name == "Plague Bearer" then
			return calcLib.buildSkillInstanceStats(effect, effect.grantedEffect)
		end
	end
end

local function plagueIncrease()
	local total = 0
	for _, node in pairs(U.build().spec.allocNodes) do
		for _, line in ipairs(node.sd or {}) do
			total = total + (tonumber(line:match("^Plague Bearer has (%d+)%% increased Maximum Plague Value")) or 0)
		end
	end
	return total
end

local function plague(out)
	local stats = plagueBearerStats()
	if not stats then
		return { how = "add Plague Bearer to the build (add_skill_group) to get its numbers" }
	end
	local increase = plagueIncrease()
	local maximum = (stats["corrosive_shroud_maximum_stored_poison_damage"] or 0) * (1 + increase / 100)
	local share = stats["corrosive_shroud_%_of_stored_poison_damage_to_deal_per_second"] or 0
	local gain = (stats["corrosive_shroud_gains_%_of_damage_from_inflicted_poisons"] or 0) / 100 * (out.PoisonDPS or 0)
	return {
		values = { maximumPlagueValue = round(maximum), increasedMaximumPercent = increase,
			infectingChaosDPS = round(maximum * share / 100), infectingSeconds = share > 0 and round(100 / share) or nil,
			plagueGainedPerSecond = round(gain), secondsToFill = gain > 0 and round(maximum / gain) or nil },
		how = "from the gem's own stats at its level and quality: while Infecting from a full Plague Value it deals "
			.. "maximum x share per second (before enemy chaos resistance; your damage modifiers don't apply) until "
			.. "the value runs out; Incubating gains this share of the main skill's PoisonDPS",
	}
end

-- Each entry: a pattern, whether the line's gem must be the main skill, and a function of the main output and the
-- pattern's captures (as numbers) returning values, an optional customMod or itemLine, and how they were worked out.
local ESTIMATES = {
	{ "^One impact every ([%d%.]+) seconds?$", true, rate },
	{ "^Strikes an Enemy every ([%d%.]+) seconds?$", true, rate },
	{ "^Hammerfalls occur once every ([%d%.]+) seconds?$", true, rate },
	{ "explosion rate is once per second$", true, function(out)
		return rate(out, 1)
	end },
	{ "^Arrows Damage final target (%d+) additional times", true, extraHits },
	{ "^Fissure erupts (%d+) additional times", true, extraHits },
	{ "^Regenerate ([%d%.]+)%% of Debuff Damage as Life$", true, function(out, percent)
		local perSecond = debuffShare(out, percent)
		return { customMod = string.format("Regenerate %.1f Life per second", perSecond),
			values = { debuffDPS = round(out.TotalDot), lifePerSecond = round(perSecond) },
			how = string.format("%g%% of the debuff's damage per second (the skill's TotalDot)", percent) }
	end },
	{ "^Lose Life and Energy Shield equal to ([%d%.]+)%% of Debuff Damage", true, function(out, percent)
		local perSecond = debuffShare(out, percent)
		return { customMod = string.format("Lose %.1f Life per second", perSecond),
			values = { debuffDPS = round(out.TotalDot), lossPerSecond = round(perSecond) },
			how = string.format("%g%% of the debuff's damage per second (the skill's TotalDot); also add 'Lose %.1f "
				.. "Energy Shield per second'", percent, perSecond) }
	end },
	{ "^Call of Steel has (%d+)%% increased Use Speed", false, function(out, increase)
		local factor = 1 + increase / 100
		local values = { useSpeedMultiplier = round(factor) }
		if isMain("Call of Steel") then
			values.pobDPS, values.scaledDPS = round(out.TotalDPS), round((out.TotalDPS or 0) * factor)
		end
		return { values = values, how = "Call of Steel's uses per second scale by (1 + increase); PoB never applies it" }
	end },
	{ "^Skills which Exert an Attack have (%d+)%% chance to not count that Attack$", false, function(_, chance)
		return { values = { exertedAttacksMultiplier = round(1 / (1 - chance / 100)) },
			how = "an exertion survives each attack with this chance, so every warcry exerts 1/(1-chance) times as many "
				.. "attacks; scale the exerted share in PoB's exert averaging by this factor" }
	end },
	{ "^Damage with Hits of Allies within [%d%.]+ metres is Lucky$", false, function(out)
		local hand = out.Minion and out.Minion.MainHand
		if not (hand and hand.TotalMin and hand.TotalMax and hand.TotalMin + hand.TotalMax > 0) then
			return { how = "make a minion skill the main skill (set_main_skill) to get its Lucky multiplier" }
		end
		local low, high = hand.TotalMin, hand.TotalMax
		local more = ((low + (high - low) * 2 / 3) / ((low + high) / 2) - 1) * 100
		return { customMod = string.format("Minions deal %d%% more Damage with Hits", math.floor(more + 0.5)),
			values = { minionMinHit = round(low), minionMaxHit = round(high), luckyMorePercent = round(more) },
			how = "Lucky keeps the higher of two rolls, so each damage type averages min + (max-min) x 2/3 instead of "
				.. "the midpoint; summed over types that is the main minion's total min and max hit" }
	end },
	{ "^Minions Convert (%d+)%% of their Maximum Life to Maximum Energy Shield per 1%% Chaos Resistance", false,
		function(out, per)
			local resist = out.Minion and out.Minion.ChaosResist
			if not resist then
				return { how = "make a minion skill the main skill (set_main_skill) to get its conversion" }
			end
			local converted = math.min(100, math.max(0, per * resist))
			return { customMod = string.format("Minions have %d%% of Maximum Life Converted to Energy Shield", converted),
				values = { minionChaosResistance = round(resist), convertedPercent = round(converted) },
				how = string.format("%d%% per 1%% of the main minion's chaos resistance, at most 100%%", per) }
		end },
	{ "^You have Sacrifice of Blood if at least (%d+) Corrupted Items are Equipped$", false, function(out, needed)
		local count = multiplier("CorruptedItem")
		return { customMod = "50% less Life Regeneration Rate",
			values = { corruptedItems = count, needed = needed, active = count >= needed,
				bloodBarrier = round(0.3 * (out.Life or 0)) },
			how = "poedb: Blood Barrier holds up to 30% of maximum Life, fills from Life Regeneration while on Full "
				.. "Life and takes hit damage before Life and Energy Shield; add the custom mod only while active" }
	end },
	{ "^Deals (%d+) Chaos Damage per second to Enemies within ([%d%.]+) metres", false, function(_, perSecond, radius)
		return { values = { chaosDamagePerSecond = perSecond, radiusMetres = radius },
			how = "flat chaos damage per second to enemies this close, on top of PoB's DPS (legacy wording; the current "
				.. "Death's Oath grants Death Aura, which PoB calculates as its own skill)" }
	end },
	{ "^%d+%% chance to Trigger a Socketed Lightning Spell on Hit, with a ([%d%.]+) second Cooldown$", false,
		function(_, cooldown)
			return { itemLine = string.format("Trigger a Socketed Lightning Spell on Hit, with a %g second Cooldown", cooldown),
				how = "replace the item's line with itemLine (equip_item); PoB then adds the trigger, capped by the cooldown" }
		end },
	{ "^(%d+)%% increased Melee Physical Damage with Unarmed Attacks per (%d+) Dexterity Allocated in Radius$", false,
		function(_, percent, dexterity)
			return { itemLine = string.format("%d%% increased Melee Physical Damage while Unarmed per %d Dexterity Allocated "
				.. "in Radius", percent, dexterity), how = "replace the jewel's line with itemLine (equip_item)" }
		end },
	{ "^While Infecting, deals Chaos Damage per second equal to", false, plague },
	{ "^When you inflict Poison while Incubating, adds %d+%% of the Expected Poison", false, plague },
	{ "^Plague Bearer has %d+%% increased Maximum Plague Value", false, plague },
}

--- Build-specific numbers for a line PoB leaves out, or nil when no estimate is known for it. name is the finding's
--- source (a gem name for gem lines).
function U.gapEstimate(line, name)
	local text = line:gsub("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)", "%2")
	for _, entry in ipairs(ESTIMATES) do
		local captures = { text:match(entry[1]) }
		if #captures > 0 or text:find(entry[1]) then
			if entry[2] and not isMain(name) then
				return { how = "make " .. name .. " the main skill (set_main_skill) to get numbers for this line" }
			end
			for i, value in ipairs(captures) do
				captures[i] = tonumber(value) or value
			end
			return entry[3](U.output(), unpack(captures))
		end
	end
end

return M
