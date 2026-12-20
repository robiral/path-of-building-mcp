-- Calculations: stat lookup, PoB's own breakdowns, modifier sources, mod parsing, what-if and power ranking.
local U = POBMCP.util
local M = {}
local band = bit.band

local function actorName(args)
	local actor = args.actor or "player"
	if actor ~= "player" and actor ~= "minion" then
		U.fail("actor must be 'player' or 'minion'")
	end
	return actor
end

local function actorOutput(actor)
	local output = U.output()
	if actor == "minion" then
		if not output.Minion then
			U.fail("The main skill has no minion")
		end
		return output.Minion
	end
	return output
end

local function plainValue(value)
	local kind = type(value)
	if kind == "number" then
		return U.round(value, 4)
	elseif kind == "string" or kind == "boolean" then
		return value
	end
	return nil
end

function M.calc_stats(args)
	local actor = actorName(args)
	local output = actorOutput(actor)
	if args.stats then
		local values, missing = {}, {}
		for _, name in ipairs(args.stats) do
			local value = output
			for part in tostring(name):gmatch("[^%.]+") do
				value = type(value) == "table" and value[part] or nil
			end
			if value == nil then
				table.insert(missing, name)
			else
				values[name] = type(value) == "table" and "<table: use query to list fields>" or plainValue(value)
			end
		end
		return { actor = actor, values = values, missing = missing }
	end
	if args.query then
		local found = {}
		for _, key in ipairs(U.sortedKeys(output)) do
			local value = plainValue(output[key])
			if value ~= nil and U.matches(key, args.query) then
				table.insert(found, { stat = key, value = value })
			end
		end
		local limited, truncated = U.limit(found, args.limit or 150)
		return { actor = actor, count = #found, truncated = truncated, stats = limited }
	end
	return { actor = actor, sidebar = U.sidebar(), warnings = U.warnings() }
end

local function cellText(value)
	if value == nil or value == false then
		return ""
	end
	if type(value) == "number" then
		return U.fmt(value)
	end
	return U.clean(tostring(value)) or ""
end

local function serializeSections(sectionList, maxRows)
	local out = {}
	for _, section in ipairs(sectionList or {}) do
		if section.type == "TEXT" then
			local lines = {}
			for _, line in ipairs(section.lines or {}) do
				if type(line) == "string" then
					table.insert(lines, U.clean(line))
				end
			end
			table.insert(out, { type = "text", lines = lines })
		elseif section.type == "TABLE" then
			local columns = {}
			for _, col in ipairs(section.colList or {}) do
				table.insert(columns, U.clean(col.label))
			end
			local rows = {}
			for i, row in ipairs(section.rowList or {}) do
				if i > maxRows then
					break
				end
				local cells = {}
				for _, col in ipairs(section.colList or {}) do
					table.insert(cells, cellText(row[col.key]))
				end
				table.insert(rows, cells)
			end
			table.insert(out, {
				type = "table",
				label = section.label and U.clean(section.label) or nil,
				columns = columns,
				rows = rows,
				totalRows = #(section.rowList or {}),
				footer = section.footer and U.clean(section.footer) or nil,
			})
		elseif section.type == "RADIUS" then
			table.insert(out, { type = "radius", radius = section.radius })
		end
	end
	return out
end

local function renderDisplayData(displayData, actor, maxRows)
	local control = U.build().controls.breakdown
	control:SetBreakdownData()
	control.sectionList = {}
	control:SetBreakdownData(displayData, true, actor)
	local sections = serializeSections(control.sectionList, maxRows or 80)
	control:SetBreakdownData()
	return sections
end

local function breakdownKeys(actor, query)
	local env = U.env()[actor]
	local keys = {}
	for _, key in ipairs(U.sortedKeys(env and env.breakdown or {})) do
		if U.matches(key, query) then
			table.insert(keys, key)
		end
	end
	return (U.limit(keys, 40))
end

-- Renders the same calculation breakdown PoB shows when hovering a sidebar stat or a Calcs tab cell.
local composite = dofile(POBMCP_API_DIR .. "/composite.lua")

function M.calc_breakdown(args)
	local actor = actorName(args)
	local ref = tostring(args.stat or "")
	if ref == "" then
		U.fail("Provide 'stat' (an output key such as 'Life', 'TotalDPS', 'CritChance' or a sidebar label)")
	end
	if not args.actor and U.env().minion then
		local own, minionStat = U.findDisplayStat("player", ref), U.findDisplayStat("minion", ref)
		local ownValue = own and tonumber(actorOutput("player")[own.stat]) or 0
		if minionStat and ownValue == 0 and (tonumber(actorOutput("minion")[minionStat.stat]) or 0) ~= 0 then
			actor = "minion"
		end
	end
	local build = U.build()
	local env = U.env()[actor]
	if not env then
		U.fail("No %s environment (does the build have a minion?)", actor)
	end
	local statData = U.findDisplayStat(actor, ref)
	local key, modNames, ignored
	if statData then
		key = build:GetStatBreakdownKey(statData, actor)
		modNames = statData.modNames
		if statData.ignoredSections then
			ignored = {}
			for _, label in ipairs(statData.ignoredSections) do
				ignored[label] = true
			end
		end
	end
	if not key then
		local namespace, name = ref:match("^(%a+)%.(%a+)$")
		local exists = namespace and env.breakdown[namespace] and env.breakdown[namespace][name] or env.breakdown[ref]
		if exists or build:BuildBreakdownIndex()[ref] then
			key = ref
		end
	end
	modNames = args.modNames or modNames
	local statKey = statData and statData.stat or ref
	local mainSkill = env.mainSkill
	local showAverage = mainSkill and mainSkill.skillData and mainSkill.skillData.showAverage
	local combinedLines = not args.modNames and composite.combined(actorOutput(actor), statKey, showAverage)
	if combinedLines then
		local combined = {
			stat = ref,
			label = statData and statData.label or nil,
			value = plainValue(actorOutput(actor)[statKey]),
			sections = { { type = "text", lines = combinedLines } },
		}
		U.verifyBreakdown(combined)
		return combined
	end
	local output = actorOutput(actor)
	local value = output[statKey] == nil and type(output.MainHand) == "table" and output.MainHand[statKey] or output[statKey]
	if statData and statData.childStat and type(value) == "table" then
		value = value[statData.childStat]
	end
	local sections = {}
	if key or modNames then
		sections = renderDisplayData(build:GetSidebarBreakdown(key or ref, modNames, ignored, actor), actor, args.maxRows)
	end
	local result = { stat = ref, actor = actor ~= "player" and actor or nil, label = statData and statData.label or nil, breakdownKey = key, value = plainValue(value) }
	local derivedLines, parts = composite.derived(actorOutput(actor), statKey, U.env()[actor])
	if #sections == 0 and derivedLines then
		sections = { { type = "text", lines = derivedLines } }
		for _, part in ipairs(parts) do
			for _, section in ipairs(renderDisplayData({ part }, actor, args.maxRows)) do
				section.label = section.label or part.label or part.breakdown
				table.insert(sections, section)
			end
		end
	end
	if #sections == 0 and value ~= nil then
		local source
		sections, source = U.explainFallback(statKey, actor, args.maxRows or 80, renderDisplayData)
		result.source = source
	end
	if #sections == 0 then
		result.note = value == nil and "Unknown stat for this build. Try one of 'similarKeys', calc_sections, or mod_sources with a modifier name."
			or "PoB records no breakdown and no modifiers for this value: it is a base value (skill gem, item base, character constant) or a direct result; see calc_sections for the surrounding math."
		result.similarKeys = value == nil and breakdownKeys(actor, ref:gsub("%u", " %0")) or nil
	end
	result.sections = sections
	U.verifyBreakdown(result, env, type(modNames) == "string" and { modNames } or modNames or { statKey }, statKey)
	return result
end

local function modTotals(actor, names, useSkill)
	local env = U.env()[actor]
	local store = useSkill and env.mainSkill and env.mainSkill.skillModList or env.modDB
	local cfg = useSkill and env.mainSkill and env.mainSkill.skillCfg or nil
	local totals = {}
	for _, name in ipairs(names) do
		local entry = {
			base = store:Sum("BASE", cfg, name),
			increased = store:Sum("INC", cfg, name),
			more = U.round((store:More(cfg, name) - 1) * 100, 4),
			flag = store:Flag(cfg, name) or nil,
			override = plainValue(store:Override(cfg, name)),
		}
		totals[name] = entry
	end
	return totals
end

-- Every modifier affecting the named stat(s), with value, type, conditions and the item/node/skill it comes from.
function M.calc_mod_sources(args)
	local actor = actorName(args)
	local names = type(args.modName) == "table" and args.modName or { args.modName }
	if #names == 0 or not names[1] or names[1] == "" then
		U.fail("Provide 'modName' (e.g. 'Life', 'Damage', 'CritChance', 'FireResist', 'Speed'); see the modifier-names guide")
	end
	local useSkill = args.useSkillConfig ~= false and not args.enemy
	local displayData = { {
		label = table.concat(names, ", "),
		modName = #names == 1 and names[1] or names,
		modType = args.modType,
		cfg = useSkill and "skill" or nil,
		enemy = args.enemy or nil,
	} }
	return {
		modName = names,
		actor = actor,
		scope = args.enemy and "enemy" or (useSkill and "main skill" or "global"),
		totals = (not args.enemy) and modTotals(actor, names, useSkill) or nil,
		sections = renderDisplayData(displayData, actor, args.maxRows or 120),
	}
end

local function flagNames(flags, source)
	local names = {}
	if flags and flags ~= 0 then
		for name, value in pairs(source) do
			if value ~= 0 and band(flags, value) == value then
				table.insert(names, name)
			end
		end
		table.sort(names)
	end
	return names
end

local function describeMod(mod)
	local tags = {}
	for _, tag in ipairs(mod) do
		local copy = {}
		for k, v in pairs(tag) do
			if type(v) ~= "function" then
				copy[k] = v
			end
		end
		table.insert(tags, copy)
	end
	return {
		name = mod.name,
		type = mod.type,
		value = mod.value,
		flags = flagNames(mod.flags, ModFlag),
		keywordFlags = flagNames(mod.keywordFlags, KeywordFlag),
		tags = tags,
	}
end

-- Shows how PoB's mod parser interprets item/passive text, and whether any part is unsupported.
function M.calc_parse_mod(args)
	local lines = type(args.text) == "table" and args.text or U.splitLines(args.text)
	local control = U.build().controls.breakdown
	local results = {}
	for _, line in ipairs(lines) do
		local mods, extra = modLib.parseMod(line)
		local entry = { line = line, supported = mods ~= nil and extra == nil, mods = {} }
		if extra then
			entry.unsupportedPart = U.clean(extra)
		end
		if mods then
			local rows = {}
			for _, mod in ipairs(mods) do
				table.insert(entry.mods, describeMod(mod))
				table.insert(rows, { value = mod.value, mod = mod })
			end
			if #rows > 0 then
				control.sectionList = {}
				-- WHY: PoB's formatter concatenates a FLAG mod's boolean value when it has a per-X tag and raises.
				local section = pcall(control.AddModSection, control, {}, rows) and serializeSections(control.sectionList, 40)[1]
				entry.readable = section and section.rows or nil
			end
		end
		table.insert(results, entry)
	end
	return { results = results, columns = { "Value", "Stat", "Skill types", "Notes", "Source", "Source Name" } }
end

local WHAT_IF_METHODS = {
	tree_allocate = true, tree_deallocate = true, tree_set_mastery = true, tree_reset = true, tree_import_url = true,
	items_equip = true, items_equip_unique = true, items_craft_rare = true, items_remove = true, items_set_active = true,
	skills_add_group = true, skills_update_group = true, skills_remove_group = true, skills_set_main = true,
	config_set = true, config_custom_mods = true, build_set_character = true, build_set_loadout = true, skills_add_spectre = true,
	items_minion_set = true, viscera_equip = true, tree_set_tattoo = true, items_modify = true, items_weapon_swap = true, party_buffs = true,
}

function M.calc_what_if_methods()
	return { methods = U.sortedKeys(WHAT_IF_METHODS) }
end

-- Applies a list of mutations, reports the combined stat changes, then restores the build unless keep=true.
function M.calc_what_if(args)
	local ops = U.stripOperationNulls(args).operations
	if type(ops) ~= "table" or #ops == 0 then
		U.fail("Provide 'operations': a list of {method, args} using mutating tool names (e.g. tree_allocate, items_equip, config_set)")
	end
	local xml = U.saveXML()
	local savedHistory = { unpack(U.history) }
	local before = U.statSnapshot()
	local results = {}
	local ok, err = pcall(function()
		for i, op in ipairs(ops) do
			local method = op.method
			if not WHAT_IF_METHODS[method] then
				U.fail("Operation %d: '%s' is not an allowed what-if method", i, tostring(method))
			end
			local okOp, result = pcall(POBMCP.handlers[method], op.args or {})
			if not okOp then
				local message = type(result) == "table" and result.message or tostring(result)
				U.fail("Operation %d (%s) failed: %s", i, method, message)
			end
			result.statChanges = nil
			table.insert(results, { method = method, result = result })
		end
	end)
	local changes = ok and U.statDiff(before, U.statSnapshot(), args.limit or 60) or nil
	local sidebar = ok and U.sidebar() or nil
	if not ok or not args.keep then
		local restored, restoreErr = pcall(function()
			U.loadXML(xml, U.build().buildName)
			U.recalc()
		end)
		U.history = savedHistory
		if ok and not restored then
			ok, err = false, restoreErr
		end
	end
	if not ok then
		error(err, 0)
	end
	return { kept = args.keep == true, operations = results, statChanges = changes, sidebarAfter = sidebar }
end

dofile(POBMCP_API_DIR .. "/power.lua")(M)
U.serializeSections = serializeSections
U.renderDisplayData = renderDisplayData
function U.explainStat(stat, actor, maxRows)
	local ok, result = pcall(M.calc_breakdown, { stat = stat, actor = actor, maxRows = maxRows })
	return ok and result or nil
end

return M
