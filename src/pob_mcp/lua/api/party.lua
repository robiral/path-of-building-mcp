-- Party tab: import the buffs another build exports (auras, curses, warcries, links, party member stats, enemy
-- conditions and mods), set them as raw text, or clear them.
local U = POBMCP.util
local M = {}

local DESTINATIONS = {
	all = "All", partymemberstats = "Party Member Stats", stats = "Party Member Stats", aura = "Aura", auras = "Aura",
	curse = "Curse", curses = "Curse", warcry = "Warcry Skills", warcries = "Warcry Skills", warcryskills = "Warcry Skills",
	link = "Link Skills", links = "Link Skills", linkskills = "Link Skills", enemyconditions = "EnemyConditions",
	enemymods = "EnemyMods",
}
local BUFFERS = {
	["Party Member Stats"] = { edit = "editPartyMemberStats", actor = "modDB", kind = "PartyMemberStats" },
	Aura = { edit = "editAuras", actor = "Aura", kind = "Aura", label = "simpleAuras" },
	Curse = { edit = "editCurses", actor = "Curse", kind = "Curse", label = "simpleCurses" },
	["Warcry Skills"] = { edit = "editWarcries", actor = "Warcry", kind = "Warcry", label = "simpleWarcries" },
	["Link Skills"] = { edit = "editLinks", actor = "Link", kind = "Link", label = "simpleLinks" },
	EnemyConditions = { edit = "enemyCond" },
	EnemyMods = { edit = "enemyMods" },
}

local function partyTab()
	return U.build().partyTab
end

local function destination(name)
	local found = DESTINATIONS[U.lower(name or "all"):gsub("[^%w]", "")]
	if not found then
		U.fail("destination must be all, party member stats, aura, curse, warcry, link, enemy conditions or enemy mods")
	end
	return found
end

local function chooseDestination(tab, name, append)
	local drop = tab.controls.importCodeDestination
	drop.selIndex = isValueInArray(drop.list, name) or 1
	tab.controls.appendNotReplace.state = append and true or false
end

local function setText(tab, name, text, append)
	local buffer = BUFFERS[name]
	local edit = tab.controls[buffer.edit]
	local current = edit.buf or ""
	edit:SetText(append and current ~= "" and (current .. "\n" .. text) or text)
	if buffer.actor == "modDB" then
		tab:ParseBuffs(tab.actor.modDB, edit.buf, buffer.kind, tab.actor.output)
	elseif buffer.actor then
		tab.actor[buffer.actor] = {}
		tab:ParseBuffs(tab.actor[buffer.actor], edit.buf, buffer.kind, tab.controls[buffer.label])
	else
		tab.enemyModList = new("ModList"):ModList()
		tab:ParseBuffs(tab.enemyModList, tab.controls.enemyCond.buf, "EnemyConditions")
		tab:ParseBuffs(tab.enemyModList, tab.controls.enemyMods.buf, "EnemyMods", tab.controls.simpleEnemyMods)
	end
end

local function summary(tab)
	local out = {}
	for name, buffer in pairs(BUFFERS) do
		local lines = U.splitLines(tab.controls[buffer.edit].buf)
		out[name] = lines[1] and lines or nil
	end
	return out
end

function M.party_buffs(args)
	local tab, name = partyTab(), destination(args.destination)
	if not (args.clear or args.xml or args.text) then
		return { buffs = summary(tab) }
	end
	local result = U.mutate("party buffs", function()
		chooseDestination(tab, name, args.append)
		if args.clear then
			tab.controls.clear.onClick()
		end
		if args.xml then
			if not args.xml:find("<PathOfBuilding", 1, true) then
				U.fail("Expected Path of Building XML for the party member's build")
			end
			tab.importCodeXML, tab.importCodeValid, tab.importCodeSite, tab.importCodeFetching = args.xml, true, nil, nil
			tab.controls.importCodeGo.onClick()
		elseif args.text then
			if name == "All" then
				U.fail("Raw buff text needs one destination (aura, curse, warcry, link, party member stats, enemy conditions or enemy mods)")
			end
			setText(tab, name, tostring(args.text):gsub("\r\n", "\n"), args.append)
		end
		tab.build.buildFlag = true
		return {}
	end)
	result.destination = name
	result.buffs = summary(tab)
	if args.xml and not next(result.buffs) then
		result.note = "The build exported no party buffs; export it with export_build(export_party_buffs=true) first"
	end
	return result
end

return M
