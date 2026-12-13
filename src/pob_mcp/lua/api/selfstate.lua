-- Lines that decide a Configuration condition on you: hexes from socketed curses or curse auras that also affect you or
-- hexes reflected away, Blind reflected to you, ailments removed when you use a flask or warcry, ground and banner
-- effects that linger after you leave them, Energy Shield Recharge that damage does not stop, the damage Vaal Molten
-- Shell reflects, and Lingering Blades that Animate Weapon animates.
local U = POBMCP.util
local M = {}

local AILMENTS = { "conditionIgnited", "conditionScorched", "conditionChilled", "conditionFrozen", "conditionBrittle",
	"conditionShocked", "conditionSapped", "conditionBleeding", "conditionPoisoned" }
local DAMAGING = { "conditionIgnited", "conditionBleeding", "conditionPoisoned" }
local HEX_LINE = "Hexes applied by Socketed Curse Skills are Reflected back to you"
local AURA_LINE = "Curse Auras from Socketed Skills also affect you"
local BLADE_SOURCES = { ["Bladefall"] = true, ["Bladefall of Trarthus"] = true,
	["Ethereal Knives of Lingering Blades"] = true }

local function round(value)
	return value and U.round(value, 2)
end

local function skills()
	local env = U.env()
	return env and env.player.activeSkillList or {}
end

local function hasSkill(test)
	for _, skill in ipairs(skills()) do
		if test(skill) then
			return true
		end
	end
	return false
end

local function named(name)
	return function(skill)
		return skill.activeEffect.grantedEffect.name == name
	end
end

local function slotsWith(line)
	local items, slots = U.build().itemsTab, {}
	for slotName, slot in pairs(items.slots) do
		local item = slot.selItemId and items.items[slot.selItemId]
		for _, modLine in ipairs(item and item.explicitModLines or {}) do
			if U.clean(modLine.line) == line then
				slots[slotName] = true
			end
		end
	end
	return slots
end

