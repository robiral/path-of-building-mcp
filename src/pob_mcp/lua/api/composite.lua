-- Explains PoB's summed DPS stats (CombinedDPS, TotalDotDPS, FullDPS), which have no recorded breakdown.
local U = POBMCP.util
local DOT_PARTS = {
	{ "TotalDot", "skill damage over time" }, { "TotalPoisonDPS", "poison" }, { "CausticGroundDPS", "caustic ground" },
	{ "TotalIgniteDPS", "ignite" }, { "IgniteDPS", "ignite" }, { "BurningGroundDPS", "burning ground" },
	{ "BleedDPS", "bleed" }, { "CorruptingBloodDPS", "corrupting blood" }, { "DecayDPS", "decay" },
}

local WITH_PARTS = {
	WithIgniteDPS = { "TotalIgniteDPS", "IgniteDPS" }, WithBleedDPS = { "BleedDPS" }, WithPoisonDPS = { "TotalPoisonDPS" },
	WithImpaleDPS = { "ImpaleDPS" }, WithDotDPS = { "TotalDot" },
}

-- WHY: PoB records no breakdown for the summed DPS stats; mirror CalcOffence's combination so the math is visible.
local function combined(output, ref, showAverage)
	local function num(key)
		return tonumber(output[key]) or 0
	end
	local lines = {}
	local function add(label, key, prefix)
		if num(key) ~= 0 and not (prefix and num(key) == 1) then
			table.insert(lines, string.format("%s%s (%s) %.1f", prefix or "+ ", label, key, num(key)))
		end
	end
	if ref == "TotalDotDPS" or ref == "CombinedDPS" then
		for _, part in ipairs(DOT_PARTS) do
			if not (part[1] == "IgniteDPS" and output.TotalIgniteDPS) then
				add(part[2], part[1])
			end
		end
		if ref == "TotalDotDPS" then
			table.insert(lines, string.format("= %.1f (capped at %d)", num("TotalDotDPS"), data.misc.DotDpsCap))
			return lines
		end
		local base = showAverage and "AverageDamage" or "TotalDPS"
		table.insert(lines, 1, string.format("%.1f %s (%s)", num(base), showAverage and "average damage" or "hit DPS", base))
		add("impale", "ImpaleDPS")
		add("mirage", "MirageDPS")
		add("culling strike multiplier", "CullMultiplier", "x ")
		add("reservation DPS multiplier", "ReservationDpsMultiplier", "x ")
		table.insert(lines, string.format("= %.1f", num("CombinedDPS")))
		return lines
	end
	local partial = WITH_PARTS[ref]
	if partial then
		local base = showAverage and "AverageDamage" or "TotalDPS"
		table.insert(lines, string.format("%.1f %s (%s)", num(base), showAverage and "average damage" or "hit DPS", base))
		for _, key in ipairs(partial) do
			if num(key) ~= 0 then
				table.insert(lines, string.format("+ %.1f (%s)", num(key), key))
				break
			end
		end
		table.insert(lines, string.format("= %.1f", num(ref)))
		return lines
	end
	if ref == "CombinedAvg" then
		table.insert(lines, string.format("%.1f average damage (AverageDamage)", num("AverageDamage")))
		add("poison damage", "TotalPoisonAverageDamage")
		add("damage per ignite", "IgniteDamage")
		add("bleed damage", "BleedDamage")
		add("impale", "ImpaleDPS")
		table.insert(lines, string.format("= %.1f", num("CombinedAvg")))
		return lines
	end
	if ref == "FullDPS" then
		for _, skill in ipairs(output.SkillDPS or {}) do
			table.insert(lines, string.format("+ %s x%d: %.1f", U.clean(skill.name), skill.count or 1, skill.dps or 0))
		end
		table.insert(lines, string.format("= %.1f (skills with 'include in full DPS'; see full_dps)", num("FullDPS")))
		return lines
	end
end

local DOT_TYPES = { "Physical", "Lightning", "Cold", "Fire", "Chaos" }

-- Non-stacking skill DoT: PoB keeps a breakdown per damage type but none for their sum.
local function totalDot(output)
	local lines, keys = {}, {}
	for _, damageType in ipairs(DOT_TYPES) do
		local value = tonumber(output[damageType .. "Dot"]) or 0
		if value > 0 then
			table.insert(lines, string.format("+ %.1f %s damage over time (%sDot)", value, U.lower(damageType), damageType))
			table.insert(keys, damageType .. "Dot")
		end
	end
	if #keys == 0 then
		return nil
	end
	local instance = tonumber(output.TotalDotInstance) or 0
	local total = tonumber(output.TotalDot) or 0
	if instance > 0 and math.abs(total - instance) > 0.05 then
		table.insert(lines, string.format("x %.2f (attached brands / stacking multiplier)", total / instance))
	end
	table.insert(lines, string.format("= %.1f", total))
	return lines, keys
