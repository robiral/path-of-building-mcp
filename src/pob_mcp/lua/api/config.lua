-- Configuration tab: combat conditions, charges, enemy stats, bandit/pantheon and custom modifiers.
local U = POBMCP.util
local M = {}
local varList = require("Modules.ConfigOptions")

local NUMERIC = { count = true, integer = true, countAllowZero = true, float = true }

local function configTab()
	return U.build().configTab
end

local function configSet()
	local tab = configTab()
	return tab.configSets[tab.activeConfigSetId]
end

local function varIndex()
	if M._index then
		return M._index
	end
	local index, section = {}, "General"
	for _, varData in ipairs(varList) do
		if varData.section then
			section = varData.section
		elseif varData.var then
			index[varData.var] = { data = varData, section = section }
			index[#index + 1] = varData.var
		end
	end
	M._index = index
	return index
end
U.configIndex = varIndex

local function defaultValue(var)
	local tab = configTab()
	local placeholder = configSet().placeholder[var]
	if placeholder ~= nil then
		return placeholder
	end
	return tab.defaultState[var]
end

local function isRelevant(var)
	local control = configTab().varControls[var]
	if not control or type(control.shown) ~= "function" then
		return control ~= nil
	end
	local input = configSet().input
	local saved = input[var]
	input[var] = nil
	local ok, shown = pcall(control.shown)
	input[var] = saved
	return ok and shown and true or false
end

local function listOptions(varData)
	local out = {}
	for _, entry in ipairs(varData.list or {}) do
		table.insert(out, { value = entry.val, label = U.clean(entry.label) })
	end
	return out
end

local function entryFor(var, detail)
	local info = varIndex()[var]
	local varData = info.data
	local current = configSet().input[var]
	local default = defaultValue(var)
	local entry = {
		var = var,
		label = U.clean(varData.label or var),
		type = varData.type,
		section = info.section,
		value = current,
		isSet = current ~= nil and current ~= default,
		relevant = isRelevant(var),
	}
	if default ~= nil and default ~= current then
		entry.default = default
	end
	if varData.type == "list" then
		entry.options = listOptions(varData)
	end
	if detail and type(varData.tooltip) == "string" then
		entry.tooltip = U.clean(varData.tooltip)
	end
	return entry
end

function M.config_search(args)
	local index = varIndex()
	local results = {}
	for _, var in ipairs(index) do
		local info = index[var]
		local varData = info.data
		local text = var .. " " .. (varData.label or "") .. " " .. info.section
		if args.detail and type(varData.tooltip) == "string" then
			text = text .. " " .. varData.tooltip
		end
		if U.matches(text, args.query) and (not args.section or U.matches(info.section, args.section)) then
			local entry = entryFor(var, args.detail)
			local keep = true
			if args.onlyRelevant and not entry.relevant then
				keep = false
			end
			if args.onlySet and not entry.isSet then
				keep = false
			end
			if keep then
				table.insert(results, entry)
			end
		end
	end
	local limited, truncated = U.limit(results, args.limit or 60)
	return { count = #results, truncated = truncated, options = limited }
end

-- WHY: list options are named by value ('TheBrineKing') or label ('Soul of the Brine King'); people write 'Brine King'.
local function looseKey(text)
	local key = U.lower(U.clean(tostring(text))):gsub("[^%w]", "")
	for _, prefix in ipairs({ "soulof", "the", "help" }) do
		key = key:gsub("^" .. prefix, "")
	end
	return key
end

local function coerce(varData, value)
	local kind = varData.type
	if value == nil or value == U.null then
		return nil
	end
	if kind == "check" then
		if type(value) == "string" then
			local lowered = value:lower()
			if lowered == "true" or lowered == "yes" or lowered == "1" then
				return true
			elseif lowered == "false" or lowered == "no" or lowered == "0" then
				return false
			end
		elseif type(value) == "number" then
			return value ~= 0
		elseif type(value) == "boolean" then
			return value
		end
		U.fail("Option '%s' is a checkbox; use true or false", varData.var)
	elseif NUMERIC[kind] then
		local number = tonumber(value)
		if not number then
			U.fail("Option '%s' expects a number", varData.var)
		end
		if kind ~= "float" then
			number = math.floor(number + 0.5)
		end
		if (kind == "count") and number < 0 then
			U.fail("Option '%s' cannot be negative", varData.var)
		end
		return number
	elseif kind == "list" then
		for _, entry in ipairs(varData.list or {}) do
			if entry.val == value or tostring(entry.val) == tostring(value) then
				return entry.val
			end
		end
		for _, entry in ipairs(varData.list or {}) do
			if U.lower(U.clean(entry.label)) == U.lower(value) then
				return entry.val
			end
		end
		for _, entry in ipairs(varData.list or {}) do
			if looseKey(entry.val) == looseKey(value) or looseKey(entry.label) == looseKey(value) then
				return entry.val
			end
		end
		local options = {}
		for _, entry in ipairs(varData.list or {}) do
			table.insert(options, tostring(entry.val))
		end
		U.fail("Option '%s' must be one of: %s", varData.var, table.concat(options, ", "))
	elseif kind == "text" then
		return tostring(value)
	end
	return value
end

U.configCoerce = coerce

local function resolveVar(name)
	local index = varIndex()
	if index[name] then
		return name
	end
	local wanted = U.lower(name)
	for _, var in ipairs(index) do
		if var:lower() == wanted or U.lower(U.clean(index[var].data.label or "")):gsub(":$", "") == wanted:gsub(":$", "") then
			return var
		end
	end
	U.fail("Unknown config option '%s'. Use search_config to find option names.", tostring(name))
end

function M.config_set(args)
	if type(args.values) ~= "table" or next(args.values) == nil then
		U.fail("Provide 'values' as an object mapping option name to value (null resets to default)")
	end
	local applied = {}
	local result = U.mutate("config_set", function()
		local tab = configTab()
		local input = configSet().input
		for name, value in pairs(args.values) do
			local var = resolveVar(name)
			local varData = varIndex()[var].data
			local coerced = coerce(varData, value)
			if coerced == nil and varData.type == "list" and varData.defaultIndex then
				coerced = varData.list[varData.defaultIndex].val
			end
			input[var] = coerced
			table.insert(applied, var)
		end
		tab:UpdateControls()
		tab:BuildModList()
	end)
	local options, warnings = {}, {}
	for _, var in ipairs(applied) do
		local entry = entryFor(var, false)
		table.insert(options, entry)
		if entry.isSet and not entry.relevant then
			table.insert(warnings, string.format("'%s' has no effect on the current build (its condition or skill is not present)", entry.label))
		end
	end
	result.options = options
	result.warnings = warnings
	return result
end

local function blockSummary(block, index)
	return {
		index = index,
		title = block.title,
		enabled = block.enabled ~= false,
		text = block.text,
	}
end

local function parseReport(text)
	local unsupported = {}
	for line in tostring(text or ""):gmatch("[^\n]+") do
		local trimmed = U.clean(line)
		if trimmed ~= "" then
			local mods, extra = modLib.parseMod(trimmed)
			if not mods or extra then
				table.insert(unsupported, trimmed .. (extra and (" (unrecognised part: '" .. U.clean(extra) .. "')") or ""))
			end
		end
	end
	return unsupported
end

-- Custom modifier blocks: lines of item-style modifier text applied to the build like an extra item.
function M.config_custom_mods(args)
	local set = configSet()
	set.customModsList = set.customModsList or {}
	local list = set.customModsList
	local mode = args.mode or (args.text and "add" or "list")
	if mode == "list" then
		local out = {}
		for i, block in ipairs(list) do
			table.insert(out, blockSummary(block, i))
		end
		return { blocks = out }
	end
	local result = U.mutate("config_custom_mods", function()
		if mode == "add" then
			if not args.text or args.text == "" then
				U.fail("Provide 'text' with one modifier per line")
			end
			if #list == 1 and (list[1].text or "") == "" then
				table.remove(list, 1)
			end
			table.insert(list, { title = args.title or ("Group " .. (#list + 1)), enabled = args.enabled ~= false, text = args.text })
		elseif mode == "replace" or mode == "toggle" or mode == "remove" then
			local index = tonumber(args.index)
			if not index and args.title then
				for i, block in ipairs(list) do
					if block.title == args.title then
						index = i
					end
				end
			end
			if not index or not list[index] then
				U.fail("Custom modifier block not found; pass 'index' (1-based) or an existing 'title'")
			end
			if mode == "remove" then
				table.remove(list, index)
			elseif mode == "toggle" then
				if args.enabled ~= nil then
					list[index].enabled = args.enabled
				else
					list[index].enabled = not list[index].enabled
				end
			else
				list[index].text = args.text or list[index].text
				list[index].title = args.title or list[index].title
				if args.enabled ~= nil then
					list[index].enabled = args.enabled
				end
			end
		elseif mode == "clear" then
			for i = #list, 1, -1 do
				table.remove(list, i)
			end
		else
			U.fail("Unknown mode '%s' (use list, add, replace, toggle, remove or clear)", tostring(mode))
		end
		if #list == 0 then
			table.insert(list, { title = "Default", enabled = true, text = "" })
		end
		configTab():UpdateControls()
		configTab():BuildModList()
	end)
	local blocks = {}
	for i, block in ipairs(list) do
		table.insert(blocks, blockSummary(block, i))
	end
	result.blocks = blocks
	if args.text then
		result.unsupportedLines = parseReport(args.text)
	end
	return result
end

return M
