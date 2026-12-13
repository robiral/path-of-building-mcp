-- Checks the build against restriction lines PoB does not enforce (which minions, heralds, flasks or keystones it may
-- have) and names what breaks each rule.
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

U.addGapEstimates({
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
})

return M