end

local GROUND = { BurningGroundDPS = "burning ground", CausticGroundDPS = "caustic ground", CorruptingBloodDPS = "corrupting blood" }
local GAIN = { ManaLeechGainRate = "Mana", LifeLeechGainRate = "Life", EnergyShieldLeechGainRate = "EnergyShield" }

local function hitAverage(output, key)
	local src, prefix = output, ""
	if output.PhysicalHitAverage == nil and type(output.MainHand) == "table" then
		src, prefix = output.MainHand, "MainHand."
	end
	local lines, parts = {}, {}
	for _, damageType in ipairs(DOT_TYPES) do
		local value = tonumber(src[damageType .. "HitAverage"]) or 0
		if value > 0 then
			table.insert(lines, string.format("+ %.1f %s damage per hit (%sHitAverage)", value, U.lower(damageType), damageType))
			table.insert(parts, { breakdown = prefix .. damageType })
		end
	end
	if #lines == 0 then
		return nil
	end
	table.insert(lines, string.format("= %.1f average hit (no critical strike effect to average in)", tonumber(src.AverageHit) or 0))
	if key == "AverageDamage" then
		table.insert(lines, string.format("x %s%% hit chance = %.1f average damage", U.fmt(src.HitChance or 100), tonumber(src.AverageDamage) or 0))
	end
	return lines, parts
end

-- WHY: these values are recorded without a breakdown on some code paths (no crit, non-stacking ignite, skill-made ground effects).
local function derived(output, key, actor)
	local function num(name)
		return tonumber(output[name]) or 0
	end
	if key == "AverageHit" or key == "AverageDamage" then
		return hitAverage(output, key)
	end
	if GROUND[key] and num(key) > 0 and math.abs(num(key) - num("TotalDotInstance")) < 0.05 then
		local _, keys = totalDot(output)
		local parts = {}
		for _, dotKey in ipairs(keys or {}) do
			table.insert(parts, { breakdown = dotKey })
		end
		return { string.format("The skill's own damage over time is dealt as %s:", GROUND[key]),
			string.format("= %.1f per second (TotalDotInstance)", num(key)) }, parts
	end
	local pool = GAIN[key]
	if pool then
		return { string.format("%.1f leech per second (%sLeechRate)", num(pool .. "LeechRate"), pool),
			string.format("+ %.1f gained on hit per second (%sOnHitRate)", num(pool .. "OnHitRate"), pool),
			string.format("= %.1f", num(key)) }, { { breakdown = pool .. "Leech" } }
	end
	local minion = actor and actor.mainSkill and actor.mainSkill.minion
	if key == "ActiveMinionLimit" and minion and minion.minionData and minion.minionData.limit then
		local limit = minion.minionData.limit
		return { string.format("%s (%s, from the skill and modifiers) x more multipliers, rounded down = %d", limit, U.clean(actor.mainSkill.activeEffect.grantedEffect.name), num(key)) },
			{ { label = limit, modName = limit, cfg = "skill" }, { label = "More minion limit", modName = "ActiveMinionLimit", cfg = "skill" } }
	end
	if key == "TotalDot" or key == "TotalDotInstance" then
		local lines, keys = totalDot(output)
		local parts = {}
		for _, dotKey in ipairs(keys or {}) do
			table.insert(parts, { breakdown = dotKey })
		end
		return lines, parts
	end
	if key == "IgniteDamage" and num("IgniteDPS") > 0 then
		return {
			string.format("%.1f ignite DPS (IgniteDPS)", num("IgniteDPS")),
			string.format("x %.2fs ignite duration (IgniteDuration)", num("IgniteDuration")),
			string.format("= %.1f damage per ignite", num("IgniteDamage")),
		}, { { breakdown = "IgniteDPS" }, { breakdown = "IgniteDuration" } }
	end
	if key == "BurningGroundDPS" and num(key) > 0 then
		if math.abs(num(key) - num("TotalDotInstance")) < 0.05 then
			return {
				"The skill's own damage over time is dealt as burning ground:",
				string.format("= %.1f per second (TotalDotInstance)", num(key)),
			}, { { breakdown = "FireDot" } }
		end
		return {
			"base burning ground DPS (DropsBurningGround)",
			"x (1 + increased fire/elemental damage) x more multipliers x (1 + fire damage over time multiplier)",
			"x enemy fire resistance and damage taken",
			string.format("= %.1f per second", num(key)),
		}, {
			{ label = "Base burning ground", modName = "DropsBurningGround" },
			{ label = "Fire damage over time", modName = { "Damage", "FireDamage", "ElementalDamage", "DotMultiplier", "FireDotMultiplier" }, cfg = "dot" },
		}
	end
end

return { combined = combined, derived = derived }
