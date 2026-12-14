-- Shared helpers for the pob-mcp Lua API: build access, recalculation, history and stat formatting.
local U = {}

local HISTORY_LIMIT = 40

U.history = {}
U.snapshots = {}

function U.main()
	return __mainObject__.main
end

--- Every unique in PoB's database as { name, item }, sorted by name. The name is the title, or 'Title, Base' when
--- uniques on several bases share the title (Combat Focus, Grand Spectrum), so each one can be named on its own.
function U.uniques()
	local shared, entries = {}, {}
	for _, item in pairs(U.main().uniqueDB.list) do
		local title = U.lower(item.title)
		shared[title] = shared[title] ~= nil
		table.insert(entries, { item = item })
	end
	for _, entry in ipairs(entries) do
		entry.name = shared[U.lower(entry.item.title)] and entry.item.name or entry.item.title
	end
	table.sort(entries, function(a, b)
		return a.name < b.name
	end)
	return entries
end

function U.build()
	return __mainObject__.main.modes.BUILD
end

function U.fail(fmt, ...)
	local message = select("#", ...) > 0 and string.format(fmt, ...) or fmt
	error({ pobmcp = true, message = message }, 0)
end

function U.clean(text)
	if text == nil then
		return nil
	end
	text = tostring(text):gsub("%^x%x%x%x%x%x%x", ""):gsub("%^%d", ""):gsub("\r", "")
	return (text:gsub("^%s+", ""):gsub("%s+$", ""))
end

function U.round(value, places)
	if type(value) ~= "number" then
		return value
	end
	if value ~= value or value == math.huge or value == -math.huge then
		return value
	end
	local mult = 10 ^ (places or 2)
	return math.floor(value * mult + 0.5) / mult
end

function U.fmt(value, signed)
	if type(value) ~= "number" then
		return tostring(value)
	end
	if value ~= value then
		return "NaN"
	elseif value == math.huge or value == -math.huge then
		return value > 0 and "inf" or "-inf"
	end
	local text
	if math.abs(value - math.floor(value + 0.5)) < 1e-6 or math.abs(value) >= 1000 then
		text = string.format("%d", math.floor(value + 0.5))
	elseif math.abs(value) >= 10 then
		text = string.format("%.1f", value)
	else
		text = (string.format("%.3f", value):gsub("0+$", ""):gsub("%.$", ""))
	end
	if signed and value > 0 then
		text = "+" .. text
	end
	return text
end

function U.lower(text)
	return (tostring(text or "")):lower()
end

--- In-game ascendancy name of a node; the tree tags nodes with internal ids (Warden's nodes say 'Raider').
function U.ascendancyName(node)
	local id = node.ascendancyName
	local entry = id and U.build().spec.tree.ascendNameMap[id]
	return entry and entry.ascendClass.name or id
end

function U.matches(text, query)
	if not query or query == "" then
		return true
	end
	local hay = U.lower(text)
	for word in U.lower(query):gmatch("%S+") do
		if not hay:find(word, 1, true) then
			return false
		end
	end
	return true
end

function U.takePrompt()
	local msg = launch and launch.promptMsg
	if launch then
		launch.promptMsg = nil
	end
	return msg and U.clean(msg)
end

local CALCS_FIELDS = { "skillPart", "skillMinion", "skillMinionSkill", "skillStageCount", "skillMineCount", "skillMinionItemSet" }

-- WHY: PoB's Calcs tab keeps its own socket group and skill choices (input.skill_number, mainActiveSkillCalcs and the
-- *Calcs fields); without this, calc_sections would describe group 1 while build_info describes the main skill.
local function syncCalcsSkill(build)
	local group = build.skillsTab and build.skillsTab.socketGroupList[build.mainSocketGroup]
	if not (group and build.calcsTab) then
		return false
	end
	local changed = build.calcsTab.input.skill_number ~= build.mainSocketGroup or group.mainActiveSkillCalcs ~= group.mainActiveSkill
	build.calcsTab.input.skill_number = build.mainSocketGroup
	group.mainActiveSkillCalcs = group.mainActiveSkill
	local active = group.displaySkillList and group.displaySkillList[group.mainActiveSkill or 1]
	local src = active and active.activeEffect.srcInstance
	for _, field in ipairs(src and CALCS_FIELDS or {}) do
		if src[field .. "Calcs"] ~= src[field] then
			src[field .. "Calcs"] = src[field]
			changed = true
		end
	end
	return changed
