-- Checks that the math a breakdown shows reproduces the value PoB reports for the stat.
local U = POBMCP.util
local M = {}

local function close(shown, value)
	local number = tonumber(shown)
	if not number then
		return false
	end
	local decimals = #(shown:match("%.(%d+)$") or "")
	local slack = 0.005 * math.abs(value) + 1e-9
	-- WHY: some breakdowns print with %d, which truncates instead of rounding.
	if decimals == 0 and value - number > 0 and value - number < 1 then
		return true
	end
	return math.abs(number - value) <= 0.5 * 10 ^ -decimals + slack
end

-- WHY: PoB rounds defences and attributes to whole numbers after summing fractional per-slot totals.
local function sameNumber(number, value)
	return close(string.format("%.2f", number), value) or (value == math.floor(value) and math.floor(number + 0.5) == value)
end

local function shownTotals(sections)
	local out = {}
	for _, section in ipairs(sections) do
		local lines = section.lines or {}
		for i, line in ipairs(lines) do
			local text = line:gsub("(%d),(%d%d%d)", "%1%2")
			for number in text:gmatch("=%s*(%-?%d+%.?%d*)") do
				table.insert(out, { number = number, line = line })
			end
			local labelled = text:match("^=%s*%a[^=]-(%-?%d+%.?%d*)[%%%a%s%(%)]*$")
			if labelled then
				table.insert(out, { number = labelled, line = line })
			end
			local final = i == #lines and (text:match("^[%a%s%.]+:%s*(%-?%d+%.?%d*)%%?$") or text:match("^(%-?%d+%.?%d*)%%? %(")
				or text:match("^(%-?%d+%.?%d*)%%?$"))
			if final then
				table.insert(out, { number = final, line = line })
			end
		end
	end
	return out
end

local function tableTotal(section, value)
	if section.type == "radius" and section.radius and close(string.format("%.1f", section.radius / 10), value) then
		return string.format("radius %s units / 10 = %sm", U.fmt(section.radius), U.fmt(value))
	end
	if section.type ~= "table" or not section.rows or (section.totalRows or 0) > #section.rows then
		return nil
	end
	local columns = section.columns or {}
	for col, name in ipairs(columns) do
		if name == "Total" or name == "Final" or name == "Value" or name == "Reservation" then
			local sum = 0
			for _, row in ipairs(section.rows) do
				local cell = tostring(row[col] or "")
				sum = sum + (tonumber(cell) or tonumber(cell:match("^(%-?[%d%.]+) to ")) or 0 / 0)
			end
			if sameNumber(sum, value) then
				return string.format("sum of the %s column = %s", name, U.fmt(sum))
			end
			for _, row in ipairs(section.rows) do
				local cell = tostring(row[col] or "")
				local total = tonumber(cell) or tonumber(cell:match("^(%-?[%d%.]+) to "))
				if #section.rows > 1 and total and sameNumber(total, value) then
					return string.format("%s of the %s row = %s", name, tostring(row[1]), U.fmt(total))
				end
			end
		end
	end
	if columns[1] == "Str" or columns[1] == "Dex" or columns[1] == "Int" then
		local best = 0
		for _, row in ipairs(section.rows) do
			best = math.max(best, tonumber(row[1]) or 0)
		end
		return best == value and string.format("highest %s requirement in the table = %s", columns[1], U.fmt(best)) or nil
	end
end

local function modifierTotal(env, modNames, value)
	if modNames[1] == "Life" and value == 1 and env.modDB:Flag(nil, "ChaosInoculation") then
		return "Chaos Inoculation sets maximum Life = 1"
	end
	local stores = { { env.modDB } }
	if env.mainSkill then
		table.insert(stores, { env.mainSkill.skillModList, env.mainSkill.skillCfg })
	end
	for _, store in ipairs(stores) do
		local db, cfg = store[1], store[2]
		local override = db:Override(cfg, unpack(modNames))
		if type(override) == "number" and sameNumber(override, value) then
			return string.format("%s is overridden = %s", modNames[1], U.fmt(override))
		end
		local base = db:Sum("BASE", cfg, unpack(modNames))
		local inc = db:Sum("INC", cfg, unpack(modNames))
		local more = db:More(cfg, unpack(modNames))
		local total = base * (1 + inc / 100) * more
		local text = string.format("%s base x (1 + %s%% increased) x %s more = %s", U.fmt(base), U.fmt(inc), U.fmt(more), U.fmt(total))
		if base == 0 and value == 0 then
			return string.format("no base %s, so the total = 0", modNames[1])
		elseif base == 0 and sameNumber((1 + inc / 100) * more, value) then
			return string.format("effect multiplier (1 + %s%% increased) x %s more = %s", U.fmt(inc), U.fmt(more), U.fmt(value))
		elseif base ~= 0 and sameNumber(total, value) then
			return text
		elseif base ~= 0 and sameNumber(1 + total / 100, value) then
			return text .. "%, so the multiplier is 1 + " .. U.fmt(total) .. "% = " .. U.fmt(value)
		end
	end
