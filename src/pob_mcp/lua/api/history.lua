-- Undo history: build checkpoints, and mutations that roll the build back to their checkpoint when they fail.
local U = POBMCP.util

local HISTORY_LIMIT = 40

U.history = {}

function U.checkpoint(label)
	table.insert(U.history, { label = label, xml = U.saveXML(), name = U.build().buildName })
	if #U.history > HISTORY_LIMIT then
		table.remove(U.history, 1)
	end
end

--- Checkpoints the build, runs fn and recalculates; when either throws, the build and history are restored and the
--- error is raised again.
function U.transaction(label, fn)
	local name, history = U.build().buildName, { unpack(U.history) }
	U.checkpoint(label)
	local xml = U.history[#U.history].xml
	local ok, result = pcall(function()
		local out = fn() or {}
		U.recalc()
		return out
	end)
	if not ok then
		U.history = history
		U.loadXML(xml, name)
		U.recalc()
		error(result, 0)
	end
	return result
end

--- Runs a mutation as a transaction and returns the stat changes it caused.
function U.mutate(label, fn)
	local before = U.statSnapshot()
	local result = U.transaction(label, fn)
	result.statChanges = U.statDiff(before, U.statSnapshot(), 40)
	result.mainSkillProblem = U.mainSkillProblem()
	return result
end

return {}
