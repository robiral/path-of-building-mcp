-- Numbers for lines PoB leaves out of its calculation, worked out from the current build's own output.
local U = POBMCP.util
local M = {}

local function round(value)
	return value and U.round(value, 2)
end

-- WHY: PoB parses 'increased', 'reduced', 'more' and 'less' values as whole numbers only.
local function whole(value)
	return math.floor(value + 0.5)
end

local function names(effect, name)
	local gem = effect.srcInstance and effect.srcInstance.gemData
	return effect.grantedEffect.name == name or gem ~= nil and gem.name == name
end

-- WHY: a gem line describes that gem's skill, so PoB's output only measures it while that skill is the main skill
-- (or, for a support, while it supports the main skill). effectList holds the active effect and only the supports
-- that apply to it.
local function isMain(name)
	local env = U.env()
	local skill = env and env.player and env.player.mainSkill
	for _, effect in ipairs(skill and skill.effectList or {}) do
		if names(effect, name) then
			return true
		end
	end
	return false
end

-- An entry's needsMain is true (the line's source must be the main skill) or "gem" (only when the source is an active
-- skill gem: the same text on a passive or an item applies to whichever main skill it can).
local function needsMain(entry, name)
	if entry[2] == "gem" then
		return not isMain(name) and U.build().data.gemForBaseName[name:lower()] ~= nil
	end
	return entry[2] and not isMain(name)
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

local function configInput()
	local tab = U.build().configTab
	return tab.configSets[tab.activeConfigSetId].input, tab
end

-- SAFETY: the extra modifier lives only in the Configuration's modifier list, which is rebuilt from its inputs before
-- returning (even when calculate fails), so the build and its main output stay as they were.
local function withConfigMod(name, kind, value, calculate)
	local tab = U.build().configTab
	tab.modList:NewMod(name, kind, value, "pob-mcp estimate")
	local ok, result = pcall(calculate)
	tab:BuildModList()
	return ok and result or nil
end

local function exertedOnly(out)
	local uptime, pob = out.ExertedAttackUptimeRatio or 0, out.TotalDPS or 0
	if uptime <= 0 then
		return { how = "no attack of this build is exerted, so its attacks deal no damage: add a warcry that exerts "
			.. "attacks (add_skill_group) next to the main attack" }
	end
	local exerted = withConfigMod("ExtraExertedAttacks", "BASE", 1000, function()
		return U.build().calcsTab:GetMiscCalculator()({}, false)
	end)
	if not exerted then
		return { how = "add 'Warcries Exert 1000 additional Attacks' (custom_mods), read TotalDPS, remove it and "
			.. "multiply that DPS by ExertedAttackUptimeRatio / 100" }
	end
	local actual = uptime / 100 * (exerted.TotalDPS or 0)
	local less = pob > 0 and whole((1 - actual / pob) * 100) or 0
	return { customMod = less > 0 and string.format("%d%% less Damage", less) or nil,
		values = { exertedAttackUptimePercent = round(uptime), pobAverageDPS = round(pob),
			everyAttackExertedDPS = round(exerted.TotalDPS), dpsWithOnlyExertedAttacksDealingDamage = round(actual) },
		how = "PoB averages exerted and normal attacks by exert uptime; with non-exerted attacks dealing nothing the DPS "
			.. "is that uptime x the DPS with every attack exerted (PoB's own result with warcries exerting 1000 more "
			.. "attacks, warcry buffs still averaged); the custom mod scales PoB's average DPS to that" }
end

-- Each entry: the ailment, then the Configuration options for its effect on you and on the enemy, when PoB has them.
local SUFFERED = { { "Ignited" }, { "Scorched" }, { "Chilled", "conditionChilledEffect", "conditionEnemyChilledEffect" },
	{ "Frozen" }, { "Brittle" }, { "Shocked", "conditionPlayerShockEffect", "conditionShockEffect" }, { "Sapped" } }

local function sharedSuffering()
	local input = configInput()
	local suffering, config = {}, {}
	for _, entry in ipairs(SUFFERED) do
		local ailment, yours, theirs = entry[1], entry[2], entry[3]
		if input["condition" .. ailment] then
			table.insert(suffering, ailment)
			config["conditionEnemy" .. ailment] = true
			if yours and input[yours] then
				config[theirs] = input[yours]
			end
		end
	end
	if #suffering == 0 then
		return { how = "set the elemental ailments you suffer (set_config conditionShocked, conditionChilled, ...): your "
			.. "hits then inflict them on the enemy" }
	end
	return { config = config, values = { sufferingFrom = suffering },
		how = "poedb: all damage from hits causes the elemental ailments you are suffering, and the ones you inflict are "
			.. "removed from you; apply config (set_config) for the enemy and clear your own once they are shared" }
end

--- The equipped flask with an explicit line containing text (plain text: an unrolled range stays in the line).
function U.equippedFlaskWith(text)
	local itemsTab = U.build().itemsTab
	for name, slot in pairs(itemsTab.slots) do
		local item = name:find("^Flask") and itemsTab.items[slot.selItemId]
		for _, mod in ipairs(item and item.flaskData and item.explicitModLines or {}) do
			if U.clean(mod.line):find(text, 1, true) then
				return item
			end
		end
	end
end

