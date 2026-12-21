-- Passive tree links: the official tree URL of the current tree, importing one, and the path to a node.
local U = POBMCP.util
local M = {}

local function nodeName(node)
	return node.dn or node.name or ("#" .. tostring(node.id))
end

function M.tree_export_url()
	local current = U.build().spec
	return { url = current:EncodeURL(treeVersions[current.treeVersion].url), treeVersion = current.treeVersion }
end

function M.tree_import_url(args)
	local build = U.build()
	return U.mutate("import tree url", function()
		local treeTab = build.treeTab
		local old = build.spec
		local newSpec = new("PassiveSpec"):PassiveSpec(build, latestTreeVersion)
		local err = newSpec:DecodeURL(args.url or "")
		if err then
			U.fail(err)
		end
		newSpec.title = old.title
		newSpec.jewels = copyTable(old.jewels)
		treeTab.specList[treeTab.activeSpec] = newSpec
		treeTab:SetActiveSpec(treeTab.activeSpec)
		build.spec:BuildClusterJewelGraphs()
		return { className = newSpec.curClassName, ascendancy = newSpec.curAscendClassName, passivePointsUsed = (newSpec:CountAllocNodes()) }
	end)
end

function M.tree_path(args)
	local node = U.findNode(args.node)
	if node.alloc then
		return { node = nodeName(node), allocated = true, cost = 0 }
	end
	local path = U.allocationPath(node)
	if not path then
		return { node = nodeName(node), reachable = false }
	end
	local steps = {}
	for i = #path, 1, -1 do
		table.insert(steps, U.nodeSummary(path[i]))
	end
	return { node = nodeName(node), cost = #path, path = steps }
end

return M
