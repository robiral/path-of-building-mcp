-- Numbers for lines about damage reflected back to you: the reflect map mods against the main skill's hits (PoB lists
-- the Punishing and Mirrored map mods but applies nothing for them) and flat reflect from enemies you attack; ailments
-- reflected to you or from you become the Configuration options for suffering them; life leeched from the flat damage
-- your items reflect to melee attackers.
local U = POBMCP.util
local M = {}

local MAP_MOD = { Physical = "Punishing", Elemental = "Mirrored" }
local KIND_TYPES = { Physical = { "Physical" }, Elemental = { "Fire", "Cold", "Lightning" } }
local TIER = { HIGH = 3, MED = 2, LOW = 1 }

local function round(value)
	return value and U.round(value, 2)
end

local function configInput()
	local tab = U.build().configTab
	return tab.configSets[tab.activeConfigSetId].input
end

-- WHY: PoB keeps these two affixes out of its Map Prefix lists, so the Map Tier and map mod effect options set them.
local function mapReflect(kind)
	local input = configInput()
	local tier = TIER[input.multiplierMapModTier or "HIGH"] or 3
	return data.mapMods.AffixData[MAP_MOD[kind]].values[tier] * (1 + (input.multiplierMapModEffect or 0) / 100)
end

-- WHY: attacks keep their per-type averages in the MainHand pass; crits weight each type the way AverageHit does.
local function averageHit(out, kind)
	local source = out.PhysicalHitAverage and out or out.MainHand or out
	local crit = (source.CritChance or out.CritChance or 0) / 100
	local total = 0
	for _, damageType in ipairs(KIND_TYPES[kind]) do
		local normal, critical = source[damageType .. "HitAverage"] or 0, source[damageType .. "CritAverage"] or 0
		total = total + normal * (1 - crit) + critical * crit
	end
	return total
end

local function prevent(kinds)
	return function(out, percent)
		local values, notes = { prevented = percent }, {}
		local hits = U.hitsPerSecond(out)
		for _, kind in ipairs(kinds) do
			local reflect = mapReflect(kind)
			local reflected = averageHit(out, kind) * reflect / 100
			local kept = reflected * math.max(0, 1 - percent / 100)
			values[kind:lower() .. "Reflect"] = { mapReflectPercent = round(reflect), reflectedPerHit = round(reflected),
				reflectedPerHitAfterPrevention = round(kept), reflectedPerSecondAfterPrevention = round(kept * hits) }
			table.insert(notes, string.format("%s %g%%", MAP_MOD[kind], reflect))
		end
		return { values = values,
			how = "PoB applies no reflect: the reflect map mod (" .. table.concat(notes, ", ") .. " at the Configuration "
				.. "Map Tier and map mod effect) returns that share of the main skill's average hit of the type (crits "
				.. "weighted), and this line prevents its share; per second uses the main skill's hits (Speed x HitChance "
				.. "x hits per use), before your own mitigation" }
	end
end

-- The Configuration option for suffering each ailment PoB's main skill can inflict (its skillFlags name, lowercased).
local SUFFER = { Bleed = "conditionBleeding", Poison = "conditionPoisoned", Ignite = "conditionIgnited",
	Chill = "conditionChilled", Freeze = "conditionFrozen", Shock = "conditionShocked", Scorch = "conditionScorched",
	Brittle = "conditionBrittle", Sap = "conditionSapped" }
local ELEMENTAL = { "Ignite", "Chill", "Freeze", "Shock", "Scorch", "Brittle", "Sap" }

local function reflected(ailments)
	return function(out, cap)
		local flags = U.env().player.mainSkill.skillFlags or {}
		local config, inflicted = {}, {}
		for _, ailment in ipairs(ailments) do
			if flags[ailment:lower()] then
				config[SUFFER[ailment]] = true
				table.insert(inflicted, ailment)
			end
		end
		if #inflicted == 0 then
			return { values = { reflectedToYou = inflicted }, how = "the main skill inflicts none of these ailments in "
				.. "PoB, so nothing is reflected; give it the ailment, or make a skill that inflicts it the main skill" }
		end
		local values = { reflectedToYou = inflicted }
		if config.conditionPoisoned then
			local stacks, limit = out.PoisonStacks or 0, tonumber(cap)
			values.poisonsOnEnemy = round(stacks)
			config.multiplierPoisonOnSelf = math.floor(limit and math.min(stacks, limit) or stacks)
		end
		return { config = config, values = values,
			how = "each ailment the main skill inflicts (PoB's skill flags) is also on you: apply config (set_config) so "
				.. "your 'while Bleeding/Poisoned/Ignited/Shocked...' modifiers count; a reflected poison lasts as long as "
				.. "on the enemy, so poisons on you are PoB's poison stacks on the enemy, up to the line's cap; the "
				.. "ailments' damage to you and their effect (default unless set) is not calculated" }
	end
end

