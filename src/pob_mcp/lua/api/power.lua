-- Power ranking: evaluates passive nodes and candidate items with PoB's misc calculator without mutating the build.
local U = POBMCP.util

local function resolveStat(ref)
	ref = tostring(ref or "FullDPS")
	for _, entry in ipairs(data.powerStatList) do
		if entry.stat and (U.lower(entry.stat) == U.lower(ref) or U.lower(entry.label) == U.lower(ref)) then
			return entry
		end
	end
	return { stat = ref, label = ref }
end

local function calculator()
	local calcFunc, calcBase = U.build().calcsTab:GetMiscCalculator()
	if not calcFunc then
		U.fail("Calculator unavailable; the build has not been calculated yet")
	end
	return calcFunc, calcBase
end

local function statOf(output, statTable)
	return data.powerStatList.GetFromOutput(output, statTable)
end
U.powerStat, U.powerCalculator, U.powerOf = resolveStat, calculator, statOf

local function nodeStats(node)
	local out = {}
	for _, line in ipairs(node.sd or {}) do
		table.insert(out, U.clean(line))
	end
	return out
end

local function buildMasteryEffectNode(spec, node, effect)
	local effectNode = { id = node.id, type = node.type, name = node.name, sd = {} }
	for i, sd in ipairs(effect.sd or {}) do
		effectNode.sd[i] = sd
	end
	spec.tree:ProcessStats(effectNode)
	return effectNode
end

local function effectAssignedElsewhere(spec, node, effectId)
	for nodeId, selected in pairs(spec.masterySelections) do
		if selected == effectId and nodeId ~= node.id then
			return true
		end
	end
	return false
end

local function wantedType(types, node)
	if not types then
		return node.type ~= "ClassStart" and node.type ~= "AscendClassStart"
	end
	for _, t in ipairs(types) do
		if U.lower(t) == U.lower(node.type) then
			return true
		end
	end
	return false
end

local function inAscendancy(spec, node)
	if not node.ascendancyName then
		return true
	end
	local name = U.ascendancyName(node)
	return name == spec.curAscendClassName or name == spec.curSecondaryAscendClassName
end

local function pathSet(node, extra)
	local set = {}
	for _, pathNode in ipairs(node.path or {}) do
		if pathNode ~= node or not extra then
			set[pathNode] = true
		end
	end
	if extra then
		set[extra] = true
	end
	return set
end

