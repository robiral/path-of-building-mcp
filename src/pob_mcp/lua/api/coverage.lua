-- What PoB can and cannot calculate: unparsed passive, mastery and unique-item lines across the whole game data.
local U = POBMCP.util
local M = {}

-- INVARIANT: PassiveTree:ProcessStats keeps node.mods[i] aligned with node.sd[i]; continuation lines are marked combined.
function U.nodeUnsupported(node)
	local out = {}
	for i, line in ipairs(node.sd or {}) do
		local parsed = node.mods and node.mods[i]
		local text = U.clean(line)
		if text ~= "" and parsed and not parsed.combined and (not parsed.list or parsed.extra) then
			table.insert(out, { line = text, status = parsed.list and #parsed.list > 0 and "partial" or "unrecognised",
				previous = i > 1 and U.clean(node.sd[i - 1]) or nil,
				following = node.sd[i + 1] and U.clean(node.sd[i + 1]) or nil })
		elseif text ~= "" and U.noEffectLine(text) then
			table.insert(out, { line = text, status = "noEffect" })
		end
	end
	return out
end

local function statLineCount(node)
	local count = 0
	for _, line in ipairs(node.sd) do
		if U.clean(line) ~= "" then
			count = count + 1
		end
	end
	return count
end

local function newState(args)
	local state = { counts = {}, findings = {}, limit = args.limit or 50, query = args.query, modelled = 0, outside = 0 }
	for _, kind in ipairs({ "passive", "ascendancy", "mastery", "unique", "item", "gem" }) do
		state.counts[kind] = { lines = 0, unsupported = 0 }
	end
	return state
end

local function addFinding(state, kind, name, line, status, previous, following)
	state.counts[kind].unsupported = state.counts[kind].unsupported + 1
	if state.query and not U.matches(name .. " " .. line, state.query) then
		return
	end
	if #state.findings < state.limit then
		local text = U.clean(line):gsub("%s*%(Not supported in PoB yet%)$", "")
		local model = U.modelHints(text, kind == "gem" and name or nil, previous and U.clean(previous),
			following and U.clean(following))
		local ok, estimate = pcall(U.gapEstimate, text, name, state.live)
		if ok and not estimate and model and model.partOf then
			ok, estimate = pcall(U.gapEstimate, model.partOf, name, state.live)
		end
		if not ok then
			estimate = { error = tostring(type(estimate) == "table" and estimate.message or estimate) }
		end
		if estimate then
			model = model or {}
			model.estimate = estimate
		end
		state.modelled = state.modelled + (model and (model.config or model.customMod) and 1 or 0)
		state.outside = state.outside + (model and model.outsideCalc and 1 or 0)
		table.insert(state.findings, { kind = kind, name = name, line = text, status = status, model = model })
	else
		state.truncated = true
	end
end

local function scanNode(state, kind, name, node)
	state.counts[kind].lines = state.counts[kind].lines + statLineCount(node)
	for _, entry in ipairs(U.nodeUnsupported(node)) do
		addFinding(state, kind, name, entry.line, entry.status, entry.previous, entry.following)
	end
end

local function scanTree(state)
	local tree = U.build().spec.tree
	local masteryNames = {}
	for _, node in pairs(tree.nodes) do
		if node.type == "Mastery" then
			for _, effect in ipairs(node.masteryEffects or {}) do
				masteryNames[effect.effect] = node.dn or node.name
			end
		elseif node.sd and #node.sd > 0 and node.type ~= "ClassStart" then
			local name = node.dn or node.name or tostring(node.id)
			if node.ascendancyName then
				scanNode(state, "ascendancy", name .. " (" .. U.ascendancyName(node) .. ")", node)
			else
				scanNode(state, "passive", name, node)
			end
		end
	end
	for id, effect in pairs(tree.masteryEffects or {}) do
		scanNode(state, "mastery", (masteryNames[id] or "Mastery") .. " #" .. tostring(id), effect)
	end
end

local function scanUniques(state)
	for _, unique in ipairs(U.uniques()) do
		local item = unique.item
		for _, list in ipairs({ item.implicitModLines or {}, item.explicitModLines or {} }) do
			state.counts.unique.lines = state.counts.unique.lines + #list
			for i, modLine in ipairs(list) do
				if modLine.extra then
					local status = next(modLine.modList or {}) and "partial" or "unrecognised"
					addFinding(state, "unique", unique.name, modLine.line, status, list[i - 1] and list[i - 1].line,
						list[i + 1] and list[i + 1].line)
				end
			end
		end
	end
end