local function shockBack()
	local input = configInput()
	if not input.conditionShocked then
		return { values = { youAreShocked = false },
			how = "set conditionShocked (set_config) when you are shocked: the enemies near you then are too" }
	end
	return { config = { conditionEnemyShocked = true, conditionShockEffect = input.conditionPlayerShockEffect },
		values = { youAreShocked = true },
		how = "shocks applied to you are reflected to the enemies, so the enemy is shocked with your shock's effect; apply "
			.. "config (set_config)" }
end

local MELEE_REFLECT = { "^Reflects (%d+) to (%d+) Physical Damage to Melee Attackers$",
	"^Reflects (%d+) Physical Damage to Melee Attackers$" }

local function meleeReflect()
	local build = U.build()
	local items, total = build.itemsTab, 0
	for _, slot in pairs(items.slots) do
		local item = slot.selItemId and items.items[slot.selItemId]
		if item and not (slot.nodeId and not build.spec.allocNodes[slot.nodeId]) then
			for _, list in ipairs({ item.implicitModLines or {}, item.explicitModLines or {} }) do
				for _, modLine in ipairs(list) do
					for _, pattern in ipairs(item:CheckModLineVariant(modLine) and MELEE_REFLECT or {}) do
						local low, high = U.clean(modLine.line):match(pattern)
						total = total + (low and (tonumber(low) + tonumber(high or low)) / 2 or 0)
					end
				end
			end
		end
	end
	return total
end

U.addGapEstimates({
	{ "^Bleeding you inflict is Reflected to you$", false, reflected({ "Bleed" }) },
	{ "^Poison you inflict is Reflected to you if you have fewer than (%d+) Poisons on you$", false,
		reflected({ "Poison" }) },
	{ "^Ignites you cause are reflected back to you$", false, reflected({ "Ignite" }) },
	{ "^Shocks you cause are reflected back to you$", false, reflected({ "Shock" }) },
	{ "^Elemental Ailments you inflict are Reflected to you$", false, reflected(ELEMENTAL) },
	{ "^Poison you inflict with Travel Skills is Reflected to you if you have fewer than (%d+) Poisons on you$", false,
		function(out, cap)
			if not U.env().player.mainSkill.skillTypes[SkillType.Travel] then
				return { values = { poisonCap = cap },
					how = "make the travel skill that poisons the main skill (set_main_skill) for the poisons on you" }
			end
			return reflected({ "Poison" })(out, cap)
		end },
	{ "^Reflect Shocks applied to you to all Enemies within [%d%.]+ metres$", false, shockBack },
	{ "^Shock Reflection$", false, shockBack },
	{ "^Prevent %+(%d+)%% of Reflected (%a+) Damage", false, function(out, percent, kind)
		return prevent({ kind })(out, percent)
	end },
	{ "^Prevent %+(%d+)%% of Reflected Damage$", false, prevent({ "Physical", "Elemental" }) },
	{ "^Immune to Reflected Damage if you've cast Punishment in the past %d+ seconds$", false, function(out)
		return prevent({ "Physical", "Elemental" })(out, 100)
	end },
	{ "^Damage cannot be Reflected$", true, function(out)
		return prevent({ "Physical", "Elemental" })(out, 100)
	end },
	{ "^Elemental Damage from Supported Skills cannot be Reflected$", true, function(out)
		return prevent({ "Elemental" })(out, 100)
	end },
	{ "^Left ring slot: you and your Minions prevent %+(%d+)%% of Reflected Elemental Damage$", false,
		prevent({ "Elemental" }) },
	{ "^Right ring slot: you and your Minions prevent %+(%d+)%% of Reflected Physical Damage$", false,
		prevent({ "Physical" }) },
	{ "^(%d+)%% of Damage you Reflect to Enemies when Hit is leeched as Life$", false, function(out, percent)
		local reflected = meleeReflect()
		return { values = { reflectedPerMeleeHitTaken = round(reflected), lifePerMeleeHitTaken = round(reflected * percent / 100),
			maxLifeLeechRate = round(out.MaxLifeLeechRate) },
			how = "the flat 'Reflects ... Physical Damage to Melee Attackers' lines on equipped items (PoB parses them to "
				.. "nothing) x this percent per melee hit you take, before the attacker's armour; it is leech, so it "
				.. "recovers over time within maxLifeLeechRate per second" }
	end },
	{ "^Enemies you Attack Reflect (%d+) Physical Damage to you$", false, function(out, amount)
		local env = U.env()
		local skill = env and env.player and env.player.mainSkill
		if not (skill and skill.skillTypes[SkillType.Attack]) then
			return { values = { perHit = amount }, how = "make an attack the main skill (set_main_skill) to get a rate" }
		end
		local hits = U.hitsPerSecond(out)
		return { values = { perHit = amount, hitsPerSecond = round(hits), perSecond = round(amount * hits) },
			how = "each attack hit takes this physical damage back, x the main attack's hits per second (Speed x "
				.. "HitChance x hits per use), before your own mitigation" }
	end },
})

return M
