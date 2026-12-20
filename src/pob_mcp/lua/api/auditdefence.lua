-- build_audit checks on defences and utility: ailment mitigation, red-map floors from guide('endgame'), spell
-- suppression left short of its cap, and the guard, movement, curse and flask slots an endgame build fills.
local U = POBMCP.util

local AILMENTS = {
	{ name = "Freeze", flags = { "FreezeImmune", "ElementalAilmentImmune" }, how = "a flask 'of Heat' suffix, Brine King pantheon or 'cannot be frozen' gear" },
	{ name = "Chill", flags = { "ChillImmune", "ElementalAilmentImmune" }, how = "a flask 'of Heat' suffix or 'unaffected by chill' gear" },
	{ name = "Shock", flags = { "ShockImmune", "ElementalAilmentImmune" }, how = "a flask 'of Grounding' suffix or avoid-shock passives" },
	{ name = "Ignite", flags = { "IgniteImmune", "ElementalAilmentImmune" }, how = "a flask 'of Dousing' suffix or avoid-ignite passives" },
	{ name = "Bleed", flags = { "BleedImmune" }, how = "a flask 'of Staunching' suffix or bleed immunity passives" },
	{ name = "CorruptedBlood", label = "Corrupted Blood", flags = { "CorruptedBloodImmune" }, how = "a flask 'of Staunching' suffix" },
	{ name = "Poison", flags = { "PoisonImmune" }, how = "a flask 'of Curing' suffix or avoid-poison passives" },
}

local function equippedFlasks()
	local tab, out = U.build().itemsTab, {}
	for _, slot in ipairs(tab.orderedSlots) do
		local item = slot.slotName:find("^Flask") and slot.selItemId ~= 0 and tab.items[slot.selItemId]
		if item and item.type == "Flask" then
			out[#out + 1] = { slot = slot.slotName, item = item }
		end
	end
	return out
end

-- WHY: PoB applies a flask's effect only while its slot is toggled active, so an off flask's immunity still counts here;
-- buff lines sit in buffModList and immunity suffixes in modList.
local function flaskImmunity(flasks, flags)
	for _, entry in ipairs(flasks) do
		for _, list in ipairs({ entry.item.buffModList or {}, entry.item.modList or {} }) do
			for _, mod in ipairs(list) do
				for _, flag in ipairs(flags) do
					if mod.type == "FLAG" and mod.name == flag then
						return true
					end
				end
			end
		end
	end
	return false
end

local function mitigated(output, ailment, flasks)
	if ailment.name == "CorruptedBlood" then
		return output.CorruptedBloodImmunity or flaskImmunity(flasks, ailment.flags)
	end
	return (output[ailment.name .. "AvoidChance"] or 0) >= 100 or output["Self" .. ailment.name .. "Effect"] == 0
		or flaskImmunity(flasks, ailment.flags)
end

local function ailments(add, level)
	if level < 80 then
		return
	end
	local output, flasks = U.output(), equippedFlasks()
	for _, ailment in ipairs(AILMENTS) do
		if not mitigated(output, ailment, flasks) then
			local avoid = output[ailment.name .. "AvoidChance"]
			add("consider", "ailments", string.format("No %s immunity%s", ailment.label or ailment.name,
				avoid and avoid > 0 and string.format(" (%d%% avoid)", avoid) or ""), ailment.how .. "; guide('layering') lists the options")
		end
	end
end

local FLOORS = {
	{ "PhysicalMaximumHitTaken", 10000, "Physical max hit" },
	{ "ChaosMaximumHitTaken", 8000, "Chaos max hit" },
}

local function floors(add, level)
	if level < 90 then
		return
	end
	local output = U.output()
	local function short(label, value, floor, how)
		if value and value < floor then
			add("consider", "defences", string.format("%s is %d with the current config, under the %d red-map floor from guide('endgame')",
				label, value, floor), how)
		end
	end
	for _, entry in ipairs(FLOORS) do
		short(entry[3], output[entry[1]], entry[2], "rank_passives(stat='" .. entry[1] .. "') and guide('layering')")
	end
	local ele = math.min(output.FireMaximumHitTaken or math.huge, output.ColdMaximumHitTaken or math.huge,
		output.LightningMaximumHitTaken or math.huge)
	short("Elemental max hit", ele < math.huge and ele or nil, 15000, "max resistances, ES/life and rank_passives(stat='TotalEHP')")
	local ci = U.env().player.modDB:Flag(nil, "ChaosInoculation")
	if ci or (output.EnergyShield or 0) > (output.Life or 0) then
		short("Energy shield", output.EnergyShield, 8000, "rank_passives(stat='EnergyShield') or rank_item_mods(slot, stat='EnergyShield')")
	else
		short("Life", output.Life, 5000, "rank_passives(stat='Life') or rank_item_mods(slot, stat='Life')")
	end
end

local function suppression(add)
	local chance = U.output().SpellSuppressionChance or 0
	if chance >= 1 and chance <= 99 then
		add("consider", "defences", string.format("Spell suppression is %d%%: invested but not capped at 100%%", chance),
			"rank_passives(stat='SpellSuppressionChance') or rank_item_mods(slot, stat='SpellSuppressionChance'); or respec it into another layer")
	end
end

local UTILITY = {
	{ types = { SkillType.Guard }, label = "guard skill (Steelskin, Molten Shell, Immortal Call)" },
	{ types = { SkillType.Travel, SkillType.Blink }, label = "movement skill (Flame Dash, Frostblink, Leap Slam, Dash)" },
	{ types = { SkillType.Hex, SkillType.Mark, SkillType.AppliesCurse }, label = "curse or mark" },
}

local function hasSkill(types)
	for _, skill in ipairs(U.env().player.activeSkillList) do
		if not skill.skillFlags.disable then
			for _, skillType in ipairs(types) do
				if skill.skillTypes[skillType] then
					return true
				end
			end
		end
	end
	return false
end

local function flaskGaps(add)
	local ci = U.env().player.modDB:Flag(nil, "ChaosInoculation")
	local life = ci
	for _, entry in ipairs(equippedFlasks()) do
		local item, subType = entry.item, entry.item.base.subType
		life = life or subType == "Life" or subType == "Hybrid"
		if item.rarity == "NORMAL" then
			add("consider", "items", entry.slot .. " is a normal flask with no affixes",
				"craft_rare(base='" .. item.baseName .. "', mods=[...], rarity='magic', equip=true): a prefix and an immunity suffix")
		elseif item.rarity == "MAGIC" and subType == "Utility" and U.clean(item.nameSuffix or "") == "" then
			add("consider", "items", entry.slot .. " is a magic utility flask without a suffix",
				"add a suffix such as 'of Heat' or 'of Staunching' (guide('gear') flasks) for an ailment immunity")
		end
	end
	if not life then
		add("consider", "items", "No Life Flask is equipped", "craft_rare(base='Divine Life Flask', rarity='magic', mods=[...], equip=true)")
	end
end

local function utility(add, level)
	if level < 70 then
		return
	end
	for _, entry in ipairs(UTILITY) do
		if not hasSkill(entry.types) then
			add("consider", "skills", "No enabled " .. entry.label .. " in the build", "add_skill_group(gems=[...]) in a free socket")
		end
	end
	flaskGaps(add)
end

return function(add)
	local level = U.build().characterLevel or 1
	ailments(add, level)
	floors(add, level)
	suppression(add)
	utility(add, level)
end