end

function U.frame()
	local build = U.build()
	if build.targetVersion and build.viewMode ~= "NOTES" then
		build.viewMode = "NOTES"
	end
	runCallback("OnFrame")
	if build.targetVersion and syncCalcsSkill(build) then
		build.buildFlag = true
		runCallback("OnFrame")
	end
	local msg = U.takePrompt()
	if msg then
		U.fail("Path of Building error: %s", msg)
	end
end

function U.recalc()
	U.build().buildFlag = true
	U.frame()
end

function U.loadXML(xml, name)
	U.main():SetMode("BUILD", false, name or "pob-mcp build", xml, true)
	U.frame()
	U.frame()
	if not U.build().targetVersion then
		U.fail("The build could not be loaded (unsupported or corrupt build data)")
	end
end

function U.saveXML()
	local build = U.build()
	local view = build.viewMode
	build.viewMode = "TREE"
	local xml = build:SaveDB("code")
	build.viewMode = view
	if not xml then
		U.fail("Failed to serialise the build: %s", U.takePrompt() or "unknown error")
	end
	return xml
end

function U.checkpoint(label)
	table.insert(U.history, { label = label, xml = U.saveXML() })
	if #U.history > HISTORY_LIMIT then
		table.remove(U.history, 1)
	end
end

function U.output()
	return U.build().calcsTab.mainOutput
end

function U.env()
	return U.build().calcsTab.mainEnv
end

--- PoB's output with the main gem calculated in another of its skill parts.
-- SAFETY: the part changes only for one misc calculation and is restored even when that throws.
function U.partOutput(index)
	local source = U.env().player.mainSkill.activeEffect.srcInstance
	local previous = source.skillPart
	source.skillPart = index
	local ok, result = pcall(function()
		return U.build().calcsTab:GetMiscCalculator()({}, false)
	end)
	source.skillPart = previous
	if not ok then
		error(result)
	end
	return result
end

local function statValue(output, statData)
	local value = output and output[statData.stat]
	if value ~= nil and statData.childStat then
		value = type(value) == "table" and value[statData.childStat] or nil
	end
	return value
end

local function statKey(statData)
	return statData.stat .. (statData.childStat and ("." .. statData.childStat) or "")
end

-- Snapshot of every numeric display stat (player and minion) keyed by "player:Stat" / "minion:Stat".
function U.statSnapshot(output)
	output = output or U.output()
	local snap = { values = {}, labels = {}, order = {} }
	local build = U.build()
	local function collect(list, actorOutput, actor)
		if not actorOutput then
			return
		end
		for _, statData in ipairs(list) do
			if statData.stat and statData.stat ~= "SkillDPS" then
				local value = statValue(actorOutput, statData)
				if type(value) == "number" then
					local key = actor .. ":" .. statKey(statData)
					if snap.values[key] == nil then
						snap.values[key] = value
						snap.labels[key] = statData.label
						table.insert(snap.order, key)
					end
				end
			end
		end
	end
	collect(build.displayStats, output, "player")
	collect(build.minionDisplayStats, output and output.Minion, "minion")
	return snap
end

