-- Pure-Lua stand-in for the luautf8 C module that the PoB desktop runtime ships.
local M = {}

local charpattern = "[%z\1-\127\194-\244][\128-\191]*"
M.charpattern = charpattern

local function chars(s)
	local out = {}
	for c in s:gmatch(charpattern) do
		out[#out + 1] = c
	end
	return out
end

function M.len(s)
	local n = 0
	for _ in s:gmatch(charpattern) do
		n = n + 1
	end
	return n
end

function M.reverse(s)
	local list = chars(s)
	local out = {}
	for i = #list, 1, -1 do
		out[#out + 1] = list[i]
	end
	return table.concat(out)
end

function M.sub(s, i, j)
	local list = chars(s)
	local n = #list
	i = i or 1
	j = j or -1
	if i < 0 then i = n + i + 1 end
	if j < 0 then j = n + j + 1 end
	if i < 1 then i = 1 end
	if j > n then j = n end
	if i > j then return "" end
	return table.concat(list, "", i, j)
end

function M.char(...)
	local out = {}
	for _, cp in ipairs({ ... }) do
		if cp < 0x80 then
			out[#out + 1] = string.char(cp)
		elseif cp < 0x800 then
			out[#out + 1] = string.char(0xC0 + math.floor(cp / 0x40), 0x80 + cp % 0x40)
		elseif cp < 0x10000 then
			out[#out + 1] = string.char(0xE0 + math.floor(cp / 0x1000), 0x80 + math.floor(cp / 0x40) % 0x40, 0x80 + cp % 0x40)
		else
			out[#out + 1] = string.char(0xF0 + math.floor(cp / 0x40000), 0x80 + math.floor(cp / 0x1000) % 0x40, 0x80 + math.floor(cp / 0x40) % 0x40, 0x80 + cp % 0x40)
		end
	end
	return table.concat(out)
end

function M.next(s, i, offset)
	offset = offset or 1
	i = i or 0
	if offset >= 0 then
		local pos = i
		for _ = 1, math.max(offset, 1) do
			pos = pos + 1
			while pos <= #s and s:byte(pos) >= 0x80 and s:byte(pos) < 0xC0 do
				pos = pos + 1
			end
			if pos > #s then return nil end
		end
		return pos
	end
	local pos = i
	for _ = 1, -offset do
		pos = pos - 1
		while pos > 0 and s:byte(pos) >= 0x80 and s:byte(pos) < 0xC0 do
			pos = pos - 1
		end
		if pos < 1 then return nil end
	end
	return pos
end

M.find = string.find
M.match = string.match
M.gmatch = string.gmatch
M.gsub = string.gsub
M.byte = string.byte
M.lower = string.lower
M.upper = string.upper
M.format = string.format
M.rep = string.rep

return M