local function rankAdd(args, statTable, calcFunc, base, budget)
	local build = U.build()
	local spec = build.spec
	local granted = build.calcsTab.mainEnv.grantedPassives
	local useFull = statTable.stat == "FullDPS"
	local maxDistance = args.maxDistance or 10
	local includeMasteries = args.includeMasteries ~= false
	local cache, candidates = {}, {}
	local evaluated, truncated = 0, false
	local function evaluate(node, key, entry)
		if budget.expired() then
			truncated = true
			return
		end
		if cache[key] == nil then
			cache[key] = statOf(calcFunc({ addNodes = { [node] = true } }, useFull), statTable) - base
			evaluated = evaluated + 1
		end
		entry.gain = cache[key]
		table.insert(candidates, entry)
	end
	for nodeId, node in pairs(spec.nodes) do
		local dist = node.path and U.allocationPath(node) ~= node.path and 1 or node.pathDist or 1000
		if not node.alloc and node.modKey ~= "" and not granted[nodeId] and dist <= maxDistance
			and wantedType(args.types, node) and inAscendancy(spec, node)
			and U.matches((node.dn or "") .. " " .. table.concat(nodeStats(node), " "), args.query) then
			if node.type == "Mastery" then
				if includeMasteries and not (spec.hashOverrides and spec.hashOverrides[nodeId]) then
					for _, option in ipairs(node.masteryEffects or {}) do
						local effect = spec.tree.masteryEffects[option.effect]
						if effect and not effectAssignedElsewhere(spec, node, option.effect) then
							local effectNode = buildMasteryEffectNode(spec, node, effect)
							if effectNode.modKey ~= "" then
								evaluate(effectNode, effectNode.modKey, {
									node = node, effectNode = effectNode, effectId = option.effect, distance = dist,
									stats = nodeStats(effectNode),
								})
							end
						end
					end
				end
			else
				evaluate(node, node.modKey, { node = node, distance = dist, stats = nodeStats(node) })
			end
		end
	end
	table.sort(candidates, function(a, b) return a.gain > b.gain end)
	local pathBudget = math.min(#candidates, (args.limit or 20) * 3)
	for i = 1, pathBudget do
		local entry = candidates[i]
		entry.pathGain = entry.gain
		if entry.distance > 1 and not budget.expired() and not entry.node.ascendancyName then
			local addNodes = entry.effectNode and pathSet(entry.node, entry.effectNode) or pathSet(entry.node)
			entry.pathGain = statOf(calcFunc({ addNodes = addNodes }, useFull), statTable) - base
			evaluated = evaluated + 1
		end
		entry.perPoint = entry.pathGain / math.max(entry.distance, 1)
	end
	for i = pathBudget + 1, #candidates do
		candidates[i] = nil
	end
	return candidates, evaluated, truncated
end

local function rankRemove(args, statTable, calcFunc, base, budget)
	local build = U.build()
	local spec = build.spec
	local granted = build.calcsTab.mainEnv.grantedPassives
	local useFull = statTable.stat == "FullDPS"
	local candidates, evaluated, truncated = {}, 0, false
	for nodeId, node in pairs(spec.allocNodes) do
		if node.modKey ~= "" and not granted[nodeId] and wantedType(args.types, node)
			and U.matches((node.dn or "") .. " " .. table.concat(nodeStats(node), " "), args.query) then
			if budget.expired() then
				truncated = true
				break
			end
			local loss = base - statOf(calcFunc({ removeNodes = { [node] = true } }, useFull), statTable)
			evaluated = evaluated + 1
			local dependents = {}
			for _, dep in ipairs(node.depends or {}) do
				dependents[dep] = true
			end
			local count = #(node.depends or {})
			local pathLoss = loss
			if count > 1 then
				pathLoss = base - statOf(calcFunc({ removeNodes = dependents }, useFull), statTable)
				evaluated = evaluated + 1
			end
			table.insert(candidates, {
				node = node, distance = math.max(count, 1), gain = -loss, pathGain = -pathLoss,
				perPoint = -pathLoss / math.max(count, 1), stats = nodeStats(node),
			})
		end
	end
	return candidates, evaluated, truncated
end

local function makeBudget(seconds)
	local deadline = os.clock() + (seconds or 30)
	return { expired = function() return os.clock() > deadline end }
end

local function pct(delta, base)
	if base == 0 then
		return nil
	end
	return U.round(delta / math.abs(base) * 100, 3)
end
U.powerBudget, U.powerPct = makeBudget, pct

-- WHY: PoB's misc calculator skips Full DPS only when told false, so a comparison by another stat drops it on both sides.
local function dropFullDPS(snap)
	for key in pairs(snap.values) do
		if key:match("^player:Full") then
			snap.values[key] = nil
		end
	end
end

local function compareStats(args)
	local list = {}
	for _, ref in ipairs(type(args.stats) == "table" and args.stats or {}) do
		list[#list + 1] = resolveStat(ref)
	end
	if args.stat then
		table.insert(list, 1, resolveStat(args.stat))
	end
	local useFull = not list[1]
	for _, statTable in ipairs(list) do
		useFull = useFull or statTable.stat == "FullDPS"
	end
	return list, useFull
end

local function rowStats(row, statTables, output, calcBase)
	for n, statTable in ipairs(statTables) do
		local base = statOf(calcBase, statTable)
		local delta = statOf(output, statTable) - base
		row.statDelta = n == 1 and U.round(delta, 3) or row.statDelta
		row.stats = row.stats or {}
		row.stats[statTable.stat] = { delta = U.round(delta, 3), percent = pct(delta, base) }
		row.percentSum = statTables[2] and U.round((row.percentSum or 0) + (pct(delta, base) or 0), 3) or nil
	end
end

return function(M)
	-- Ranks unallocated passives (mode=add) or allocated ones (mode=remove) by their effect on one stat.
	function M.calc_rank_passives(args)
		local statTable = resolveStat(args.stat)
		local calcFunc, calcBase = calculator()
		local base = statOf(calcBase, statTable)
		local mode = args.mode or "add"
		local budget = makeBudget(args.timeLimitSeconds)
		local started = os.clock()
		local candidates, evaluated, truncated
		if mode == "add" then
			candidates, evaluated, truncated = rankAdd(args, statTable, calcFunc, base, budget)
		elseif mode == "remove" then
			candidates, evaluated, truncated = rankRemove(args, statTable, calcFunc, base, budget)
		else
			U.fail("mode must be 'add' or 'remove'")
		end
		local sortKey = args.sortBy or "perPoint"
		if sortKey ~= "perPoint" and sortKey ~= "gain" and sortKey ~= "pathGain" then
			U.fail("sortBy must be perPoint, gain or pathGain")
		end
		table.sort(candidates, function(a, b)
			return a[sortKey] > b[sortKey]
		end)
		local results = {}
		for i = 1, math.min(#candidates, args.limit or 20) do
			local entry = candidates[i]
			local row = {
				id = entry.node.id,
				name = U.clean(entry.node.dn),
				type = entry.node.type,
				ascendancy = U.ascendancyName(entry.node),
				pointsNeeded = mode == "add" and entry.distance or nil,
				pointsRefunded = mode == "remove" and entry.distance or nil,
				gain = U.round(entry.gain, 3),
				gainPercent = pct(entry.gain, base),
				pathGain = U.round(entry.pathGain, 3),
				perPoint = U.round(entry.perPoint, 3),
				stats = entry.stats,
			}
			if entry.effectId then
				row.masteryEffect = entry.effectId
			end
			table.insert(results, row)
		end
		return {
			stat = statTable.stat,
			label = statTable.label,
			mode = mode,
			baseValue = U.round(base, 3),
			sortedBy = sortKey,
			evaluated = evaluated,
			truncated = truncated or nil,
			seconds = U.round(os.clock() - started, 2),
			note = mode == "add"
				and "gain = effect of the node alone; pathGain = effect of allocating the whole path to it; perPoint = pathGain / pointsNeeded. Allocate with allocate_passives (pass the effect for masteries)."
				or "gain = stat change from removing only this node (negative = loss); pathGain also removes nodes that would become disconnected.",
			results = results,
		}
	end

	-- Evaluates candidate items in a slot with PoB's calculator and reports stat changes versus what is equipped.
	function M.calc_compare_items(args)
		if type(args.candidates) ~= "table" or #args.candidates == 0 then
			U.fail("Provide 'candidates': a list of {text} or {unique, variant} items, plus an optional 'slot'")
		end
		local calcFunc, calcBase = calculator()
		local statTables, useFull = compareStats(args)
		local baseSnap = U.statSnapshot(calcBase)
		if not useFull then
			dropFullDPS(baseSnap)
		end
		local sortKey = statTables[2] and "percentSum" or "statDelta"
		local results = {}
		for i, candidate in ipairs(args.candidates) do
			local ok, entry = pcall(function()
				local item
				if candidate.unique then
					local template = U.findUnique(candidate.unique)
					item = U.makeItem(template.raw)
					if candidate.variant then
						item.variant = tonumber(candidate.variant) or item.variant
						item:BuildAndParseRaw()
					end
				else
					item = U.makeItem(tostring(candidate.text or ""):gsub("\r\n", "\n"))
				end
				local slot = U.pickSlot(item, candidate.slot or args.slot)
				local override = { repSlotName = slot.slotName, repItem = item }
				if item.type == "Flask" and not slot.active then
					override.toggleFlask = item
				end
				local output = calcFunc(override, useFull)
				local row = {
					index = i,
					name = U.clean(item.name),
					slot = slot.slotName,
					changes = U.statDiff(baseSnap, U.statSnapshot(output), args.limit or 25),
				}
				rowStats(row, statTables, output, calcBase)
				return row
			end)
			if ok then
				table.insert(results, entry)
			else
				table.insert(results, { index = i, error = type(entry) == "table" and entry.message or tostring(entry) })
			end
		end
		if statTables[1] then
			table.sort(results, function(a, b) return (a[sortKey] or -math.huge) > (b[sortKey] or -math.huge) end)
		end
		return { stat = statTables[1] and statTables[1].stat or nil, sortedBy = statTables[1] and sortKey or nil, results = results }
	end
end
