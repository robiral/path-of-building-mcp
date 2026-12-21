-- Boots Path of Building headlessly inside an embedded LuaJIT state.
-- Expects the process working directory to be PoB's src folder and these globals from the
-- Python host: POBMCP_SRC, POBMCP_RUNTIME, POBMCP_USER, POBMCP_SANDBOX, POBMCP_SHIM, POBMCP_LOG,
-- POBMCP_INFLATE, POBMCP_DEFLATE, POBMCP_MAKEDIR and POBMCP_LOADSRC.
local srcDir, runtimeDir, userDir, sandboxDir = POBMCP_SRC, POBMCP_RUNTIME, POBMCP_USER, POBMCP_SANDBOX

package.path = srcDir .. "/?.lua;" .. runtimeDir .. "/lua/?.lua;" .. runtimeDir .. "/lua/?/init.lua"
-- SAFETY: PoB is pure Lua; native modules (ffi, C loaders) would bypass the file sandbox below.
package.cpath = ""
package.loadlib = nil
package.preload.ffi = nil
package.loaded.ffi = nil
ffi = nil
for i = #package.loaders, 3, -1 do
	table.remove(package.loaders, i)
end
package.preload["lua-utf8"] = function()
	return dofile(POBMCP_SHIM)
end

arg = {}

local logSink = POBMCP_LOG
local function emit(text)
	if logSink then
		logSink(text)
	end
end

print = function(...)
	local parts = {}
	for i = 1, select("#", ...) do
		parts[#parts + 1] = tostring((select(i, ...)))
	end
	emit(table.concat(parts, "\t"))
end
io.output(io.stderr)

local realGetenv = os.getenv
local hiddenEnv = { CI = true, REGENERATE_MOD_CACHE = true }
os.getenv = function(name)
	if hiddenEnv[name] then
		return nil
	end
	return realGetenv(name)
end

-- WHY: PoB writes settings, autosaves and caches next to its sources in dev mode; only the sandbox may be written.
local function normalise(path)
	path = tostring(path):gsub("\\", "/")
	if not path:match("^%a:/") and not path:match("^/") then
		path = srcDir .. "/" .. path
	end
	return path:match("^%a:/") and path:lower() or path
end

local function prefix(dir)
	return (normalise(dir):gsub("/*$", "/"))
end

local sandboxPrefix, srcPrefix, runtimePrefix = prefix(sandboxDir), prefix(srcDir), prefix(runtimeDir)

local function under(full, dirPrefix)
	return (full .. "/"):sub(1, #dirPrefix) == dirPrefix
end

-- SAFETY: setup installs PoB inside the data directory by default, so its sources stay read-only there too.
function POBMCP_WRITABLE(path)
	local full = normalise(path)
	if ("/" .. full .. "/"):find("/%.%./") then
		return false
	end
	return under(full, sandboxPrefix) and not under(full, srcPrefix) and not under(full, runtimePrefix)
end

local realOpen, realRemove, realRename = io.open, os.remove, os.rename
io.open = function(path, mode)
	if mode and mode:find("[wa+]") and not POBMCP_WRITABLE(path) then
		emit("pob-mcp: blocked write to " .. tostring(path))
		return nil, "pob-mcp: writes outside the sandbox are disabled"
	end
	return realOpen(path, mode)
end
os.remove = function(path)
	if not POBMCP_WRITABLE(path) then
		return nil, "pob-mcp: deletes outside the sandbox are disabled"
	end
	return realRemove(path)
end
os.rename = function(from, to)
	if not (POBMCP_WRITABLE(from) and POBMCP_WRITABLE(to)) then
		return nil, "pob-mcp: renames outside the sandbox are disabled"
	end
	return realRename(from, to)
end
local realOutput, realInput = io.output, io.input
io.output = function(file)
	if type(file) == "string" then
		file = assert(io.open(file, "w"))
	end
	return realOutput(file)
end
io.input = function(file)
	if type(file) == "string" then
		file = assert(io.open(file, "r"))
	end
	return realInput(file)
end
os.execute = function()
	return nil, "pob-mcp: process execution is disabled"
end
os.exit = function()
	error("pob-mcp: os.exit is disabled", 2)
end
io.popen = nil

function __pobmcp_sn(v, k)
	if v == nil then
		return nil
	end
	return v[k]
end

function __pobmcp_snm(v, name, ...)
	if v == nil then
		return nil
	end
	return v[name](v, ...)
end

local downlevel = POBMCP_LOADSRC
local nativeLoadfile, nativeLoad = loadfile, load

-- SAFETY: precompiled bytecode skips LuaJIT's verifier and can corrupt memory, so chunks load as text only.
function load(chunk, name)
	return nativeLoad(chunk, name, "t")
end
loadstring = load

function loadfile(path)
	if path == nil then
		return nil, "pob-mcp: reading a chunk from stdin is disabled"
	end
	local src = downlevel(path)
	if src then
		return loadstring(src, "@" .. path)
	end
	return nativeLoadfile(path, "t")
end

function dofile(path)
	local func = assert(loadfile(path))
	return func()
end

table.insert(package.loaders, 2, function(name)
	local path = package.searchpath(name, package.path)
	if not path then
		return nil
	end
	local src = downlevel(path)
	if src then
		return assert(loadstring(src, "@" .. path))
	end
	return nil
end)

dofile("_SimpleGraphic.def.lua")

function ConPrintf(fmt, ...)
	local ok, text = pcall(string.format, fmt, ...)
	emit(ok and text or tostring(fmt))
end

function GetVirtualScreenSize()
	return 1920, 1080
end

function GetTime()
	return math.floor(os.clock() * 1000)
end

function GetScriptPath()
	return srcDir
end

function GetRuntimePath()
	return runtimeDir
end

function GetUserPath()
	return userDir
end

function MakeDir(path)
	if POBMCP_WRITABLE(path) then
		return POBMCP_MAKEDIR(path)
	end
	return true
end

Inflate = POBMCP_INFLATE
Deflate = POBMCP_DEFLATE

__callbackTable__ = {}

function runCallback(name, ...)
	if __callbackTable__[name] then
		return __callbackTable__[name](...)
	elseif __mainObject__ and __mainObject__[name] then
		return __mainObject__[name](__mainObject__, ...)
	end
end

local realRequire = require
function require(name)
	if name == "lcurl.safe" then
		return nil
	end
	return realRequire(name)
end

dofile("Launch.lua")

runCallback("OnInit")
if __mainObject__.main then
	__mainObject__.main.disableDevAutoSave = true
	__mainObject__.main.SaveSettings = function() end
	__mainObject__.main:ChangeUserPath(userDir .. "/", true)
end
runCallback("OnFrame")

if __mainObject__.promptMsg then
	error("Path of Building failed to start: " .. tostring(__mainObject__.promptMsg))
end

local main = __mainObject__.main
while main.onFrameFuncs and main.onFrameFuncs["LoadItems"] do
	main.onFrameFuncs["LoadItems"]()
end

return main
