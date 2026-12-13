-- The Calcs tab: every section, row and cell PoB displays, with each cell's own breakdown popup.
local U = POBMCP.util
local M = {}

local function calcsTab()
	return U.build().calcsTab
end

local function actorFor(args)
	local env = calcsTab().calcsEnv
	if not env then
		U.fail("Calculations are not ready yet")
	end
	if args.actor == "minion" then
		if not env.minion then
			U.fail("The main skill has no minion; use actor='player'")
		end
		return env.minion, "minion"
	end
	return env.player, "player"
end

local function cellHints(colData)
	local breakdowns, mods = {}, {}
	for _, entry in ipairs(colData) do
		if entry.breakdown then
			table.insert(breakdowns, entry.breakdown)
		end
		if entry.modName then
			for _, name in ipairs(type(entry.modName) == "table" and entry.modName or { entry.modName }) do
				table.insert(mods, name)
			end
		end
	end
	return breakdowns, mods
end

local function isHeader(rowData)
	if rowData.label then
		return false
	end
	for _, colData in ipairs(rowData) do
		if colData.format and colData.format:find("{") then
			return false
		end
	end
	return true
end

local function renderRow(rowData, actor, detail)
	local tab = calcsTab()
	local cells, hints = {}, detail and {} or nil
	local any = false
	for i, colData in ipairs(rowData) do
		local value = U.null
		if colData.format and not colData.control and tab:CheckFlag(colData, actor) then
			value = U.clean(formatCalcStr(colData.format, actor, colData))
			any = true
			if detail then
				local breakdowns, mods = cellHints(colData)
				if #breakdowns > 0 or #mods > 0 then
					hints[tostring(i)] = { breakdown = breakdowns[1] and breakdowns or nil, modNames = mods[1] and mods or nil }
				end
			end
		end
		cells[i] = value
	end
	if not any then
		return nil
	end
	return { label = U.clean(rowData.label), values = cells, explain = hints and next(hints) and hints or nil }
end

local function subsectionEntry(subSec, actor, args)
	local tab = calcsTab()
	local entry = { label = U.clean(subSec.label), rows = {} }
	if subSec.data.extra then
		entry.summary = U.clean(formatCalcStr(subSec.data.extra, actor))
	end
	for _, rowData in ipairs(subSec.data) do
		if isHeader(rowData) then
			entry.columns = {}
			for _, colData in ipairs(rowData) do
				table.insert(entry.columns, (U.clean(colData.format or ""):gsub(":$", "")))
			end
		elseif tab:CheckFlag(rowData, actor) and (not args.row or U.matches(rowData.label or "", args.row)) then
			local row = renderRow(rowData, actor, args.detail)
			if row then
				table.insert(entry.rows, row)
			end
		end
	end
	return entry
end

local function visibleRows(section, actor)
	local count = 0
	for _, subSec in ipairs(section.subSection) do
		for _, rowData in ipairs(subSec.data) do
			if not isHeader(rowData) and calcsTab():CheckFlag(rowData, actor) and renderRow(rowData, actor) then
				count = count + 1
			end
		end
	end
	return count
end

local function matchesSection(section, ref)
	if U.lower(section.id) == U.lower(ref) then
		return true
	end
	for _, subSec in ipairs(section.subSection) do
		if U.lower(subSec.label) == U.lower(ref) or U.lower(subSec.id or "") == U.lower(ref) then
			return true
		end
	end
	return false
end

