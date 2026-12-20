-- build_audit checks on how the build is put together: items and jewels PoB ignores, minion gear, keystones that
-- cancel what the build invests in, accuracy, trigger rates, links, minion counts and unparsed ascendancy lines.
local U = POBMCP.util

local function equippedIn(tab, slot)
	return slot.selItemId and slot.selItemId ~= 0 and tab.items[slot.selItemId] or nil
end

-- INVARIANT: the slots CalcSetup.initEnv skips (Graft and Wickerman slots off their tree version, Ring 3 without the
-- AdditionalRingSlot flag); weapon swap slots are not skipped there and stay out of this list.
local function ignoredSlot(slotName, version, env)
	if slotName == "Graft 1" or slotName == "Graft 2" then
		return not version:find("3_27") and "grafts only exist on 3.27 trees"
	elseif slotName == "Head" or slotName == "Body" or slotName == "Arm" or slotName == "Leg" then
		return not version:find("3_30") and "the Wickerman slots only exist on 3.30 trees"
	elseif slotName == "Ring 3" then
		return not env.modDB:Flag(nil, "AdditionalRingSlot") and "a third ring needs The Unseen Hand (or another source of an extra ring slot)"
	end
end

local function ignoredItems(add)
	local build, env = U.build(), U.env()
	local tab, version = build.itemsTab, tostring(build.spec.treeVersion or "")
	for _, slot in ipairs(tab.orderedSlots) do
		local item = equippedIn(tab, slot)
		local reason = item and ignoredSlot(slot.slotName, version, env)
		if reason then
			add("fix", "items", string.format("%s holds '%s' but PoB ignores it: %s", slot.slotName, U.clean(item.name), reason),
				"remove_item(slot='" .. slot.slotName .. "') or change the tree version / allocate the slot's source")
		elseif item and slot.nodeId and not env.allocNodes[slot.nodeId] then
			add("fix", "jewels", string.format("%s holds '%s' but the socket is not allocated, so it does nothing", slot.slotName,
				U.clean(item.name)), "allocate_passives([" .. slot.nodeId .. "]) or move the jewel to an allocated socket")
		end
	end
end

local function minionGear(add)
	local tab = U.build().itemsTab
	local active = tab.itemSets[tab.activeItemSetId]
	for _, skill in ipairs(U.env().player.activeSkillList) do
		if skill.activeEffect.grantedEffect.minionHasItemSet and skill.minion and skill.minion.itemSet == active then
			add("fix", "minions", string.format("%s equips the player's own item set ('%s') on its minion", skill.activeEffect.grantedEffect.name,
				U.clean(active.title or "Default")), "give the minion its own item set (manage_loadouts or PoB's Items tab) and pick it as the skill's minion item set")
		end
	end
end

local function invested(modDB, kinds, names)
	local count = 0
	for _, kind in ipairs(kinds) do
		for _, row in ipairs(modDB:Tabulate(kind, nil, unpack(names))) do
			local source = tostring(row.mod.source or "")
			if (source:find("^Tree") or source:find("^Item:")) and (tonumber(row.value) or 0) > 0 then
				count = count + 1
			end
		end
	end
	return count
end

local ELEMENTAL = { "FireDamage", "ColdDamage", "LightningDamage", "ElementalDamage", "ChaosDamage", "FireMin", "FireMax", "ColdMin",
	"ColdMax", "LightningMin", "LightningMax", "ChaosMin", "ChaosMax" }
local SABOTAGE = {
	{ name = "Resolute Technique", flag = "NeverCrit", kinds = { "BASE", "INC" }, mods = { "CritChance", "CritMultiplier" },
		what = "critical strike chance or multiplier" },
	{ name = "Brutality", flag = "DealNoChaos", support = true, kinds = { "BASE", "INC", "MORE" }, mods = ELEMENTAL,
		what = "elemental or chaos damage" },
	{ name = "Avatar of Fire", kinds = { "BASE", "INC", "MORE" }, mods = { "ChaosDamage", "ChaosMin", "ChaosMax", "PoisonChance",
		"ImpaleChance" }, what = "chaos damage, poison or impale" },
}

