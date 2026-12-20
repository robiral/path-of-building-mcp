-- Passive tree: search, inspect, allocate/deallocate and masteries.
local U = POBMCP.util
local M = {}

local TYPE_ALIASES = {
	normal = "Normal", small = "Normal", notable = "Notable", keystone = "Keystone", mastery = "Mastery",
	socket = "Socket", jewel = "Socket", jewel_socket = "Socket", classstart = "ClassStart", ascendancy = "ascendancy",
}

local function spec()
	return U.build().spec
end

local function nodeName(node)
	return node.dn or node.name or ("#" .. tostring(node.id))
end

local function nodeStats(node)
	local out = {}
	for _, line in ipairs(node.sd or {}) do
		line = U.clean(line)
		if line:find("%S") then
			table.insert(out, line)
		end
	end
	return out
end

local function masteryOptions(node)
	local options = {}
	local selections = spec().masterySelections
	for _, entry in ipairs(node.masteryEffects or {}) do
		local effect = spec().tree.masteryEffects[entry.effect]
		if effect then
			local takenBy = isValueInTable(selections, effect.id)
			table.insert(options, {
				effectId = effect.id,
				stats = nodeStats(effect),
				selected = selections[node.id] == effect.id,
				unavailable = takenBy and takenBy ~= node.id or nil,
			})
		end
	end
	return options
end

-- WHY: PoB allocates a node that a radius jewel lets you take unconnected (Thread of Hope, Impossible Escape,
-- Intuitive Leap) on its own, without the rest of its path.
function U.allocationPath(node)
	if node.path and node.intuitiveLeapLikesAffecting and #node.intuitiveLeapLikesAffecting > 0 then
		return { node }
	end
	return node.path
end

function U.nodeSummary(node, withStats)
	local entry = {
		id = node.id,
		name = nodeName(node),
		type = node.type,
		ascendancy = U.ascendancyName(node),
		allocated = node.alloc or false,
	}
	if not node.alloc then
		local path = U.allocationPath(node)
		entry.pointsToAllocate = path and #path or nil
		entry.reachable = path ~= nil
	end
	if withStats ~= false then
		entry.stats = nodeStats(node)
	end
	if node.type == "Mastery" and spec().masterySelections[node.id] then
		entry.masteryEffectId = spec().masterySelections[node.id]
	end
	if node.conqueredBy then
		entry.conqueredBy = { conqueror = node.conqueredBy.conqueror.type, seed = node.conqueredBy.id }
	end
	return entry
end

local function nodeKind(node)
	return node.ascendancyName and "ascendancy" or node.type
end

local function candidatesByName(name)
	local lname = U.lower(name)
	local found = {}
	for _, node in pairs(spec().nodes) do
		if U.lower(nodeName(node)) == lname then
			table.insert(found, node)
		end
	end
	return found
end