local function findCell(args, actor)
	local tab = calcsTab()
	for _, section in ipairs(tab.sectionList) do
		if not args.section or matchesSection(section, args.section) then
			for _, subSec in ipairs(section.subSection) do
				local columns = {}
				for _, rowData in ipairs(subSec.data) do
					if isHeader(rowData) then
						for i, colData in ipairs(rowData) do
							columns[U.lower((U.clean(colData.format or ""):gsub(":$", "")))] = i
						end
					elseif rowData.label and U.lower(U.clean(rowData.label)) == U.lower(args.row) and tab:CheckFlag(rowData, actor) then
						local index = tonumber(args.column) or (args.column and columns[U.lower(args.column)]) or nil
						if args.column and not index then
							U.fail("Unknown column '%s' in %s", tostring(args.column), U.clean(subSec.label))
						end
						for i, colData in ipairs(rowData) do
							if (not index or i == index) and colData.format and not colData.control and tab:CheckFlag(colData, actor) then
								return colData, section, subSec, rowData, i
							end
						end
					end
				end
			end
		end
	end
	U.fail("No visible cell for row '%s'%s. Call calc_sections with the section to see its rows.", tostring(args.row),
		args.section and (" in " .. args.section) or "")
end

local function renderCell(colData, actorName, maxRows)
	local control = calcsTab().controls.breakdown
	control:SetBreakdownData()
	control.sectionList = {}
	control:SetBreakdownData(colData, true, actorName)
	local sections = U.serializeSections(control.sectionList, maxRows or 80)
	control:SetBreakdownData()
	return sections
end

-- INVARIANT: several sidebar stats share a label (Mana Cost: flat or percent); pick the one the sidebar shows.
function U.findDisplayStat(actor, ref)
	local build = U.build()
	local list = actor == "minion" and build.minionDisplayStats or build.displayStats
	local env = U.env()[actor]
	local output = env and env.output or {}
	local wanted = U.lower(ref):gsub(":$", "")
	local fallback
	for _, statData in ipairs(list) do
		local key = statData.stat and (statData.stat .. (statData.childStat and ("." .. statData.childStat) or ""))
		if key and (U.lower(key) == wanted or U.lower(statData.label) == wanted) then
			local value = output[statData.stat]
			if statData.childStat and type(value) == "table" then
				value = value[statData.childStat]
			end
			local ok, shown = pcall(function()
				return value ~= nil and (not statData.condFunc or statData.condFunc(value, output))
			end)
			if ok and shown then
				return statData
			end
			fallback = fallback or statData
		end
	end
	return fallback
end

local RELATED = {
	AverageDamage = { "AverageHit" }, PreEffectiveCritChance = { "CritChance" }, Speed = { "MineLayingSpeed", "TrapThrowingSpeed" },
	ManaUnreserved = { "ManaReserved" }, LifeUnreserved = { "LifeReserved" }, ManaUnreservedPercent = { "ManaReserved" },
	LifeUnreservedPercent = { "LifeReserved" }, BrandTicks = { "Duration" },
}

local function relatedBreakdowns(outputKey, actorName, maxRows, render)
	local actor = U.env()[actorName]
	local breakdown = actor and actor.breakdown or {}
	local candidates = { outputKey }
	for _, key in ipairs(RELATED[outputKey] or {}) do
		table.insert(candidates, key)
	end
	for _, key in ipairs(candidates) do
		for _, ref in ipairs({ key, "MainHand." .. key }) do
			local ns, name = ref:match("^(%a+)%.(%a+)$")
			if (ns and breakdown[ns] and breakdown[ns][name]) or (not ns and breakdown[ref]) then
				local sections = render({ { breakdown = ref } }, actorName, maxRows)
				if #sections > 0 then
					return sections, "PoB breakdown " .. ref
				end
			end
		end
	end
end