-- Differences between two snapshots, in display order, skipping unchanged values.
function U.statDiff(before, after, limit)
	local changes = {}
	local seen = {}
	local function add(key)
		if seen[key] then
			return
		end
		seen[key] = true
		local a, b = before.values[key] or 0, after.values[key] or 0
		if math.abs(b - a) > 1e-9 * math.max(1, math.abs(a)) then
			local label = after.labels[key] or before.labels[key] or key
			if key:match("^minion:") then
				label = "Minion " .. label
			end
			local pct = a ~= 0 and string.format(", %+.2f%%", (b - a) / math.abs(a) * 100) or ""
			table.insert(changes, string.format("%s: %s -> %s (%s%s)", label, U.fmt(a), U.fmt(b), U.fmt(b - a, true), pct))
		end
	end
	for _, key in ipairs(after.order) do
		add(key)
	end
	for _, key in ipairs(before.order) do
		add(key)
	end
	if limit and #changes > limit then
		local trimmed = {}
		for i = 1, limit do
			trimmed[i] = changes[i]
		end
		return trimmed
	end
	return changes
end

-- Runs a mutation, recalculates, and returns the stat changes it caused.
function U.mutate(label, fn)
	U.checkpoint(label)
	local before = U.statSnapshot()
	local result = fn() or {}
	U.recalc()
	result.statChanges = U.statDiff(before, U.statSnapshot(), 40)
	result.mainSkillProblem = U.mainSkillProblem()
	return result
end

-- WHY: PoB only says "No usable weapon equipped"; name the gems whose weapon restriction excludes the weapon.
function U.mainSkillProblem()
	local player = U.env().player
	local skill = player.mainSkill
	if not (skill and skill.skillFlags and skill.skillFlags.disable) then
		return nil
	end
	local weapon = player.weaponData1 and player.weaponData1.type or "None"
	local blockers = {}
	for _, effect in ipairs(skill.effectList or {}) do
		local types = effect.grantedEffect.weaponTypes
		if types and not types[weapon] then
			local allowed = {}
			for name in pairs(types) do
				table.insert(allowed, name)
			end
			table.sort(allowed)
			table.insert(blockers, effect.grantedEffect.name .. " only works with " .. table.concat(allowed, ", "))
		end
	end
	local reason = U.clean(skill.disableReason or "disabled")
	if #blockers > 0 then
		reason = reason .. " (Weapon 1 is " .. weapon .. "; " .. table.concat(blockers, "; ") .. ")"
	end
	return "Main skill disabled: " .. reason
end

function U.sidebar()
	local lines = {}
	local build = U.build()
	for _, row in ipairs(build.controls.statBox.list) do
		local left, right = U.clean(row[1]), U.clean(row[2])
		if left and left ~= "" then
			table.insert(lines, right and right ~= "" and (left .. " " .. right) or left)
		end
	end
	return lines
end

function U.warnings()
	local out = {}
	local build = U.build()
	for _, line in ipairs(build.controls.warnings and build.controls.warnings.lines or {}) do
		table.insert(out, U.clean(line))
	end
	table.insert(out, U.mainSkillProblem())
	return out
end

-- Renders one of PoB's tooltip builders to plain text lines.
function U.tooltipLines(builder)
	local tooltip = new("Tooltip"):Tooltip()
	builder(tooltip)
	local lines = {}
	for _, line in ipairs(tooltip.lines) do
		local text = line.text and U.clean(line.text)
		if text and text ~= "" then
			table.insert(lines, text)
		end
	end
	return lines
end

function U.splitLines(text)
	local lines = {}
	for line in tostring(text or ""):gmatch("[^\n]+") do
		local cleaned = U.clean(line)
		if cleaned ~= "" then
			table.insert(lines, cleaned)
		end
	end
	return lines
end

function U.limit(list, count)
	count = count or 50
	if #list <= count then
		return list, false
	end
	local out = {}
	for i = 1, count do
		out[i] = list[i]
	end
	return out, true
end

function U.sortedKeys(t)
	local keys = {}
	for k in pairs(t) do
		table.insert(keys, k)
	end
	table.sort(keys, function(a, b)
		return tostring(a) < tostring(b)
	end)
	return keys
end

return U