local function socketedHexes(line, auras, what)
	return function()
		local slots, config, hexes, noOption = slotsWith(line), {}, {}, {}
		for _, skill in ipairs(skills()) do
			local group = skill.socketGroup
			if skill.skillTypes[SkillType.Hex] and (skill.skillTypes[SkillType.Aura] or not auras) and group
				and slots[group.slot] then
				local name = skill.activeEffect.grantedEffect.name:gsub("^Vaal ", "")
				local var = "playerCursedWith" .. name:gsub("[^%a]", "")
				if U.configIndex()[var] then
					config[var] = math.max(config[var] or 0, skill.activeEffect.level)
					hexes[#hexes + 1] = name
				else
					noOption[#noOption + 1] = name
				end
			end
		end
		if not next(config) then
			return { values = { hexesOnYou = hexes, noOption = noOption },
				how = "no " .. what .. " PoB can put on you is socketed in this item; socket one (add_skill_group with its "
					.. "slot)" }
		end
		return { config = config, values = { hexesOnYou = hexes, noOption = noOption },
			how = "each " .. what .. " socketed in the item is also on you at the skill's level: apply config (set_config) "
				.. "so PoB curses you with it" }
	end
end

local function hexReflection()
	local input, config, cleared = U.build().configTab.input, {}, {}
	for _, var in ipairs(U.configIndex()) do
		local id = var:match("^playerCursedWith(.+)$")
		if id and not id:find("Mark$") and (tonumber(input[var]) or 0) > 0 then
			config[var] = 0
			cleared[#cleared + 1] = id
		end
	end
	return { config = next(config) and config or nil, values = { hexesCleared = cleared },
		how = "hexes that would be applied to you (from enemies or map mods) are reflected instead, so none is on you: "
			.. "apply config to clear the hexes set under the player's curses (marks are not hexes and stay)" }
end

local function blindBack()
	local env = U.env()
	local enemy = env.enemy.modDB:Flag(nil, "Condition:Blinded")
	if not (enemy or env.player.mainSkill.skillModList:Sum("BASE", nil, "BlindChance") > 0) then
		return { how = "PoB finds no Blind from the main skill or on the enemy, so nothing is reflected; give it a chance "
			.. "to Blind, or set the enemy Blinded (set_config conditionEnemyBlinded)" }
	end
	return { config = { conditionBlinded = true },
		how = "the Blind you inflict is also on you: apply config so PoB applies Blind to you and your 'while Blinded' "
			.. "modifiers count" }
end

local function removes(vars, event)
	return function()
		local input, config, cleared = U.build().configTab.input, {}, {}
		for _, var in ipairs(vars) do
			if input[var] then
				config[var] = false
				cleared[#cleared + 1] = var
			end
		end
		return { config = next(config) and config or nil, values = { cleared = cleared },
			how = "PoB has no uptime for ailments on you: the ones set in Configuration end at each " .. event .. ", so "
				.. "apply config to clear them when you " .. event .. " more often than they are reapplied" }
	end
end

local function linger(var, what, needs, missing)
	return function(_, seconds)
		if needs and not hasSkill(needs) then
			return { values = { lingerSeconds = seconds }, how = missing }
		end
		return { config = { [var] = true }, values = { lingerSeconds = seconds },
			how = string.format("%s keeps affecting you for %g seconds after you leave it: apply config to count it on "
				.. "you while you renew it at least that often", what, seconds) }
	end
end

local function banner(skill)
	return skill.skillTypes[SkillType.Banner]
end

local function wickedWard(out)
	local rate = out.EnergyShieldRecharge or 0
	return { values = { rechargePerSecond = round(rate), rechargeDelaySeconds = round(out.EnergyShieldRechargeDelay),
		perRechargeStart = round(math.min(4 * rate, out.EnergyShield or 0)) },
		how = "PoB's recharge starts after rechargeDelaySeconds without damage; damage then cannot stop it for 4 seconds "
			.. "(Recently), so each start restores at least perRechargeStart even while you are hit" }
end

local function wellwater(out)
	return { values = { rechargePerSecond = round(out.EnergyShieldRecharge),
		rechargeDelaySeconds = round(out.EnergyShieldRechargeDelay) },
		how = "PoB's recharge starts after rechargeDelaySeconds without damage; during the flask's effect damage does "
			.. "not delay it, so rechargePerSecond is sustained recovery while you are hit" }
end

local function moltenShell(out, percent)
	local absorb = out.sharedGuardAbsorb or 0
	if absorb <= 0 or not hasSkill(named("Vaal Molten Shell")) then
		return { how = "add Vaal Molten Shell (add_skill_group); PoB gives its absorb limit while the buff is active" }
	end
	return { config = { VaalMoltenShellDamageMitigated = math.floor(absorb) },
		values = { absorbLimit = round(absorb), reflectedPerSecondAtMost = round(absorb * percent / 100) },
		how = "PoB reflects from the damage the shell took in the last second (Configuration 'Damage mitigated'); "
			.. "it absorbs at most absorbLimit (PoB's guard limit), the upper bound in config: set what it really takes, "
			.. "and make Vaal Molten Shell the main skill to see the reflected damage" }
end

local function animates(skill)
	return skill.activeEffect.grantedEffect.name:find("^Animate Weapon") ~= nil
end

local function leavesBlades(skill)
	return BLADE_SOURCES[skill.activeEffect.grantedEffect.name] == true
end

local function animated(needs, missing)
	return function()
		if not hasSkill(needs) then
			return { how = missing }
		end
		return { config = { animateWeaponLingeringBlade = true },
			how = "Animate Weapon animates the Lingering Blades this build leaves: apply config so PoB gives the animated "
				.. "weapons Lingering Blade damage (PoB's stand-in weapon is close to a Glass Shank)" }
	end
end

local ANIMATE = "add Animate Weapon (add_skill_group) to animate the Lingering Blades; PoB then calculates them"

U.addGapEstimates({
	{ "^" .. HEX_LINE .. "$", false, socketedHexes(HEX_LINE, false, "hex skill") },
	{ "^" .. AURA_LINE .. "$", false, socketedHexes(AURA_LINE, true, "curse aura (a hex Blasphemy supports)") },
	{ "^Hex Reflection$", false, hexReflection },
	{ "^Blind you inflict is Reflected to you$", false, blindBack },
	{ "^Removes Ailments when you use a Flask$", false, removes(AILMENTS, "flask use") },
	{ "^Remove all Damaging Ailments when you Warcry$", false, removes(DAMAGING, "warcry") },
	{ "^Effects of Consecrated Ground you create Linger for ([%d%.]+) seconds$", false,
		linger("conditionOnConsecratedGround", "Consecrated Ground you create") },
	{ "^Effects of Consecrated Ground you create while affected by Zealotry Linger for ([%d%.]+) seconds$", false,
		linger("conditionOnConsecratedGround", "Consecrated Ground you create", named("Zealotry"),
			"add Zealotry (add_skill_group): the line works only while you are affected by it") },
	{ "^Effects of Profane Ground you create Linger for ([%d%.]+) seconds$", false,
		linger("conditionOnProfaneGround", "Profane Ground you create") },
	{ "^Your Banner Buffs Linger on you for ([%d%.]+) seconds after you leave the Area$", false,
		linger("bannerPlanted", "Your placed banner's aura", banner, "add a banner skill (add_skill_group)") },
	{ "^Energy Shield Recharge is not interrupted by Damage if Recharge began Recently$", false, wickedWard },
	{ "^Energy Shield Recharge is not delayed by Damage during Effect$", false, wellwater },
	{ "^Reflects (%d+)%% of Damage taken from Buff as Fire Damage each second,", false, moltenShell },
	{ "^Each Projectile fired remains in the ground as a Lingering Blade$", false, animated(animates, ANIMATE) },
	{ "^Leaves a Lingering Blade in the ground for every Volley$", false, animated(animates, ANIMATE) },
	{ "^%d+ Blades fall per Volley, which will then Linger in the ground$", false, animated(animates, ANIMATE) },
	{ "^Animated Lingering Blades become Bows$", false, animated(leavesBlades, "add a skill that leaves Lingering "
		.. "Blades (Bladefall, Ethereal Knives of Lingering Blades); this Animate Weapon animates them as bows") },
})

return M
