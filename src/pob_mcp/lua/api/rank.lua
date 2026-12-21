-- Rankers for build choices PoB's own power report leaves out: mastery swaps, anoints, cluster notables, uniques for a
-- slot and tattoos, each scored with PoB's misc calculator against the build as it is, without changing it.
local U = POBMCP.util
local M = {}

--- A scoring context: the stat, its base value, the calculator and a time budget shared by one ranking.
function U.rankContext(args)
	local statTable = U.powerStat(args.stat or "CombinedDPS")
	local calcFunc, calcBase = U.powerCalculator()
	return { stat = statTable, useFull = statTable.stat == "FullDPS", calc = calcFunc, base = U.powerOf(calcBase, statTable),
		budget = U.powerBudget(tonumber(args.timeLimitSeconds) or 45), evaluated = 0, started = os.clock() }
end

--- Stat change from one calculator override (nil once the time budget is spent).
function U.rankScore(ctx, override)
	if ctx.budget.expired() then
		ctx.truncated = true
		return nil
	end
	ctx.evaluated = ctx.evaluated + 1
	return U.powerOf(ctx.calc(override, ctx.useFull), ctx.stat) - ctx.base
end

--- The ranking result: rows sorted by gain, with percentages and the shared fields every ranker reports.
function U.rankResult(ctx, rows, limit, extra)
	table.sort(rows, function(a, b) return a.gain > b.gain end)
	for _, row in ipairs(rows) do
		row.gainPercent = U.powerPct(row.gain, ctx.base)
		row.gain = U.round(row.gain, 3)
	end
	local out = { stat = ctx.stat.stat, label = ctx.stat.label, baseValue = U.round(ctx.base, 3), evaluated = ctx.evaluated,
		truncated = ctx.truncated, seconds = U.round(os.clock() - ctx.started, 2), results = U.limit(rows, limit or 15) }
	for key, value in pairs(extra or {}) do
		out[key] = value
	end
	return out
end