local function petrified()
	local flask = U.equippedFlaskWith("Petrified during Effect")
	if not flask then
		return { how = "equip the flask (equip_unique) to get its effect duration" }
	end
	return { values = { effectSeconds = flask.flaskData.duration, actionSpeedDuringEffect = 0,
			chargesPerUse = flask.flaskData.chargesUsed, maximumCharges = flask.flaskData.chargesMax },
		how = "poedb: while Petrified your action speed is zero and you gain physical damage reduction it lists without a "
			.. "value; the flask's block lines are calculated by PoB while the flask is active (set_flask_active), for "
			.. "effectSeconds after each use" }
end

local BOON_TYPES, MAXIMUM_BOONS, BOON_SECONDS = 12, 5, 10
local BOONS = { { 15, "%s%% increased Action Speed" }, { 20, "%s%% increased Cast Speed" },
	{ 100, "%s%% increased Critical Strike Chance" }, { 50, "%s%% increased Damage" }, { 20, "%s%% reduced Damage taken" },
	{ 50, "%s%% increased Global Defences" }, { 25, "%s%% increased Life Recovery rate" },
	{ 25, "%s%% increased Mana Recovery rate" }, { 20, "%s%% increased Movement Speed" },
	{ 20, "+%s%% to all Resistances" }, { 80, "%s%% increased Light Radius" } }

local function pactUses()
	local uses, pacts = 0, {}
	for _, skill in ipairs(U.env().player.activeSkillList) do
		local name = skill.activeEffect.grantedEffect.name
		local cooldown = name:find("^Pact of ") and calcSkillCooldown(skill.skillModList, skill.skillCfg, skill.skillData)
		if cooldown and cooldown > 0 then
			uses = uses + BOON_SECONDS / cooldown
			table.insert(pacts, name)
		end
	end
	return uses, pacts
end

local function boonLines(scale)
	local lines = {}
	for _, boon in ipairs(BOONS) do
		table.insert(lines, string.format(boon[2], whole(boon[1] * scale)))
	end
	return lines
end

-- WHY: each Pact use grants one of BOON_TYPES Boons for BOON_SECONDS, at most MAXIMUM_BOONS at once and never two of a
-- type, so with k Boons kept up each type is active k / BOON_TYPES of the time; 'increased' values add, so on average
-- each Boon counts at that fraction of its value.
local function pactBoons(out)
	local result = { values = { boons = boonLines(1), boonTypes = BOON_TYPES, maximumBoons = MAXIMUM_BOONS,
			boonSeconds = BOON_SECONDS, unparsedBoon = "Enemies have 100% reduced Critical Strike Chance against you" },
		how = "poedb: each Pact use grants a Boon instead of an Affliction (10 seconds, at most 5, one per type); the "
			.. "boons lines are the ones PoB parses (the critical strike one is the Configuration's enemy crit chance)" }
	if not out then
		result.how = result.how .. "; with the item equipped, scope 'build' averages them over the build's Pact rate"
		return result
	end
	local uses, pacts = pactUses()
	if #pacts == 0 then
		result.how = result.how .. "; add a Pact skill to the build (add_skill_group) to average them for its cast rate"
		return result
	end
	local active = math.min(MAXIMUM_BOONS, uses)
	local input = configInput()
	local critChance = tonumber(input.enemyCritChance) or U.build().configTab.placeholder.enemyCritChance or 5
	result.customMod = table.concat(boonLines(active / BOON_TYPES), "\n")
	result.config = { enemyCritChance = round(critChance * (1 - active / BOON_TYPES)) }
	result.values.pactSkills, result.values.pactUsesPer10Seconds = pacts, round(uses)
	result.values.averageActiveBoons = round(active)
	result.how = result.how .. string.format("; casting the build's Pacts on cooldown keeps %.2f Boons up, so customMod "
		.. "and config hold every Boon at %.2f / 12 of its value", active, active)
	return result
end

-- Each entry: a pattern, whether the line's gem must be the main skill, and a function of the main output and the
-- pattern's captures (as numbers) returning values, an optional customMod, itemLine or config, and how they were
-- worked out. A static entry also answers outside scope 'build', with nil for the output.
local ESTIMATES = {
	{ "^Non%-Exerted Attacks deal no Damage$", false, exertedOnly },
	{ "^Shared Suffering$", false, sharedSuffering },
	{ "^Petrified during Effect$", false, petrified },
	{ "grant Boons instead of Afflictions$", false, pactBoons, static = true },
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

--- Adds estimate entries (same shape as ESTIMATES) from another module.
function U.addGapEstimates(entries)
	for _, entry in ipairs(entries) do
		table.insert(ESTIMATES, entry)
	end
end

--- Build-specific numbers for a line PoB leaves out, or nil when no estimate is known for it. name is the finding's
--- source (a gem name for gem lines); live is true when the line belongs to the current build.
function U.gapEstimate(line, name, live)
	local text = line:gsub("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)", "%2")
	for _, entry in ipairs(ESTIMATES) do
		local captures = { text:match(entry[1]) }
		if #captures > 0 or text:find(entry[1]) then
			if not (live or entry.static) then
				return nil
			end
			if needsMain(entry, name) then
				return { how = "make " .. name .. " (or, for a support, a skill it supports) the main skill (set_main_skill) "
					.. "to get numbers for this line" }
			end
			for i, value in ipairs(captures) do
				captures[i] = tonumber(value) or value
			end
			return entry[3](live and U.output() or nil, unpack(captures))
		end
	end
end

return M