local function sabotage(add)
	local env = U.env()
	local modDB, skill = env.player.modDB, env.player.mainSkill
	for _, rule in ipairs(SABOTAGE) do
		local active = env.keystonesAdded[rule.name] and (not rule.flag or modDB:Flag(nil, rule.flag))
		if rule.support then
			active = skill and skill.skillModList:Flag(skill.skillCfg, "DealNoFire") and skill.skillModList:Flag(skill.skillCfg, "DealNoCold")
				and skill.skillModList:Flag(skill.skillCfg, "DealNoLightning") and skill.skillModList:Flag(skill.skillCfg, rule.flag)
		end
		local count = active and invested(modDB, rule.kinds, rule.mods) or 0
		if count > 0 then
			add("fix", "keystones", string.format("%s cancels %d tree or item modifier%s to %s", rule.name, count, count == 1 and "" or "s",
				rule.what), "mod_sources(mod_name=[...]) lists them; respec them (rank_passives mode='remove') or drop " .. rule.name)
		end
	end
end

local function pools(add)
	local env, output = U.env(), U.output()
	local modDB = env.player.modDB
	if modDB:Flag(nil, "EnergyShieldProtectsMana") and (output.EnergyShield or 0) == 0 then
		add("fix", "keystones", "Eldritch Battery is allocated but the build has no energy shield to protect mana with",
			"deallocate_passives(['Eldritch Battery']) or add energy shield (rank_item_mods(slot, stat='EnergyShield'))")
	end
	if not modDB:Flag(nil, "ChaosInoculation") then
		return
	end
	local tab = U.build().itemsTab
	for _, slot in ipairs(tab.orderedSlots) do
		local item = slot.slotName:find("^Flask") and equippedIn(tab, slot)
		if item and item.base and item.base.subType == "Life" then
			add("fix", "items", string.format("%s is a Life Flask, which does nothing under Chaos Inoculation", slot.slotName),
				"replace it with a utility flask (craft_rare(base='Quicksilver Flask', rarity='magic', ...))")
		end
	end
end

local function hitChances(output)
	if output.MainHand or output.OffHand then
		return { { "Main Hand", output.MainHand and output.MainHand.AccuracyHitChance }, { "Off Hand", output.OffHand and output.OffHand.AccuracyHitChance } }
	end
	return { { "Hits", output.AccuracyHitChance } }
end

-- WHY: PoB's enemy defaults to map level, so below level 70 the shortfall describes leveling, not the build.
local function accuracy(add)
	local env, output = U.env(), U.output()
	if (U.build().characterLevel or 1) < 70 then
		return
	end
	local skill = env.player.mainSkill
	if skill and skill.skillFlags.attack then
		for _, pass in ipairs(hitChances(output)) do
			if pass[2] and pass[2] < 99 then
				local crit = (output.CritChance or 0) > 0 and string.format("; crits roll accuracy twice, so %.0f%% of crits are lost too",
					100 - pass[2]) or ""
				add("consider", "accuracy", string.format("%s hit the enemy %.0f%% of the time against its evasion%s", pass[1], pass[2], crit),
					"rank_passives(stat='Accuracy') or rank_item_mods(slot, stat='Accuracy'); Resolute Technique or 'cannot be evaded' skip the roll")
			end
		end
	end
	local minion = env.minion and env.minion.mainSkill
	local minionChance = output.Minion and output.Minion.AccuracyHitChance
	if minion and minion.skillFlags.attack and minionChance and minionChance < 99 then
		add("consider", "accuracy", string.format("The minion's attacks hit %.0f%% of the time against enemy evasion", minionChance),
			"minion accuracy: search_passives('minion accuracy') or a minion support with accuracy")
	end
end

local function nextBreakpoint()
	local calcsEnv = U.build().calcsTab.calcsEnv or U.env()
	local rows = calcsEnv.player.breakdown and calcsEnv.player.breakdown.TriggerRateCap or {}
	for _, line in ipairs(type(rows) == "table" and rows or {}) do
		local text = type(line) == "string" and U.clean(line) or ""
		if text:find("next breakpoint") then
			return " " .. text
		end
	end
	return ""