local function scanGem(state, gemData, level, quality)
	local tooltip = new("Tooltip"):Tooltip()
	U.gemTooltip(tooltip, gemData, level, quality)
	for _, entry in ipairs(tooltip.lines) do
		local text = entry.text or ""
		if text:sub(1, #colorCodes.MAGIC) == colorCodes.MAGIC then
			state.counts.gem.lines = state.counts.gem.lines + 1
		elseif text:sub(1, #colorCodes.UNSUPPORTED) == colorCodes.UNSUPPORTED then
			state.counts.gem.lines = state.counts.gem.lines + 1
			addFinding(state, "gem", gemData.name, (U.clean(text):gsub("%s*%(Not supported in PoB yet%)$", "")), "unrecognised")
		end
	end
end

local function scanGems(state)
	for _, gemData in pairs(U.build().data.gems) do
		if not gemData.grantedEffect.unsupported then
			scanGem(state, gemData)
		end
	end
end

local function scanBuildGem(state, seen, gemData, level, quality)
	if gemData and not seen[gemData.name] and not gemData.grantedEffect.unsupported then
		seen[gemData.name] = true
		scanGem(state, gemData, level, quality)
	end
end

local function scanBuildGems(state)
	local seen = {}
	local skillsTab = U.build().skillsTab
	for _, group in ipairs(skillsTab.socketGroupList) do
		if group.enabled ~= false then
			for _, gem in ipairs(group.gemList or {}) do
				if gem.enabled ~= false then
					scanBuildGem(state, seen, gem.gemData, gem.level, gem.quality)
				end
			end
			if group.imbuedSupport then
				scanBuildGem(state, seen, skillsTab:FindImbuedSupport(group.imbuedSupport), 1, 0)
			end
		end
	end
end

local ITEM_LISTS = { "enchantModLines", "scourgeModLines", "implicitModLines", "explicitModLines", "crucibleModLines" }

local function scanBuild(state)
	local spec = U.build().spec
	for _, node in pairs(spec.allocNodes) do
		if node.sd and #node.sd > 0 and node.type ~= "ClassStart" then
			local kind = node.type == "Mastery" and "mastery" or node.ascendancyName and "ascendancy" or "passive"
			scanNode(state, kind, node.dn or node.name or tostring(node.id), node)
		end
	end
	local itemsTab = U.build().itemsTab
	local weaponSet = itemsTab.activeItemSet.useSecondWeaponSet and 2 or 1
	for slotName, slot in pairs(itemsTab.slots) do
		local item = slot.selItemId and itemsTab.items[slot.selItemId]
		local inactive = (slot.nodeId and not spec.allocNodes[slot.nodeId]) or (slot.weaponSet and slot.weaponSet ~= weaponSet)
		if item and not inactive then
			for _, listName in ipairs(ITEM_LISTS) do
				local list = item[listName] or {}
				for i, modLine in ipairs(list) do
					if item:CheckModLineVariant(modLine) then
						state.counts.item.lines = state.counts.item.lines + 1
						if modLine.extra then
							local status = next(modLine.modList or {}) and "partial" or "unrecognised"
							local line = itemLib.formatModLine(modLine) or modLine.line
							addFinding(state, "item", (item.title or item.name) .. " (" .. slotName .. ")", line, status,
								list[i - 1] and list[i - 1].line, list[i + 1] and list[i + 1].line)
						end
					end
				end
			end
		end
	end
end

local SCOPES = { all = true, tree = true, uniques = true, gems = true, build = true }

function M.data_coverage(args)
	local scope = args.scope or "all"
	if not SCOPES[scope] then
		U.fail("scope must be 'build', 'all', 'tree', 'uniques' or 'gems'")
	end
	local state = newState(args)
	state.live = scope == "build"
	if scope == "build" then
		scanBuild(state)
		scanBuildGems(state)
	end
	if scope == "all" or scope == "tree" then
		scanTree(state)
	end
	if scope == "all" or scope == "uniques" then
		scanUniques(state)
	end
	if scope == "all" or scope == "gems" then
		scanGems(state)
	end
	table.sort(state.findings, function(a, b)
		if a.kind ~= b.kind then
			return a.kind < b.kind
		end
		if a.name ~= b.name then
			return a.name < b.name
		end
		return a.line < b.line
	end)
	for kind, count in pairs(state.counts) do
		if count.lines == 0 then
			state.counts[kind] = nil
		else
			count.supportedPercent = U.round(100 * (count.lines - count.unsupported) / count.lines, 2)
		end
	end
	return {
		counts = next(state.counts) and state.counts or nil,
		findings = state.findings,
		findingsWithModel = state.modelled,
		findingsOutsideCalc = state.outside,
		truncated = state.truncated or nil,
		note = "Listed lines have NO effect in PoB's calculations: PoB drops a whole line when any part of it is unrecognised "
			.. "('partial' only means the parser understood some words; 'noEffect' lines parse but change no number, "
			.. "model.noEffect says why). 'model' suggests how to approximate a line: "
			.. "model.config are Configuration options sharing the line's distinctive words (related, not always the "
			.. "same effect; set_config), model.customMod is a wording PoB parses for the line, usually without its "
			.. "condition (ranges at their top roll; custom_mods, only add it while the condition holds); "
			.. "model.derivation shows the arithmetic when the custom mod is an average, a conversion or a value per "
			.. "count PoB does not track. model.outsideCalc says why a line is outside PoB's calculations (event, limit, "
			.. "build-up, grants skill, PoB gap with the manual calculation, not simulated, non-combat, restriction, "
			.. "applied elsewhere; the last four replace config and custom mod suggestions). model.partOf is the whole "
			.. "modifier when it wraps across lines. model.estimate works a PoB gap out from this build's own numbers "
			.. "(scope 'build'; main skill and its minion; a few build-independent ones in every scope): values, plus a "
			.. "customMod, itemLine or config (set_config values) PoB parses when one exists. "
			.. "Check the real effect with poedb_search/poedb_page.",
	}
end

return M
