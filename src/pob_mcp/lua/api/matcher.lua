-- Configuration options whose labels share a modifier line's distinctive words, scored by how rare those words are.
local U = POBMCP.util
local M = {}

local SUFFIXES = { "ations", "ation", "ing", "ies", "ied", "ed", "es", "s", "e", "y" }
local STOP = {
	["the"] = true, ["you"] = true, ["your"] = true, ["are"] = true, ["and"] = true, ["for"] = true,
	["with"] = true, ["have"] = true, ["has"] = true, ["been"] = true, ["from"] = true, ["that"] = true,
	["this"] = true, ["while"] = true, ["when"] = true, ["per"] = true, ["any"] = true, ["not"] = true,
	["use"] = true, ["using"] = true, ["is"] = true, ["of"] = true, ["on"] = true, ["to"] = true,
	["in"] = true, ["do"] = true, ["does"] = true, ["at"] = true, ["if"] = true, ["or"] = true,
	["number"] = true, ["count"] = true, ["condition"] = true, ["multiplier"] = true, ["enemy"] = true,
	["all"] = true, ["can"] = true, ["its"] = true, ["one"] = true, ["two"] = true, ["was"] = true, ["but"] = true,
	["out"] = true, ["off"] = true, ["own"] = true, ["may"] = true, ["get"] = true, ["via"] = true, ["due"] = true,
}
local MIN_IDF = 3.4
local MIN_COVERAGE = 0.6