end

-- INVARIANT: each formula mirrors the CalcOffence code that produces the stat; they return the value and the shown math.
local FORMULAS = {
	CritMultiplier = function(actor, list, cfg)
		if list:Flag(cfg, "NoCritMultiplier") then
			return 1, "the skill has no critical strike multiplier = 1"
		end
		local enemyDB = actor.enemy and actor.enemy.modDB
		local own = list:Sum("BASE", cfg, "CritMultiplier")
		local fromEnemy = enemyDB and enemyDB:Sum("BASE", nil, "SelfCritMultiplier") or 0
		local taken = 1 + (enemyDB and enemyDB:Sum("INC", nil, "SelfCritMultiplier") or 0) / 100
		local total = 1 + (own + fromEnemy) / 100 * taken
		return total, string.format("1 + (%s%% own + %s%% from enemy debuffs) x %s taken = %s", U.fmt(own), U.fmt(fromEnemy), U.fmt(taken), U.fmt(total))
	end,
	WarcryCastTime = function(actor, list, cfg)
		local base = list:Sum("BASE", cfg, "WarcryCastTime")
		local speed = calcLib.mod(list, cfg, "WarcrySpeed")
		local action = actor.output.ActionSpeedMod or 1
		local total = base / (speed * action)
		return total, string.format("%ss base / (%s warcry speed x %s action speed) = %ss", U.fmt(base), U.fmt(speed), U.fmt(action), U.fmt(total))
	end,
	Speed = function(actor)
		local time = actor.output.Time
		if actor.mainSkill.skillData.timeOverride and time and time > 0 then
			return 1 / time, string.format("fixed %ss per use (throw time, or the cooldown when longer): 1 / %s = %s per second", U.fmt(time), U.fmt(time), U.fmt(1 / time))
		end
	end,
	AreaOfEffectRadiusMetres = function(actor)
		local radius = actor.output.AreaOfEffectRadius
		if radius then
			return radius / 10, string.format("radius %s units / 10 = %sm", U.fmt(radius), U.fmt(radius / 10))
		end
	end,
}

function FORMULAS.MaximumRage(actor)
	local db, cfg = actor.modDB, actor.mainSkill and actor.mainSkill.skillCfg
	if not db:Flag(nil, "Condition:CanGainRage") and db:Sum("BASE", nil, "RageRegen") <= 0 then
		return 0, "no way to gain Rage (no 'Condition:CanGainRage' and no Rage regeneration), so Maximum Rage = 0"
	end
	local base, more = db:Sum("BASE", cfg, "MaximumRage"), db:More(cfg, "MaximumRage")
	return math.floor(base * more), string.format("floor(%s base x %s more) = %s", U.fmt(base), U.fmt(more), U.fmt(math.floor(base * more)))
end

for _, stat in ipairs({ "Armour", "Evasion", "EnergyShield", "Ward" }) do
	FORMULAS["Gear:" .. stat] = function(actor)
		local sum, pieces = 0, 0
		for _, row in pairs(actor.breakdown and actor.breakdown[stat] and actor.breakdown[stat].slots or {}) do
			if row.item and row.item.armourData and row.base > 0 then
				sum, pieces = sum + row.base, pieces + 1
			end
		end
		return sum, string.format("sum of the base %s of the %d armour pieces that have it = %s", stat, pieces, U.fmt(sum))
	end
end

for _, ailment in ipairs({ "Shock", "Chill", "Freeze", "Scorch", "Brittle", "Sap" }) do
	FORMULAS[ailment .. "EffectMod"] = function(actor, list, cfg)
		local own = calcLib.mod(list, cfg, "Enemy" .. ailment .. "Effect")
		local enemyDB = actor.enemy and actor.enemy.modDB
		local taken = enemyDB and calcLib.mod(enemyDB, nil, "Self" .. ailment .. "Effect") or 1
		return own * taken, string.format("%s %s effect x %s effect on the enemy = %s", U.fmt(own), ailment:lower(), U.fmt(taken), U.fmt(own * taken))
	end
end

local function statFormula(actor, statKey, value)
	local formula = FORMULAS[statKey]
	local skill = actor and actor.mainSkill
	if not formula or not actor then
		return nil
	end
	local ok, total, line = pcall(formula, actor, skill and skill.skillModList, skill and skill.skillCfg)
	return ok and total and sameNumber(total, value) and line or nil
end

local function finite(value)
	return type(value) == "number" and value == value and value ~= math.huge and value ~= -math.huge
end

