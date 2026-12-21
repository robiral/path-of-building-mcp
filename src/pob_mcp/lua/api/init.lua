-- JSON dispatch layer between the Python MCP server and the PoB build object.
local json = require("dkjson")

POBMCP = { handlers = {}, keepNull = { config_set = true, calc_what_if = true } }

local dir = POBMCP_API_DIR
POBMCP.util = dofile(dir .. "/util.lua")
local U = POBMCP.util
U.null = json.null

-- WHY: PoB's mergeKeystones re-sources the shared keystone mods when an item grants the keystone, so the tree
-- keystone stays credited to that item for the rest of the session; merge copies instead.
function modLib.mergeKeystones(env, modDB)
	env.keystonesAdded = env.keystonesAdded or {}
	for _, modObj in ipairs(modDB:Tabulate("LIST", nil, "Keystone")) do
		local keystone = env.spec.tree.keystoneMap[modObj.value]
		if keystone and not env.keystonesAdded[modObj.value] then
			env.keystonesAdded[modObj.value] = true
			local source = modObj.mod.source
			local fromItem = source and not source:lower():match("tree")
			for _, mod in ipairs(keystone.modList) do
				modDB:AddMod(fromItem and modLib.setSource(copyTable(mod), source) or mod)
			end
		end
	end
end

local MODULES = { "history", "build", "loadouts", "tree", "items", "craft", "rare", "skills", "config", "calc", "sections", "verify", "data", "reasons", "matcher",
	"modelling", "estimates", "events", "counts", "pack", "reflect", "rules", "coverage", "audit", "supports", "cluster", "hits", "selfstate", "uptime",
	"gems", "itemsets", "viscera", "tattoo", "implicits", "unique", "itemedit", "party", "treelinks", "rank", "rankgems" }

for _, name in ipairs(MODULES) do
	local module = dofile(dir .. "/" .. name .. ".lua")
	for method, handler in pairs(module) do
		POBMCP.handlers[method] = handler
	end
end

local function stripNulls(value)
	if type(value) ~= "table" then
		return value
	end
	for k, v in pairs(value) do
		if v == json.null then
			value[k] = nil
		else
			stripNulls(v)
		end
	end
	return value
end
U.stripNulls = stripNulls

--- Drops JSON nulls from a what-if call, keeping them only inside the args of operations whose method keeps nulls.
function U.stripOperationNulls(args)
	local ops = args.operations
	args.operations = nil
	stripNulls(args)
	args.operations = ops
	for _, op in ipairs(type(ops) == "table" and ops or {}) do
		if type(op) == "table" then
			local opArgs = op.args ~= json.null and op.args or nil
			op.args = nil
			stripNulls(op)
			op.args = POBMCP.keepNull[op.method] and opArgs or stripNulls(opArgs)
		end
	end
	return args
end

local function encodeException(reason, value)
	if type(value) == "function" or type(value) == "userdata" or type(value) == "thread" then
		return json.quotestring(tostring(value))
	end
	return json.quotestring("<" .. tostring(reason) .. ">")
end

local function encode(value)
	return json.encode(value, { exception = encodeException })
end

function POBMCP.call(method, argsJson)
	local handler = POBMCP.handlers[method]
	if not handler then
		return encode({ ok = false, error = "Unknown method '" .. tostring(method) .. "'" })
	end
	local args = {}
	if argsJson and argsJson ~= "" then
		local decoded, _, err = json.decode(argsJson, 1, json.null)
		if err then
			return encode({ ok = false, error = "Bad arguments: " .. err })
		end
		args = type(decoded) == "table" and decoded or {}
		if not POBMCP.keepNull[method] then
			stripNulls(args)
		end
	end
	U.takePrompt()
	local ok, result = xpcall(function()
		return handler(args)
	end, function(err)
		if type(err) == "table" and err.pobmcp then
			return err
		end
		return { message = tostring(err), trace = debug.traceback() }
	end)
	if not ok then
		local message = result.message or tostring(result)
		if not result.pobmcp and result.trace then
			message = message .. "\n" .. result.trace
		end
		return encode({ ok = false, error = U.clean(message) })
	end
	return encode({ ok = true, result = result })
end
