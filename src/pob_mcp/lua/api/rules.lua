-- Checks the build against restriction lines PoB does not enforce (which minions, heralds, flasks or keystones it may
-- have, which weapons Fissure's supported skills need, what Eternal and Guardian's Blessing switch off, which tree
-- jewels the Delirious bloodline leaves working) and names what breaks each rule.
local U = POBMCP.util
local M = {}

local function enabledSkills()
	local found, seen = {}, {}
	for _, skill in ipairs(U.env().player.activeSkillList or {}) do
		local name = skill.activeEffect.grantedEffect.name
		if not (skill.skillFlags or {}).disable and not seen[name] then
			seen[name] = true
			found[#found + 1] = { skill = skill, name = name }
		end
	end
	return found
end

local function result(broken, key, how)
	return { values = { followsRule = #broken == 0, [key] = broken }, how = "PoB does not enforce this line; " .. how }
end

-- WHY: a rule names minions in the plural with their skill's verb ("Raised Zombies"), while the build's skills read
-- "Raise Zombie" and their minions "Raised Zombie" or "Spectral Wolf Companion"; the singular noun matches both.
local function minionKind(text)
	local noun = text:gsub("^Raised ", ""):gsub("^Summoned ", "")
	return (noun:gsub("%a+", function(word)
		return (word:gsub("ves$", "f"):gsub("s$", ""))
	end))
end

local function onlyMinions(kinds)
	local minions = U.build().data.minions
	local others = {}
	for _, entry in ipairs(enabledSkills()) do
		if entry.skill.skillTypes[SkillType.CreatesMinion] then
			local names = { entry.name }
			for _, id in ipairs(entry.skill.minionList or {}) do
				names[#names + 1] = minions[id] and minions[id].name
			end
			local allowed = false
			for _, name in ipairs(names) do
				for _, kind in ipairs(kinds) do
					allowed = allowed or name:find(kind, 1, true) ~= nil
				end
			end
			if not allowed then
				others[#others + 1] = entry.name
			end
		end
	end
	return result(others, "otherMinionSkills", "these enabled skills create other minions, which the build cannot have "
		.. "(PoB still counts them)")
end

local function flasks(kind)
	local itemsTab, names = U.build().itemsTab, {}
	for i = 1, 5 do
		local slot = itemsTab.slots["Flask " .. i]
		local item = slot and slot.selItemId and itemsTab.items[slot.selItemId]
		if item and item.base.flask and item.base.flask[kind] then
			names[#names + 1] = item.title or item.name
		end
	end
	return names
end

-- WHY: the estimate gets the line but not its gem, so the support is found by the stat behind the line.
local function supportedWith(skill, stat)
	for _, effect in ipairs(skill.effectList or {}) do
		if effect.grantedEffect.support and isValueInArray(effect.grantedEffect.stats or {}, stat) then
			return true
		end
	end
	return false
end

-- WHY: PoB gives the support no weapon types, so it still applies the supported skills; the weapons the support allows
-- are those of the Fissure it triggers (axes, maces, sceptres, staves or unarmed, poedb).
local function fissureWeapons()
	local allowed = U.build().data.skills.TriggeredSupportFissure.weaponTypes
	local broken = {}
	for _, entry in ipairs(enabledSkills()) do
		local weapon = entry.skill.actor.weaponData1.type
		if supportedWith(entry.skill, "supported_skill_can_only_use_axe_mace_and_staff") and not allowed[weapon] then
			broken[#broken + 1] = entry.name .. " (" .. weapon .. ")"
		end
	end
	return result(broken, "skillsWithOtherWeapons", "the main hand weapon cannot use these supported skills, while PoB "
		.. "still calculates them; wield an axe, mace, sceptre or staff (or remove the support)")
end

-- WHY: every copy counts here (the same minion skill may sit in a supported group and in another one).
local function supportedSkills(stat)
	local found = {}
	for _, skill in ipairs(U.env().player.activeSkillList or {}) do
		if not (skill.skillFlags or {}).disable and supportedWith(skill, stat) then
			found[#found + 1] = { skill = skill, name = skill.activeEffect.grantedEffect.name }
		end
	end
	return found
end

local function eternalBlessing()
	local disabled = {}
	if #supportedSkills("skill_aura_also_disables_non_blessing_mana_reservation_skills") > 0 then
		for _, entry in ipairs(enabledSkills()) do
			if (entry.skill.skillData.ManaReservedBase or 0) > 0 then
				disabled[#disabled + 1] = entry.name
			end
		end
	end
	return result(disabled, "disabledSkills", "these skills reserve mana and are not blessings, so the supported aura "
		.. "disables them, while PoB still applies them and their reservation")
end

-- WHY: the gem supports minion skills through its own minion half, which carries a different stat.
local GUARDIAN_MINIONS = "support_guardians_blessing_summoned_minions_are_guardians_blessing_minions"
local GUARDIAN_AURAS = "support_guardians_blessing_aura_only_enabled_while_support_minion_is_summoned"

local function guardiansBlessing()
	local withMinions, auras = {}, {}
	for _, entry in ipairs(supportedSkills(GUARDIAN_MINIONS)) do
		withMinions[entry.skill.socketGroup or entry] = true
	end
	for _, entry in ipairs(supportedSkills(GUARDIAN_AURAS)) do
		if not withMinions[entry.skill.socketGroup or entry] then
			auras[#auras + 1] = entry.name
		end
	end
	return result(auras, "aurasWithoutMinions", "no minion skill in these auras' group is supported too, so they do "
		.. "not apply to you, while PoB still applies them; add a minion skill to the group")
end

-- WHY: Passage jewels are the ones carrying the 'Passage' line (Intuitive Leap); Mycelium Core is the Blightcore base.
local function stillWorks(item)
	if item.base.subType == "Cluster" or item.base.subType == "Blightcore" then
		return true
	end
	for _, modLine in ipairs(item.explicitModLines or {}) do
		if U.clean(modLine.line) == "Passage" then
			return true
		end
	end
	return false
end

local function treeJewelsWithoutEffect()
	local build, names = U.build(), {}
	for nodeId, itemId in pairs(build.spec.jewels) do
		local item = build.spec.allocNodes[nodeId] and build.itemsTab.items[itemId]
		if item and not stillWorks(item) then
			names[#names + 1] = item.title or item.name
		end
	end
	table.sort(names)
	return result(names, "jewelsWithNoEffect", "these jewels socketed in the tree have no effect, while PoB still applies "
		.. "them; remove them or use cluster, Passage or Mycelium jewels")
end

U.addGapEstimates({
	{ "^Supported Skills can only be used with Axes, Maces, Sceptres or Staves$", false, fissureWeapons },
	{ "^Non%-Cluster, Non%-Passage, Non%-Mycelium Jewels Socketed in your Passive Skill Tree have no effect$", false,
		treeJewelsWithoutEffect },
	{ "^Your Non%-Blessing Skills which Reserve Mana are Disabled while you have an Aura from a Supported Skill on you$",
		false, eternalBlessing },
	{ "^Supported Skills cannot apply Auras on you unless you have Minions from a Supported Skill$", false,
		guardiansBlessing },
	{ "^Cannot have Minions other than (.+)$", false, function(_, allowed)
		return onlyMinions({ minionKind(allowed) })
	end },
	{ "^You cannot have Non%-Spectre Minions$", false, function()
		return onlyMinions({ "Spectre" })
	end },
	{ "^You cannot have non%-Golem Minions$", false, function()
		return onlyMinions({ "Golem" })
	end },
	{ "^You cannot have Non%-Animated, Non%-Manifested Minions$", false, function()
		return onlyMinions({ "Animate", "Manifest" })
	end },
	{ "^You can only have one Herald$", false, function()
		local heralds = {}
		for _, entry in ipairs(enabledSkills()) do
			if entry.skill.skillTypes[SkillType.Herald] then
				heralds[#heralds + 1] = entry.name
			end
		end
		return { values = { followsRule = #heralds <= 1, heralds = heralds },
			how = "PoB does not enforce this line; only one of these heralds can be active, while PoB applies them all" }
	end },
	{ "^Cannot be used with Chaos Inoculation$", false, function()
		local inoculated = U.env().player.modDB:Flag(nil, "ChaosInoculation") and { "Chaos Inoculation" } or {}
		return result(inoculated, "conflicts", "with Chaos Inoculation the item cannot be used, while PoB still applies "
			.. "its modifiers")
	end },
	{ "^Can't use (%a+) Flasks$", false, function(_, kind)
		return result(flasks(kind:lower()), "flasksThatCannotBeUsed", "these equipped " .. kind:lower() .. " flasks "
			.. "cannot be used, while PoB still counts them; remove them or turn them off (set_flask_active)")
	end },
	{ "^This Gem can only Support Skill Gems requiring Level (%d+) or lower$", false, function(_, level)
		local tooHigh = {}
		for _, entry in ipairs(enabledSkills()) do
			local required = entry.skill.activeEffect.grantedEffectLevel.levelRequirement or 0
			if supportedWith(entry.skill, "local_support_gem_max_skill_level_requirement_to_support") and required > level then
				tooHigh[#tooHigh + 1] = entry.name .. " (requires level " .. required .. ")"
			end
		end
		return result(tooHigh, "skillsItCannotSupport", "the support does not apply to these gems, while PoB still "
			.. "applies it; lower their gem level or support them otherwise")
	end },
	{ "^You cannot have more than (%d+) Summoned Totems of the same type$", false, function(out, cap)
		if not U.env().player.mainSkill.skillFlags.totem then
			return { how = "make a totem skill the main skill (set_main_skill) to cap its totems" }
		end
		local limit = out.ActiveTotemLimit
		local estimate = { values = { pobTotemLimit = limit, totemsOfThisType = math.min(limit, cap) },
			how = "PoB counts the main skill's full totem limit for 'per summoned totem' modifiers and totem bleeds; this "
				.. "line caps one totem type, so the config sets the summoned totems to the cap (add other totem types "
				.. "back if the build also has them)" }
		if limit > cap then
			estimate.config = { TotemsSummoned = cap }
		end
		return estimate
	end },
})

return M
