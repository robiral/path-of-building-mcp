-- Numbers for lines about damage reflected back to you: the reflect map mods against the main skill's hits (PoB lists
-- the Punishing and Mirrored map mods but applies nothing for them) and flat reflect from enemies you attack.
local U = POBMCP.util
local M = {}

local MAP_MOD = { Physical = "Punishing", Elemental = "Mirrored" }
local KIND_TYPES = { Physical = { "Physical" }, Elemental = { "Fire", "Cold", "Lightning" } }
local TIER = { HIGH = 3, MED = 2, LOW = 1 }

local function round(value)
	return value and U.round(value, 2)
end

-- WHY: PoB keeps these two affixes out of its Map Prefix lists, so the Map Tier and map mod effect options set them.
local function mapReflect(kind)
	local tab = U.build().configTab
	local input = tab.configSets[tab.activeConfigSetId].input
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

U.addGapEstimates({
	{ "^Prevent %+(%d+)%% of Reflected (%a+) Damage", false, function(out, percent, kind)
		return prevent({ kind })(out, percent)
	end },
	{ "^Prevent %+(%d+)%% of Reflected Damage$", false, prevent({ "Physical", "Elemental" }) },
	{ "^Left ring slot: you and your Minions prevent %+(%d+)%% of Reflected Elemental Damage$", false,
		prevent({ "Elemental" }) },
	{ "^Right ring slot: you and your Minions prevent %+(%d+)%% of Reflected Physical Damage$", false,
		prevent({ "Physical" }) },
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