local function lines(node)
	local out = {}
	for _, line in ipairs(node.sd or {}) do
		out[#out + 1] = U.clean(line)
	end
	return out
end

local function masteryNode(spec, node, effect)
	local effectNode = { id = node.id, type = node.type, name = node.name, dn = node.dn, sd = {} }
	for i, line in ipairs(effect.sd or {}) do
		effectNode.sd[i] = line
	end
	spec.tree:ProcessStats(effectNode)
	return effectNode
end

local function usedElsewhere(spec, nodeId, effectId)
	for other, selected in pairs(spec.masterySelections) do
		if selected == effectId and other ~= nodeId then
			return true
		end
	end
	return false
end

function M.calc_rank_masteries(args)
	local ctx, spec, rows = U.rankContext(args), U.build().spec, {}
	for nodeId, node in pairs(spec.allocNodes) do
		local overridden = spec.hashOverrides and spec.hashOverrides[nodeId]
		local current = spec.masterySelections[nodeId]
		for _, option in ipairs(not overridden and node.type == "Mastery" and node.masteryEffects or {}) do
			local effect = spec.tree.masteryEffects[option.effect]
			if effect and option.effect ~= current and not usedElsewhere(spec, nodeId, option.effect) then
				local gain = U.rankScore(ctx, { removeNodes = { [node] = true }, addNodes = { [masteryNode(spec, node, effect)] = true } })
				if gain then
					rows[#rows + 1] = { mastery = U.clean(node.dn), node = nodeId, effect = option.effect, stats = lines(effect),
						current = lines(node), gain = gain }
				end
			end
		end
	end
	return U.rankResult(ctx, rows, args.limit, {
		note = "gain = the stat change from swapping an allocated mastery's effect for this one; apply with set_mastery(node, effect)" })
end

local function anointedItem(amulet, node)
	local item = U.makeItem(amulet:BuildRaw())
	for i = #item.enchantModLines, 1, -1 do
		if tostring(item.enchantModLines[i].line):find("^Allocates ") then
			table.remove(item.enchantModLines, i)
		end
	end
	table.insert(item.enchantModLines, 1, { crafted = true, line = "Allocates " .. node.dn })
	item:BuildAndParseRaw()
	return item
end

function M.calc_rank_anoints(args)
	local ctx, build, rows = U.rankContext(args), U.build(), {}
	local slot = build.itemsTab.slots.Amulet
	local amulet = slot and slot.selItemId ~= 0 and build.itemsTab.items[slot.selItemId] or nil
	local current = {}
	for _, name in ipairs(amulet and build.itemsTab:getAnoint(amulet) or {}) do
		current[U.lower(name)] = true
	end
	local granted = U.env().grantedPassives or {}
	for id, node in pairs(build.spec.tree.nodes) do
		if node.recipe and node.type == "Notable" and not build.spec.allocNodes[id] and not granted[id] and not current[U.lower(node.dn)]
			and U.matches(node.dn .. " " .. table.concat(lines(node), " "), args.query) then
			local gain = U.rankScore(ctx, { addNodes = { [node] = true } })
			if gain then
				rows[#rows + 1] = { name = node.dn, id = id, oils = node.recipe, amuletText = "Allocates " .. node.dn, stats = lines(node),
					gain = gain, screenGain = U.round(gain, 3), exact = false, node = node }
			end
		end
	end
	table.sort(rows, function(a, b) return a.gain > b.gain end)
	for i = 1, math.min(#rows, 3 * (args.limit or 15)) do
		local gain = amulet and U.rankScore(ctx, { repSlotName = "Amulet", repItem = anointedItem(amulet, rows[i].node) })
		rows[i].gain, rows[i].exact = gain or rows[i].gain, gain and true or false
	end
	for _, row in ipairs(rows) do
		row.node = nil
	end
	return U.rankResult(ctx, rows, args.limit, { currentAnoint = next(current) and amulet and build.itemsTab:getAnoint(amulet) or nil,
		note = "screenGain allocates the notable on top of the build; exact=true rows replace the amulet's anoint (losing the current "
			.. "one) with repSlotName='Amulet'. Anoint with craft_rare(..., enchants=[amuletText]) or the amulet's enchant line." })
end

local function setOf(list)
	local set = {}
	for _, value in ipairs(list) do
		set[value] = true
	end
	return set
end

function M.calc_rank_cluster_notables(args)
	local ctx, rows = U.rankContext(args), {}
	local size = args.size and (U.lower(args.size):gsub("^%l", string.upper)) .. " Cluster Jewel"
	for name, node in pairs(U.build().spec.tree.clusterNodeMap) do
		local info = data.clusterJewelInfoForNotable[name]
		if node.type == "Notable" and info and (not size or info.size[size]) and node.modKey ~= ""
			and U.matches(name .. " " .. table.concat(lines(node), " "), args.query) then
			local gain = U.rankScore(ctx, { addNodes = { [node] = true } })
			if gain then
				local enchants = {}
				for _, tag in ipairs(info.jewelTypes) do
					for _, jewel in pairs(data.clusterJewels.jewels) do
						enchants[#enchants + 1] = jewel.skills[tag] and jewel.skills[tag].name or nil
					end
				end
				rows[#rows + 1] = { name = name, sizes = U.sortedKeys(info.size), enchants = U.sortedKeys(setOf(enchants)),
					stats = lines(node), gain = gain }
			end
		end
	end
	return U.rankResult(ctx, rows, args.limit, { note = "gain = the stat change from this notable alone (cluster small passives "
		.. "not included); write the jewel with search_mods(base='Large Cluster Jewel', cluster=<enchant>) and craft_rare" })
end

local function currentVariant(item)
	local name = item.variantList and item.variant and item.variantList[item.variant]
	return name and U.clean(name) or nil
end

function M.calc_rank_uniques(args)
	local ctx, build, rows = U.rankContext(args), U.build(), {}
	local slot = U.slotFor(args.slot or "")
	if slot.nodeId and not U.env().allocNodes[slot.nodeId] then
		U.fail("%s is not allocated: allocate the socket before ranking jewels for it", slot.slotName)
	end
	local level = build.characterLevel or 100
	for _, entry in ipairs(U.uniques()) do
		local template = entry.item
		local variant = currentVariant(template)
		local legacy = variant and (variant:find("^Pre ") or variant:find("Legacy"))
		local jewel = template.jewelData or {}
		-- WHY: these rebuild the passive tree, which PoB compares only with a rebuilt spec (ItemsTab itemChangesPassiveTree).
		local reworks = template.clusterJewel or jewel.conqueredBy or jewel.intuitiveLeapLike or jewel.impossibleEscapeKeystone
		local required = template.requirements and template.requirements.level or 0
		if not legacy and not reworks and required <= level and build.itemsTab:IsItemValidForSlot(template, slot.slotName)
			and U.matches(entry.name, args.query) then
			local ok, item = pcall(U.makeItem, template.raw)
			local override = ok and { repSlotName = slot.slotName, repItem = item } or nil
			if ok and item.type == "Flask" and not slot.active then
				override.toggleFlask = item
			end
			local gain = ok and U.rankScore(ctx, override)
			if gain then
				rows[#rows + 1] = { name = entry.name, variant = variant, gain = gain, requiredLevel = required,
					grantsSkill = (item.grantedSkills and item.grantedSkills[1]) and true or nil }
			end
		end
	end
	return U.rankResult(ctx, rows, args.limit, { slot = slot.slotName,
		note = "gain = the stat change from this unique (its current variant, mid rolls) in place of what the slot holds; "
			.. "grantsSkill uniques add a skill PoB calculates only once it is set up. Price with price_check; equip with equip_unique." })
end

-- INVARIANT: the target rules of TreeTab:ModifyNodePopup: the node's name or first line, any small attribute for
-- 'Small Attribute', enough linked nodes, and no legacy tattoos.
local function tattooFits(tattoo, treeNode)
	local name, value = treeNode.dn or "", (treeNode.sd and treeNode.sd[1]) or ""
	local linked = treeNode.linkedId and #treeNode.linkedId or 0
	return (name:match((tattoo.targetType:gsub("^Small ", ""))) or (tattoo.targetValue ~= "" and value:match(tattoo.targetValue))
		or (tattoo.targetType == "Small Attribute" and (name == "Intelligence" or name == "Strength" or name == "Dexterity")))
		and tattoo.MinimumConnected <= linked and not tattoo.legacy
end

local function tattooKind(tattoo)
	return tostring(tattoo.dn):find("^Runegraft") and "runegraft" or "tattoo"
end

local function tattooTargets(spec, args)
	if args.node then
		local node = U.findNode(args.node, true)
		return { [node.id] = spec.allocNodes[node.id] or U.fail("%s is not allocated", U.clean(node.dn)) }
	end
	return spec.allocNodes
end

function M.calc_rank_tattoos(args)
	local ctx, spec, best, cache = U.rankContext(args), U.build().spec, {}, {}
	if args.kind and args.kind ~= "tattoo" and args.kind ~= "runegraft" then
		U.fail("kind must be 'tattoo' or 'runegraft'")
	end
	for nodeId, node in pairs(tattooTargets(spec, args)) do
		local treeNode = spec.tree.nodes[nodeId]
		if treeNode and (treeNode.type == "Normal" or treeNode.type == "Mastery") and not treeNode.ascendancyName then
			for key, tattoo in pairs(spec.tree.tattoo.nodes) do
				if tattoo.targetType ~= "Keystone" and (not args.kind or tattooKind(tattoo) == args.kind) and tattooFits(tattoo, treeNode) then
					local cacheKey = (node.modKey or node.dn) .. "|" .. key
					if cache[cacheKey] == nil then
						local copy = copyTable(tattoo, true)
						copy.id = nodeId
						cache[cacheKey] = U.rankScore(ctx, { removeNodes = { [node] = true }, addNodes = { [copy] = true } }) or false
					end
					local gain = cache[cacheKey]
					if gain and (not best[key] or gain > best[key].gain) then
						best[key] = { name = tattoo.dn, kind = tattooKind(tattoo), node = U.clean(node.dn), nodeId = nodeId, stats = lines(tattoo), gain = gain }
					end
				end
			end
		end
	end
	local rows = {}
	for _, row in pairs(best) do
		rows[#rows + 1] = row
	end
	return U.rankResult(ctx, rows, args.limit, { note = "gain = the stat change from putting the tattoo on its best allocated target "
		.. "node (node, nodeId) in place of that node's own stats; PoB's limits on tattoo counts still apply." })
end

return M