local function stem(word)
	for _, suffix in ipairs(SUFFIXES) do
		if #word - #suffix >= 4 and word:sub(-#suffix) == suffix and not (suffix == "s" and word:sub(-2) == "ss") then
			word = word:sub(1, -#suffix - 1)
			break
		end
	end
	return word:sub(1, 7)
end

local function stems(text)
	local out = {}
	-- WHY: Mana Burn is its own debuff, not Burning, so its two words stay one stem.
	local spaced = tostring(text or ""):gsub("[Mm]ana [Bb]urn", "Manaburn"):gsub("(%l)(%u)", "%1 %2")
	for word in spaced:lower():gmatch("%a+") do
		if #word >= 3 and not STOP[word] then
			out[stem(word)] = true
		end
	end
	return out
end

-- WHY: these words only qualify an option's mechanic (when, how many, how it is set), so a line naming the mechanic
-- need not repeat them.
local QUALIFIERS = stems("recently maximum last seconds past stacks active always override mode affecting")

local SELF_PHRASES = { " on you[%s%p]", " to you[%s%p]", " from you[%s%p]", " affect you[%s%p]", " against you[%s%p]" }

local function aboutYouOnly(line)
	local padded = " " .. line:lower() .. " "
	if padded:find("enem") or padded:find("monster") or padded:find("target") then
		return false
	end
	for _, phrase in ipairs(SELF_PHRASES) do
		if padded:find(phrase) then
			return true
		end
	end
	return false
end

local function countStems(df, text)
	for s in pairs(stems(text)) do
		df[s] = (df[s] or 0) + 1
	end
end

-- WHY: a word must be rare both in option labels and in game text (tree and unique lines) to identify a mechanic.
local function gameFrequencies()
	local df, n = {}, 0
	for _, node in pairs(U.main().tree[latestTreeVersion].nodes) do
		for _, line in ipairs(node.sd or {}) do
			countStems(df, line)
			n = n + 1
		end
	end
	for _, unique in ipairs(U.uniques()) do
		local item = unique.item
		for _, list in ipairs({ item.implicitModLines or {}, item.explicitModLines or {} }) do
			for _, modLine in ipairs(list) do
				countStems(df, modLine.line)
				n = n + 1
			end
		end
	end
	return df, n
end

local cache

local function optionIndex()
	if cache then
		return cache
	end
	local index = U.configIndex()
	local options, df = {}, {}
	for _, var in ipairs(index) do
		local data = index[var].data
		if data.type ~= "text" and data.label then
			local skills = type(data.ifSkill) == "table" and data.ifSkill or { data.ifSkill }
			local skill = data.ifSkill and table.concat(skills, ", ")
			local own = stems(U.clean(data.label))
			local label = U.clean(data.label) .. (skill and (" (" .. skill .. ")") or "")
			local entry = { var = var, label = label, stems = stems(label), own = own, aboutEnemy = var:find("^enemy") ~= nil,
				enemySkill = U.clean(data.label):find("^Enemy Skill") ~= nil }
			if skill then
				entry.skills, entry.skillOnly, entry.shared = {}, {}, {}
				for _, name in ipairs(skills) do
					local set = stems(name)
					table.insert(entry.skills, set)
					for word in pairs(set) do
						entry.skillOnly[word] = not own[word] or nil
						entry.shared[word] = own[word]
					end
				end
			end
			table.insert(options, entry)
			for s in pairs(entry.stems) do
				df[s] = (df[s] or 0) + 1
			end
		end
	end
	local gameDf, gameN = gameFrequencies()
	local weight = {}
	for s, count in pairs(df) do
		weight[s] = { label = math.log(#options / count), game = math.log(gameN / ((gameDf[s] or 0) + 1)) }
	end
	cache = { list = options, weight = weight }
	return cache
end

local function anyWanted(set, wanted)
	for word in pairs(set) do
		if wanted[word] then
			return true
		end
	end
	return false
end

local function namesSkill(skills, wanted)
	for _, set in ipairs(skills) do
		local named = next(set) ~= nil
		for word in pairs(set) do
			if not wanted[word] then
				named = false
			end
		end
		if named then
			return true
		end
	end
	return false
end

local function namesMechanic(option, own, wanted)
	for s in pairs(option.own) do
		if not (QUALIFIERS[s] or own[s] or option.shared and option.shared[s] and wanted[s]) then
			return false
		end
	end
	return true
end

-- INVARIANT: an option tied to skills needs one of them named in full, or a skill word its own label repeats (the other
-- skills do not count against it); the line itself names every word of the option's label but qualifiers (the gem name
-- may supply the skill's words); an enemy option needs the line to be about enemies (and an enemy-skill option about
-- their hits on you), and a line only about you rules out options about the enemy; and the option's most distinctive
-- word must be one of the matched ones. Otherwise one shared word decides the match.
local function scoreOption(option, wanted, weight, line, own)
	if option.skills and not namesSkill(option.skills, wanted) and not anyWanted(option.shared, wanted)
		or not namesMechanic(option, own, wanted)
		or option.aboutEnemy and not line:find("[Ee]nem")
		or option.enemySkill and not line:find("[Yy]ou")
		or option.label:find("[Ee]nem") and aboutYouOnly(line) then
		return nil
	end
	local total, matched, best, bestLabel, missing = 0, 0, 0, 0, 0
	for s in pairs(option.stems) do
		local w = weight[s]
		if wanted[s] then
			total = total + w.label
			matched = matched + w.label
			best = math.max(best, math.min(w.label, w.game))
			bestLabel = math.max(bestLabel, w.label)
		elseif not (option.skillOnly and option.skillOnly[s]) then
			total = total + w.label
			missing = math.max(missing, w.label)
		end
	end
	if best < MIN_IDF or total == 0 or matched / total < MIN_COVERAGE or missing >= bestLabel then
		return nil
	end
	return matched * matched / total
end

--- Up to three Configuration options naming the line's mechanic, best first; context (a gem name) counts as words of
--- the line.
function U.configMatches(line, context)
	local index = optionIndex()
	local own = stems(line)
	local wanted = stems(line .. " " .. (context or ""))
	local enemyLine = line:find("[Ee]nem") ~= nil
	local scored = {}
	for _, option in ipairs(index.list) do
		local score = scoreOption(option, wanted, index.weight, line, own)
		if score and (option.label:find("[Ee]nemy") ~= nil) == enemyLine then
			score = score * 1.05
		end
		if score then
			table.insert(scored, { var = option.var, label = option.label, score = score })
		end
	end
	table.sort(scored, function(a, b)
		return a.score > b.score or (a.score == b.score and a.var < b.var)
	end)
	local out = {}
	for i = 1, math.min(3, #scored) do
		if scored[i].score >= scored[1].score * 0.6 then
			table.insert(out, { var = scored[i].var, label = scored[i].label })
		end
	end
	return out
end

return M