end

local function triggers(add)
	local skill, output = U.env().player.mainSkill, U.output()
	local cap = output.TriggerRateCap
	if not (skill and skill.skillData.triggered and not skill.skillFlags.globalTrigger and cap and cap > 0) then
		return
	end
	local rate, source = output.SkillTriggerRate or 0, output.EffectiveSourceRate or 0
	if rate < 0.9 * cap then
		local why = source < cap and "the source skill is too slow" or "its trigger condition (crit chance, hits) holds too rarely"
		add("consider", "triggers", string.format("The triggered skill fires %.2f times a second of a %.2f cap: %s", rate, cap, why),
			"raise the source skill's speed (rank_passives(stat='Speed')) or its trigger chance; guide('triggers')")
	elseif source > 1.5 * cap then
		add("consider", "triggers", string.format("The source skill triggers %.2f times a second against a %.2f cap: the extra speed is wasted.%s",
			source, cap, nextBreakpoint()), "move speed into damage, or add cooldown recovery to reach the next breakpoint")
	end
end

local function links(add)
	local build = U.build()
	local group = build.skillsTab.socketGroupList[build.mainSocketGroup]
	if not group then
		return
	end
	if not group.slot then
		if #group.gemList > 1 then
			add("consider", "skills", "The main skill group is not socketed in an item, so PoB assumes its links and colours",
				"update_skill_group(index, slot='Body Armour') puts it in an item with enough linked sockets")
		end
		return
	end
	local slot = build.itemsTab.slots[group.slot]
	local item = slot and equippedIn(build.itemsTab, slot)
	if not (item and item.sockets and item.sockets[1]) or item.sockets.colourAlwaysMatches then
		return
	end
	local missing = {}
	for _, effect in ipairs(U.env().player.mainSkill and U.env().player.mainSkill.effectList or {}) do
		if effect.srcInstance and effect.socketQuality == 0 and U.indexOf(group.gemList, effect.srcInstance) then
			missing[#missing + 1] = effect.grantedEffect.name
		end
	end
	if missing[1] then
		add("consider", "skills", string.format("%s sit%s in a socket of another colour (no matching-socket quality)",
			table.concat(missing, ", "), missing[2] and "" or "s"), "recolour the sockets (Chromatic Orbs, Vorici) and write the new 'Sockets:' line with equip_item")
	end
end

local function skillCount(skill)
	local group = skill.socketGroup
	if group and group.groupCount then
		return group.groupCount
	end
	for _, gem in ipairs(group and group.gemList or {}) do
		if gem.gemData and gem.gemData.grantedEffect == skill.activeEffect.grantedEffect then
			return gem.count or 1
		end
	end
	return 1
end

local function minionCount(add)
	local env, output = U.env(), U.output()
	local main = env.player.mainSkill
	local limit = output.ActiveMinionLimit
	if not (main and main.minion and limit and limit > 1) then
		return
	end
	local total = 0
	for _, skill in ipairs(env.player.activeSkillList) do
		if skill.activeEffect.grantedEffect == main.activeEffect.grantedEffect and skill.socketGroup and skill.socketGroup.includeInFullDPS then
			total = total + skillCount(skill)
		end
	end
	if total > 0 and total < limit then
		add("consider", "minions", string.format("Full DPS counts %d %s of the %d the build can keep up", total,
			main.activeEffect.grantedEffect.name, limit), "set the gem's count to the minion limit in PoB's Skills tab so Full DPS adds every minion")
	end
end

local function ascendancyLines(add, lines)
	for _, entry in ipairs(lines) do
		add("consider", "coverage", string.format("%s: '%s' is not calculated by PoB (%s)", entry.name, entry.line, entry.model),
			string.format("unsupported_mechanics(scope='build', query=%q) shows the model or estimate", entry.query))
	end
end

return function(add, context)
	ignoredItems(add)
	minionGear(add)
	sabotage(add)
	pools(add)
	accuracy(add)
	triggers(add)
	links(add)
	minionCount(add)
	ascendancyLines(add, context.ascendancy)
end