local function baseValueLines(outputKey, actor)
	local pool = outputKey:match("^(%a+)Unreserved$")
	if pool and actor.output[pool] then
		return { string.format("%s %s - %s reserved = %s", U.fmt(actor.output[pool]), pool, U.fmt(actor.output[pool .. "Reserved"] or 0),
			U.fmt(actor.output[outputKey])) }
	end
	local skillData = actor.mainSkill and actor.mainSkill.skillData
	local skillName = skillData and U.clean(actor.mainSkill.activeEffect.grantedEffect.name)
	if (outputKey == "CritChance" or outputKey == "PreEffectiveCritChance") and skillData and skillData.CritChance then
		local now = tonumber(actor.output[outputKey]) or 0
		local tail = math.abs(now - skillData.CritChance) < 0.005 and "no modifiers to it apply = " or "now "
		return { string.format("%s%% base critical strike chance of %s; %s%s%%", U.fmt(skillData.CritChance), skillName, tail, U.fmt(now)) }
	end
	if outputKey == "BrandTicks" and actor.output.Duration then
		return { string.format("floor(%ss brand duration x %s activations per second) = %s activations", U.fmt(actor.output.Duration),
			U.fmt(actor.output.HitSpeed or 0), U.fmt(actor.output.BrandTicks)) }
	end
	if outputKey == "PhysicalDamageReduction" and (tonumber(actor.output.PhysicalDamageReduction) or 0) == 0 then
		return { string.format("%s armour and no flat physical damage reduction, so hits are not reduced = 0%%", U.fmt(actor.output.Armour or 0)) }
	end
	local skillCfg = actor.mainSkill and actor.mainSkill.skillCfg
	if outputKey == "HitChance" and skillData and (skillData.cannotBeEvaded or actor.mainSkill.skillModList:Flag(skillCfg, "CannotBeEvaded")) then
		return { string.format("%s cannot be evaded, so its hits always land = 100%%", skillName) }
	end
	local castTime = skillData and (skillData.castTimeOverride or actor.mainSkill.activeEffect.grantedEffect.castTime)
	if outputKey == "Speed" and castTime and castTime > 0 then
		return { string.format("%ss base time of %s = %s per second before modifiers (now %s)", U.fmt(castTime), skillName,
			U.fmt(1 / castTime), U.fmt(actor.output.Speed)) }
	end
end

-- WHY: PoB's sidebar has no hover data for many stats; the Calcs tab cell or the raw modifier list still explains them.
function U.explainFallback(outputKey, actorName, maxRows, render)
	local related, relatedSource = relatedBreakdowns(outputKey, actorName, maxRows, render)
	local env = U.env()[actorName]
	local lines = env and baseValueLines(outputKey, env)
	if related then
		if lines then
			table.insert(related, 1, { type = "text", lines = lines })
		end
		return related, relatedSource
	end
	if lines then
		return { { type = "text", lines = lines } }, "base value"
	end
	local tab = calcsTab()
	local actor = tab.calcsEnv and tab.calcsEnv[actorName]
	local needle = "output:" .. tostring(outputKey) .. "}"
	for _, section in ipairs(actor and tab.sectionList or {}) do
		for _, subSec in ipairs(section.subSection) do
			for _, rowData in ipairs(subSec.data) do
				for _, colData in ipairs(rowData) do
					if colData.format and not colData.control and #colData > 0 and colData.format:find(needle, 1, true)
						and tab:CheckFlag(rowData, actor) and tab:CheckFlag(colData, actor) then
						local sections = renderCell(colData, actorName, maxRows)
						if #sections > 0 then
							return sections, "Calcs tab: " .. U.clean(subSec.label) .. " / " .. U.clean(rowData.label or "")
						end
					end
				end
			end
		end
	end
	local sections = render({ { label = tostring(outputKey), modName = outputKey, cfg = "skill" } }, actorName, maxRows)
	return sections, #sections > 0 and ("modifiers named " .. tostring(outputKey)) or nil
end

local DAMAGE_TYPES = { "Physical", "Lightning", "Cold", "Fire", "Chaos" }

local function outputValue(actor, path)
	local value = actor.output
	for part in path:gmatch("[^%.]+") do
		value = type(value) == "table" and value[part] or nil
	end
	return value
end