--- Sets result.check: whether the shown math (a final '= X' or 'Total: X', a reciprocal rate, a table total or the
--- summed modifiers) reproduces the value; derived lines are added to the sections.
function U.verifyBreakdown(result, env, modNames, statKey)
	local value = result.value
	if not finite(value) or #result.sections == 0 then
		return
	end
	local totals = shownTotals(result.sections)
	for _, entry in ipairs(totals) do
		if close(entry.number, value) then
			result.check = { matches = true, by = "shown total", line = entry.line }
			return
		end
	end
	local derived, by
	for _, section in ipairs(value == 0 and result.sections or {}) do
		for _, line in ipairs(section.lines or {}) do
			if not derived and (line:find("can't deal") or line:find("cannot deal")) then
				derived, by = line .. " = 0", "shown total"
			end
		end
	end
	for _, entry in ipairs(totals) do
		local number = tonumber(entry.number)
		if not derived and number and number ~= 0 and close(string.format("%.4f", 1 / number), value) then
			derived = string.format("%s = 1 / %s = %s", result.label or result.stat, entry.number, U.fmt(value))
			by = "reciprocal of shown rate"
		elseif not derived and number and entry.line:find("chance") and close(string.format("%.2f", 100 - number), value) then
			derived = string.format("%s = 100%% - %s%% = %s%%", result.label or result.stat, entry.number, U.fmt(value))
			by = "complement of shown chance"
		end
	end
	for _, section in ipairs(result.sections) do
		if not derived then
			derived, by = tableTotal(section, value), "table total"
		end
	end
	if not derived and env and modNames then
		derived, by = modifierTotal(env, modNames, value), "modifier totals"
	end
	if not derived then
		derived, by = statFormula(env, statKey, value), "PoB formula"
	end
	if derived then
		table.insert(result.sections, { type = "text", label = "Check", lines = { derived } })
		result.check = { matches = true, by = by, line = derived }
	else
		result.check = { matches = false }
	end
end

local function outputAt(actor, path)
	local value = actor.output
	for part in path:gmatch("[^%.]+") do
		value = type(value) == "table" and value[part] or nil
	end
	return value
end

-- WHY: '{p:mod:i,j}' cells show PoB's Combine over the listed modifiers, which their modifier tables must reproduce.
local function modCellCheck(result, colData, actor)
	local list = colData.format:match("{%d+:mod:([%d,]+)}")
	local first = list and colData[tonumber(list:match("%d+"))]
	if not first or not first.modType then
		return nil
	end
	local value = tonumber((formatCalcStr("{4:mod:" .. list .. "}", actor, colData):gsub(",", "")))
	local more = first.modType == "MORE"
	local total, rows = more and 1 or 0, 0
	for _, section in ipairs(result.sections) do
		if section.type == "table" and section.columns and section.columns[1] == "Value" then
			if (section.totalRows or 0) > #section.rows then
				return value, nil
			end
			for _, row in ipairs(section.rows) do
				local number = tonumber(row[1])
				if not number then
					return value, nil
				end
				total, rows = more and total * (1 + number / 100) or total + number, rows + 1
			end
		end
	end
	total = more and (total - 1) * 100 or total
	if not value or not sameNumber(total, value) then
		return value, nil
	elseif rows == 0 then
		return value, string.format("no %s modifiers apply, so the total = 0", first.modType)
	elseif more then
		return value, string.format("product of (1 + Value%%) over the %d MORE modifiers, minus 1 = %s%%", rows, U.fmt(total))
	end
	return value, string.format("sum of the Value column over the %d %s modifiers = %s", rows, first.modType, U.fmt(total))
end

--- Sets result.check for a Calcs tab cell: its first output (or modifier total) must be reproduced by its breakdown.
function U.verifyCell(result, colData, actor)
	local modValue, derived = modCellCheck(result, colData, actor)
	if derived then
		table.insert(result.sections, { type = "text", label = "Check", lines = { derived } })
		result.check = { matches = true, by = "modifier totals", line = derived }
		return
	elseif modValue then
		result.check = { matches = false }
		return
	end
	local kept = {}
	for _, section in ipairs(result.sections) do
		if section.label ~= "Check" then
			table.insert(kept, section)
		end
	end
	result.sections = kept
	local precision, path = colData.format:match("{(%d*):?output:([%w_%.:]+)}")
	local value = path and outputAt(actor, path)
	-- WHY: PoB prints a missing '{p:output:X}' as 0 and some outputs (ReqStrString) as numeric strings.
	if path and value == nil and precision ~= "" then
		value = 0
	elseif type(value) == "string" then
		value = tonumber((U.clean(value)))
	end
	if type(value) ~= "number" then
		return
	end
	local probe = { value = value, sections = result.sections, label = result.row, stat = path }
	local statKey = path:match("[%w_:]+$")
	-- INVARIANT: only an output that is also a modifier name in this build falls back to its own modifier totals.
	local isModName = actor.modDB.mods and actor.modDB.mods[statKey] ~= nil
	local modNames = #result.modNames > 0 and result.modNames or isModName and { statKey } or nil
	U.verifyBreakdown(probe, actor, modNames, statKey)
	result.check = probe.check
	result.sections = probe.sections
end

return M