-- WHY: an ascendancy shares its name with its start node and with nodes of other classes' ascendancies ('Warden'),
-- so only nodes of the build's own ascendancies stay, and names still spanning ascendancies need an id.
local function ownCandidates(found)
	local current = spec()
	local mine = { [current.curAscendClassBaseName or ""] = true }
	mine[current.curSecondaryAscendClass and current.curSecondaryAscendClass.id or ""] = true
	local kept, kinds, listed = {}, {}, {}
	for _, node in ipairs(found) do
		if not node.isAscendancyStart and (not node.ascendancyName or mine[node.ascendancyName]) then
			table.insert(kept, node)
		end
	end
	for _, node in ipairs(#kept == 0 and found or {}) do
		if node.ascendancyName and mine[node.ascendancyName] then
			table.insert(kept, node)
		end
	end
	kept = #kept > 0 and kept or found
	for _, node in ipairs(kept) do
		kinds[node.ascendancyName or ""] = true
		table.insert(listed, string.format("%d (%s)", node.id, U.ascendancyName(node) or "passive tree"))
	end
	if #U.sortedKeys(kinds) > 1 then
		table.sort(listed)
		U.fail("'%s' names passives in several ascendancies: %s; pass the id", nodeName(kept[1]), table.concat(listed, ", "))
	end
	return kept
end

-- Resolves a node reference (numeric id or exact name). For duplicate names prefers the
-- allocated node when wantAllocated, otherwise the reachable one with the shortest path.
function U.findNode(ref, wantAllocated)
	local nodes = spec().nodes
	local id = tonumber(ref)
	if id then
		local node = nodes[id]
		if not node then
			U.fail("No passive node with id %d", id)
		end
		return node
	end
	local found = candidatesByName(ref or "")
	if #found == 0 then
		U.fail("No passive node named '%s'. Use search_passives to find the exact name or id.", tostring(ref))
	end
	found = ownCandidates(found)
	-- INVARIANT: never-allocated nodes have alloc == nil but deallocated ones false; compare booleans or sort fails.
	table.sort(found, function(a, b)
		local aAlloc, bAlloc = a.alloc == true, b.alloc == true
		if aAlloc ~= bAlloc then
			return aAlloc == (wantAllocated == true)
		end
		return (a.pathDist or 1000) < (b.pathDist or 1000)
	end)
	return found[1]
end

function M.tree_search(args)
	local want = args.type and TYPE_ALIASES[U.lower(args.type):gsub("[%s%-]", "_")]
	if args.type and not want then
		U.fail("Unknown node type '%s' (normal, notable, keystone, mastery, socket, ascendancy)", args.type)
	end
	local results = {}
	for _, node in pairs(spec().nodes) do
		local kind = nodeKind(node)
		local typeOk = not want or kind == want or (want == "ascendancy" and node.ascendancyName)
		local ascOk = not args.ascendancy or U.lower(U.ascendancyName(node)) == U.lower(args.ascendancy)
			or U.lower(node.ascendancyName) == U.lower(args.ascendancy)
		local allocOk = args.allocated == nil or (node.alloc or false) == args.allocated
		if typeOk and ascOk and allocOk and kind ~= "ClassStart" and kind ~= "AscendClassStart" then
			local text = nodeName(node) .. "\n" .. table.concat(node.sd or {}, "\n")
			if node.type == "Mastery" then
				for _, option in ipairs(node.masteryEffects or {}) do
					local effect = spec().tree.masteryEffects[option.effect]
					text = text .. "\n" .. table.concat(effect and effect.sd or {}, "\n")
				end
			end
			if U.matches(text, args.query) and (args.ascendancy or not node.ascendancyName or want == "ascendancy" or args.includeAscendancy) then
				table.insert(results, node)
			end
		end
	end
	table.sort(results, function(a, b)
		local la, lb = U.lower(nodeName(a)) == U.lower(args.query), U.lower(nodeName(b)) == U.lower(args.query)
		if la ~= lb then
			return la
		end
		local ra, rb = a.type == "Keystone" and 0 or a.type == "Notable" and 1 or 2, b.type == "Keystone" and 0 or b.type == "Notable" and 1 or 2
		if ra ~= rb then
			return ra < rb
		end
		return (a.pathDist or 1000) < (b.pathDist or 1000)
	end)
	local limited, truncated = U.limit(results, args.limit or 25)
	local out = {}
	for _, node in ipairs(limited) do
		table.insert(out, U.nodeSummary(node))
	end
	return { count = #results, truncated = truncated, nodes = out }
end

function M.tree_node(args)
	local node = U.findNode(args.node, args.preferAllocated)
	local info = U.nodeSummary(node)
	info.reminderText = node.reminderText and node.reminderText[1] and U.splitLines(table.concat(node.reminderText, "\n")) or nil
	info.flavourText = node.flavourText and U.clean(type(node.flavourText) == "table" and table.concat(node.flavourText, " ") or node.flavourText) or nil
	info.linked = {}
	for _, other in ipairs(node.linked or {}) do
		table.insert(info.linked, { id = other.id, name = nodeName(other), type = other.type, allocated = other.alloc or false })
	end
	local path = U.allocationPath(node)
	if path and not node.alloc then
		info.path = {}
		for i = #path, 1, -1 do
			table.insert(info.path, { id = path[i].id, name = nodeName(path[i]) })
		end
	end
	if node.alloc and node.depends and #node.depends > 1 then
		info.removingAlsoRemoves = {}
		for _, dep in ipairs(node.depends) do
			if dep ~= node then
				table.insert(info.removingAlsoRemoves, nodeName(dep))
			end
		end
	end
	if node.type == "Mastery" then
		info.masteryOptions = masteryOptions(node)
	end
	if node.type == "Socket" then
		local socket, jewel = U.build().itemsTab:GetSocketAndJewelForNodeID(node.id)
		info.socketedJewel = jewel and jewel.name or nil
		info.jewelSlot = socket and socket.slotName or nil
		info.isClusterSocket = node.expansionJewel ~= nil
	end
	info.duplicates = #candidatesByName(nodeName(node)) - 1
	info.tattoo = U.tattooEntry(node)
	local unsupported = {}
	for _, entry in ipairs(U.nodeUnsupported(node)) do
		table.insert(unsupported, entry.line)
	end
	info.notCalculatedByPoB = #unsupported > 0 and unsupported or nil
	return info
end

local function selectMastery(node, effectRef)
	if spec().hashOverrides[node.id] then
		U.fail("'%s' is runegrafted; remove with set_tattoo", nodeName(node))
	end
	local chosen
	for _, option in ipairs(node.masteryEffects or {}) do
		local effect = spec().tree.masteryEffects[option.effect]
		if effect and (tonumber(effectRef) == effect.id or U.matches(table.concat(effect.sd or {}, " "), tostring(effectRef))) then
			chosen = effect
			break
		end
	end
	if not chosen then
		U.fail("Mastery '%s' has no effect matching '%s'. Inspect it with passive_info to list options.", nodeName(node), tostring(effectRef))
	end
	local current = spec()
	local takenBy = isValueInTable(current.masterySelections, chosen.id)
	if takenBy and takenBy ~= node.id then
		U.fail("That mastery effect is already selected on node %d", takenBy)
	end
	node.sd = chosen.sd
	node.allMasteryOptions = false
	node.reminderText = { "Tip: Right click to select a different effect" }
	current.tree:ProcessStats(node)
	current.masterySelections[node.id] = chosen.id
	if not node.alloc then
		current:AllocNode(node)
	end
	return chosen
end

function M.tree_allocate(args)
	local current = spec()
	return U.mutate("allocate passives", function()
		local allocated, failed = {}, {}
		for _, ref in ipairs(args.nodes or {}) do
			local ok, err = pcall(function()
				local node = U.findNode(type(ref) == "table" and ref.node or ref)
				local effectRef = type(ref) == "table" and ref.effect or (args.masteryEffects and (args.masteryEffects[tostring(node.id)] or args.masteryEffects[nodeName(node)]))
				if node.alloc and not effectRef then
					table.insert(allocated, { node = nodeName(node), id = node.id, pointsSpent = 0, note = "already allocated" })
					return
				end
				if not node.path and not node.alloc then
					U.fail("'%s' cannot be connected to the current tree (wrong ascendancy or unreachable)", nodeName(node))
				end
				local cost = node.alloc and 0 or #U.allocationPath(node)
				if node.type == "Mastery" then
					if not effectRef then
						U.fail("'%s' is a mastery: pass an effect (id or text). Options: use passive_info.", nodeName(node))
					end
					local effect = selectMastery(node, effectRef)
					table.insert(allocated, { node = nodeName(node), id = node.id, pointsSpent = cost, effect = nodeStats(effect) })
				else
					current:AllocNode(node)
					table.insert(allocated, { node = nodeName(node), id = node.id, pointsSpent = cost })
				end
			end)
			if not ok then
				table.insert(failed, { node = type(ref) == "table" and ref.node or ref, error = type(err) == "table" and err.message or tostring(err) })
			end
		end
		current:AddUndoState()
		local used = current:CountAllocNodes()
		return { allocated = allocated, failed = failed, passivePointsUsed = used }
	end)
end

function M.tree_deallocate(args)
	local current = spec()
	return U.mutate("deallocate passives", function()
		local removed, failed = {}, {}
		for _, ref in ipairs(args.nodes or {}) do
			local ok, err = pcall(function()
				local node = U.findNode(ref, true)
				if not node.alloc then
					U.fail("'%s' is not allocated", nodeName(node))
				end
				if node.type == "ClassStart" or node.type == "AscendClassStart" then
					U.fail("Class start nodes cannot be removed")
				end
				local names = {}
				for _, dep in ipairs(node.depends or { node }) do
					table.insert(names, nodeName(dep))
				end
				current:DeallocNode(node)
				table.insert(removed, { node = nodeName(node), id = node.id, alsoRemoved = #names > 1 and names or nil })
			end)
			if not ok then
				table.insert(failed, { node = ref, error = type(err) == "table" and err.message or tostring(err) })
			end
		end
		current:AddUndoState()
		return { removed = removed, failed = failed, passivePointsUsed = (current:CountAllocNodes()) }
	end)
end

function M.tree_set_mastery(args)
	return U.mutate("set mastery", function()
		local node = U.findNode(args.node, true)
		if node.type ~= "Mastery" or not (node.alloc or node.path) then
			U.fail(node.type ~= "Mastery" and "'%s' is not a mastery node" or "'%s' cannot be connected to the current tree (wrong ascendancy or unreachable)", nodeName(node))
		end
		local effect = selectMastery(node, args.effect)
		spec():AddUndoState()
		return { node = nodeName(node), id = node.id, effect = nodeStats(effect) }
	end)
end

function M.tree_allocated(args)
	local groups = { Keystone = {}, Notable = {}, Mastery = {}, Socket = {}, ascendancy = {}, Normal = {} }
	for _, node in pairs(spec().allocNodes) do
		local kind = nodeKind(node)
		if groups[kind] then
			table.insert(groups[kind], node)
		end
	end
	local out = { counts = {} }
	for kind, list in pairs(groups) do
		table.sort(list, function(a, b)
			return nodeName(a) < nodeName(b)
		end)
		out.counts[kind] = #list
		local detail = args.detail or kind ~= "Normal"
		out[kind] = {}
		for _, node in ipairs(list) do
			table.insert(out[kind], detail and U.nodeSummary(node) or nodeName(node))
		end
	end
	local granted = {}
	for id in pairs(U.build().calcsTab.mainEnv.grantedPassives or {}) do
		table.insert(granted, spec().nodes[id] and nodeName(spec().nodes[id]) or tostring(id))
	end
	table.sort(granted)
	out.grantedByItems = granted[1] and granted or nil
	out.overrides, out.tattooCount = U.tattooOverrides()
	local used, ascUsed = spec():CountAllocNodes()
	out.passivePointsUsed, out.ascendancyPointsUsed = used, ascUsed
	return out
end

function M.tree_reset(args)
	return U.mutate("reset tree", function()
		local current = spec()
		local ascendancy = current.curAscendClassId
		current:ResetNodes()
		current:SelectClass(current.curClassId)
		if args.keepAscendancy ~= false and ascendancy then
			current:SelectAscendClass(ascendancy)
		end
		current:AddUndoState()
		return { reset = true }
	end)
end

return M