-- WHY: PoB records nothing for cells that are plain base values or direct formulas; show their inputs instead.
local function formulaLines(colData, actor, mods)
	local lines, seen = {}, {}
	for path in colData.format:gmatch("{%d*:?output:([%w_%.]+)}") do
		local value = outputValue(actor, path)
		if not seen[path] and type(value) ~= "table" then
			seen[path] = true
			table.insert(lines, string.format("%s = %s", path, U.fmt(value or 0)))
		end
	end
	if #mods > 0 then
		table.insert(lines, "No modifiers to " .. table.concat(mods, ", ") .. " apply, so this is the base value.")
	elseif #lines > 0 then
		table.insert(lines, 1, "Direct result of the calculation, from these values:")
	end
	return #lines > 0 and lines or { "Base value with no modifiers recorded by PoB." }
end

local function cellBreakdown(args, actor, actorName)
	local colData, section, subSec, rowData, index = findCell(args, actor)
	local sections = renderCell(colData, actorName, args.maxRows)
	local breakdowns, mods = cellHints(colData)
	local source
	local candidates = breakdowns
	if #candidates == 0 then
		candidates = {}
		for path in colData.format:gmatch("{%d*:?output:([%w_%.]+)}") do
			table.insert(candidates, path)
		end
	end
	for _, key in ipairs(#sections == 0 and candidates or {}) do
		local explained = U.explainStat((key:gsub("^%a+Hand%.", "")), actorName, args.maxRows)
		if explained and #explained.sections > 0 then
			sections, source = explained.sections, explained.source or ("explain_stat " .. key)
			break
		end
	end
	if #sections == 0 then
		sections, source = { { type = "text", lines = formulaLines(colData, actor, mods) } }, "cell formula"
		local hand = colData.format:match("output:(%a+Hand)%.TotalMin")
		local prefix = hand and (hand .. ".") or ""
		for _, damageType in ipairs(colData.format:find("TotalMin", 1, true) and DAMAGE_TYPES or {}) do
			if (tonumber(outputValue(actor, prefix .. damageType .. "Max")) or 0) > 0 then
				for _, part in ipairs(U.renderDisplayData({ { breakdown = prefix .. damageType } }, actorName, args.maxRows)) do
					part.label = part.label or (damageType .. " damage")
					table.insert(sections, part)
				end
			end
		end
	end
	local result = { source = source, section = section.id, subsection = U.clean(subSec.label), row = U.clean(rowData.label), column = index,
		value = U.clean(formatCalcStr(colData.format, actor, colData)), breakdownKeys = breakdowns, modNames = mods, sections = sections }
	U.verifyCell(result, colData, actor)
	return result
end

function M.calc_sections(args)
	local actor, actorName = actorFor(args)
	if args.row and (args.column or args.breakdown) then
		return cellBreakdown(args, actor, actorName)
	end
	local tab = calcsTab()
	local out = {}
	for _, section in ipairs(tab.sectionList) do
		local wanted = not args.section or matchesSection(section, args.section)
		local enabled = wanted and tab:CheckFlag(section, actor) and visibleRows(section, actor) > 0
		if wanted and (enabled or args.includeHidden) then
			if args.section or args.row then
				local subs = {}
				for _, subSec in ipairs(section.subSection) do
					local entry = subsectionEntry(subSec, actor, args)
					if #entry.rows > 0 or not args.row then
						table.insert(subs, entry)
					end
				end
				if #subs > 0 then
					table.insert(out, { id = section.id, enabled = enabled or false, subsections = subs })
				end
			else
				local labels, summary = {}, nil
				for _, subSec in ipairs(section.subSection) do
					table.insert(labels, U.clean(subSec.label))
				end
				local extra = section.subSection[1].data.extra
				if extra and enabled then
					summary = U.clean(formatCalcStr(extra, actor))
				end
				table.insert(out, { id = section.id, enabled = enabled or false, subsections = labels, summary = summary })
			end
		end
	end
	if args.section and #out == 0 then
		U.fail("No Calcs section '%s' is shown for this skill. Call calc_sections without arguments to list them.", args.section)
	end
	return {
		actor = actorName,
		sections = out,
		note = (args.section or args.row) and "Get any cell's full breakdown with row (and column) set; explain.modNames work with mod_sources."
			or "Pass section (id or subsection label) to see its rows and values, or row to search all sections.",
	}
end

return M
