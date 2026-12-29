-- Tattoos and Runegrafts: search the ones a passive takes and apply or remove them as PoB's tree overrides.
local U = POBMCP.util
local M = {}

local TATTOO_CAP = 50

local function spec()
	return U.build().spec
end

local function tattooData()
	local data = spec().tree.tattoo
	if not (data and data.nodes) then
		U.fail("The %s passive tree has no tattoo data", tostring(spec().treeVersion))
	end
	return data.nodes
end

local function isRunegraft(tattoo)
	return (tattoo.dn or ""):find("^Runegraft") ~= nil
end

-- INVARIANT: mirrors TreeTab:ModifyNodePopup, which offers a tattoo when the node's tree name or first stat matches its
-- target and the node has enough connections.
local function fits(tattoo, node, includeLegacy)
	local treeNode = spec().tree.nodes[node.id] or node
	local name, value = treeNode.dn or "", treeNode.sd and treeNode.sd[1] or ""
	local target = tattoo.targetType or ""
	local matched = name:match((target:gsub("^Small ", "")))
		or (tattoo.targetValue and tattoo.targetValue ~= "" and value:match(tattoo.targetValue))
		or (target == "Small Attribute" and (name == "Intelligence" or name == "Strength" or name == "Dexterity"))
		or (target == "Keystone" and treeNode.type == target)
	return matched and (tattoo.MinimumConnected or 0) <= (node.linkedId and #node.linkedId or 0) and (includeLegacy or not tattoo.legacy)
end

local function entry(key, tattoo)
	return { name = key ~= "" and key or tattoo.id, displayName = tattoo.dn ~= "" and tattoo.dn or nil, id = tattoo.id,
		kind = isRunegraft(tattoo) and "runegraft" or "tattoo", target = tattoo.targetType, overrideType = tattoo.overrideType,
		stats = U.splitLines(table.concat(tattoo.sd or {}, "\n")), legacy = tattoo.legacy or nil }
end

--- The tattoo or Runegraft on a node, if any.
function U.tattooEntry(node)
	local override = spec().hashOverrides[node.id]
	return override and { name = override.dn, kind = isRunegraft(override) and "runegraft" or "tattoo", stats = U.splitLines(table.concat(override.sd or {}, "\n")) } or nil
end

--- Every tattooed or runegrafted node, and the tattoo count toward the 50 cap (Runegrafts do not count).
function U.tattooOverrides(current)
	current = current or spec()
	local out, count = {}, 0
	for id, override in pairs(current.hashOverrides or {}) do
		local original = current.tree.nodes[id]
		table.insert(out, { node = id, original = original and original.dn or nil, tattoo = override.dn,
			kind = isRunegraft(override) and "runegraft" or "tattoo" })
		count = count + ((override.isTattoo and not isRunegraft(override)) and 1 or 0)
	end
	table.sort(out, function(a, b)
		return a.node < b.node
	end)
	return out[1] and out or nil, count
end

function M.tree_search_tattoos(args)
	local nodes, node = tattooData(), args.node and U.findNode(args.node)
	local kind = args.kind and U.lower(args.kind)
	if kind and kind ~= "tattoo" and kind ~= "runegraft" and kind ~= "ascendancy" then
		U.fail("kind must be tattoo, runegraft or ascendancy")
	end
	local results = {}
	for key, tattoo in pairs(nodes) do
		local text = key .. " " .. (tattoo.dn or "") .. " " .. table.concat(tattoo.sd or {}, " ")
		local ascendancy = kind == "ascendancy" and (tattoo.overrideType or ""):find("^AscendancyTattoo")
		if (not kind or ascendancy or entry(key, tattoo).kind == kind) and U.matches(text, args.query)
			and (node and fits(tattoo, node, args.includeLegacy) or not node and (args.includeLegacy or not tattoo.legacy)) then
			table.insert(results, entry(key, tattoo))
		end
	end
	table.sort(results, function(a, b)
		return a.name < b.name
	end)
	local limited, truncated = U.limit(results, args.limit or 30)
	return { node = node and { id = node.id, name = node.dn } or nil, count = #results, truncated = truncated, tattoos = limited }
end

local function findTattoo(ref)
	local nodes, wanted = tattooData(), U.lower(ref)
	for key, tattoo in pairs(nodes) do
		if U.lower(key) == wanted or U.lower(tattoo.dn) == wanted or U.lower(tattoo.id) == wanted then
			return key, tattoo
		end
	end
	U.fail("No tattoo or Runegraft named '%s'. Use search_tattoos.", tostring(ref))
end

local function checkLimits(tattoo, nodeId)
	local current, sameLimit, ascendancy, count = spec(), {}, nil, 0
	for id, override in pairs(current.hashOverrides) do
		if id ~= nodeId then
			count = count + ((override.isTattoo and not isRunegraft(override)) and 1 or 0)
			ascendancy = ascendancy or ((override.overrideType or ""):find("^AscendancyTattoo") and id)
			for _, line in ipairs(override.sd or {}) do
				sameLimit[line] = (sameLimit[line] or 0) + 1
			end
		end
	end
	if not isRunegraft(tattoo) and count >= TATTOO_CAP then
		U.fail("The tree already has %d tattoos, the most allowed", count)
	end
	if (tattoo.overrideType or ""):find("^AscendancyTattoo") and ascendancy then
		U.fail("Only one Ascendancy tattoo is allowed; node %d already has one", ascendancy)
	end
	for _, line in ipairs(tattoo.sd or {}) do
		local limit = tonumber(line:match("^Limited to (%d+) "))
		if limit and (sameLimit[line] or 0) >= limit then
			U.fail("'%s' is already reached", line)
		end
	end
end

local function removeOverride(node)
	local current = spec()
	if not current.hashOverrides[node.id] then
		U.fail("'%s' has no tattoo or Runegraft", node.dn)
	end
	local removed = current.hashOverrides[node.id].dn
	current.hashOverrides[node.id] = nil
	current:ReplaceNode(node, current.tree.nodes[node.id])
	node.allMasteryOptions = false
	return removed
end

function M.tree_set_tattoo(args)
	return U.mutate("set tattoo", function()
		local current = spec()
		local node = U.findNode(args.node)
		if node.type == "ClassStart" or node.type == "AscendClassStart" or node.ascendancyName then
			U.fail("'%s' cannot be tattooed", node.dn)
		end
		local result = { node = node.id }
		if (args.tattoo or "") == "" then
			result.removed = removeOverride(node)
		else
			local key, tattoo = findTattoo(args.tattoo)
			if not fits(tattoo, node, true) then
				U.fail("'%s' does not fit '%s' (it targets %s); search_tattoos(node=...) lists the ones that do", key, node.dn, tostring(tattoo.targetType))
			end
			checkLimits(tattoo, node.id)
			result.replaced = current.hashOverrides[node.id] and removeOverride(node) or nil
			-- SAFETY: the tattoo table is shared by every tree; copy it so setting its node id cannot leak into other nodes.
			local override = copyTable(tattoo, true)
			override.id = node.id
			current.hashOverrides[node.id] = override
			current:ReplaceNode(node, override)
			if node.type == "Mastery" then
				node.allMasteryOptions = false
				current.masterySelections[node.id] = nil
			end
			result.tattoo = entry(key, tattoo)
		end
		current:BuildAllDependsAndPaths()
		current:AddUndoState()
		result.overrides, result.tattooCount = U.tattooOverrides()
		return result
	end)
end

return M
