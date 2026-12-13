-- Ways to approximate a modifier line PoB ignores: rewordings and formulas PoB parses, joined with matching Configuration options.
local U = POBMCP.util
local M = {}

local LEADING = { "^[Ww]hen [^,]+, ", "^[Oo]n [^,]+, ", "^[Ii]f [^,]+, ", "^[Ww]hile [^,]+, ", "^[Aa]fter [^,]+, ", "^[Ee]very [^,]+, " }
local TRAILING = { " if .+$", " while .+$", " when .+$", " for %d+ seconds?.*$", " on [%a ]+$", " after .+$", " during .+$", " against .+$", " until .+$" }

-- WHY: one-off events lose their meaning without the trigger ("Gain 100 Life when ..." would parse as +100 maximum Life).
local ONE_OFF = { "^Gain %d", "^Recover", "^Lose ", "^Take %d" }

local function fullyParsed(text)
	for _, pattern in ipairs(ONE_OFF) do
		if text:find(pattern) then
			return false
		end
	end
	local mods, extra = modLib.parseMod(text)
	return mods and #mods > 0 and not extra
end

-- Wordings PoB's parser does not know, rewritten to ones it does for the same effect.
local REWRITES = {
	{ "^Take (%d+)%% less Damage from Hits", "%1%% less Damage taken from Hits" },
	{ "^Enemies near your Banner take ", "Nearby Enemies take " },
	{ "Duration of Fire Ailments", "Ignite Duration" },
	{ "^Hits against Enemies within [%d%.]+ metres have ", "" },
	{ "additional Attack Physical Damage$", "additional Physical Damage with Attacks" },
	{ "^Returning Projectiles ", "Projectiles " },
	{ " from Supported Skills", "" },
	{ "^Marked Enemy grants (%d+)%% increased Flask Charges to you$", "%1%% increased Flask Charges gained" },
	{ "^Enemies within [%d%.]+ metres grant (%d+)%% increased Flask Charges$", "%1%% increased Flask Charges gained" },
	{ "^Enemy Monsters within [%d%.]+ metres have ", "Nearby Enemy Monsters have " },
	{ "^Arrows Fork$", "Projectiles from Attacks Fork" },
	{ "^Flasks gain (%d+) Charges when you hit .-, no more than once per second$", "Flasks gain %1 Charges every 1 seconds" },
	{ "^Life Flasks gain a Charge when you hit .-, no more than once each second$", "Life Flasks gain 1 Charge every 1 seconds" },
	{ "^Defend with (%d+)%% of Armour", "100%% chance to Defend with %1%% of Armour" },
	{ " from other Enemies near your Marked Enemy$", "" },
	{ " from Hits by Animals$", " from Hits" },
	{ " from Ghosts$", "" },
	{ " from Skeletons$", "" },
	{ ", up to a maximum of (%d+)%%$", ", up to %1%%" },
	{ "^Projectiles which have collided with the wall deal (%d+)%% less Damage$", "%1%% less Projectile Damage" },
	{ "^(%d+)%% of Life Recovery from Flasks is applied to Allies .- instead of You$", "%1%% less Life Recovery from Flasks" },
	{ "^.-Raised Zombies' Slam Attack has (%d+)%% increased Cooldown Recovery Rate$",
		"Minions have %1%% increased Cooldown Recovery Rate" },
	{ "^Ignore Stuns while Casting$", "100%% chance to Avoid being Stunned while Casting" },
	{ " with this Weapon$", "" },
	{ "^Take (%d+)%% less Damage over Time if .+$", "%1%% less Damage over Time taken" },
	{ "^Adds (%d+) to (%d+) (%a+) Damage to Retaliation Skills$", "Retaliation Skills deal %1 to %2 Added %3 Damage" },
}

local function aliveRamp(verb)
	return function(perSecond, most)
		return string.format("Minions %s %d%% increased Damage", verb, most),
			string.format("%d%% per second alive reaches the %d%% maximum after %g seconds; PoB has no time-alive count, so "
				.. "this is the value for minions alive that long (persistent minions soon after you summon them); minions "
				.. "that cannot be damaged do not get it", perSecond, most, most / perSecond)
	end
end

-- Lines whose effect needs arithmetic before PoB can carry it: a pattern and a function of its captures returning the
-- custom mod and how it was derived.
local FORMULAS = {
	{ "^Damageable Minions deal (%d+)%% increased Damage for each second they have been alive, up to a maximum of "
		.. "(%d+)%%$", aliveRamp("deal") },
	{ "^Damageable Minions take (%d+)%% increased Damage for each second they have been alive, up to a maximum of "
		.. "(%d+)%%$", aliveRamp("take") },
	{ "^(%d+)%% increased Effect of Cruelty", function(inc)
		local cruelty = 40 * (1 + inc / 100)
		local more = ((100 + cruelty) / 140 - 1) * 100
		return string.format("%d%% more Damage over Time", math.floor(more + 0.5)),
			string.format("PoB fixes Cruelty at 40%% more Damage over Time and ignores increased Cruelty effect; %d%% increased "
				.. "effect makes it %g%%, which is %.1f%% more than PoB's value (100+%g)/140; apply it only while the main "
				.. "skill is supported by Cruelty", inc, cruelty, more, cruelty)
	end },
	{ "^(%d+)%% chance to take (%d+)%% less Area Damage from Hits$", function(chance, less)
		local average = chance * less / 100
		return string.format("%d%% less Damage taken from Hits", math.floor(average + 0.5)),
			string.format("averaged: %d%% chance x %d%% less = %g%% less; PoB has no separate area-hit damage, so this "
				.. "applies to every hit; scale it by the share of area hits you expect", chance, less, average)
	end },
	{ "^(%d+)%% chance for Elemental Resistances to count as being (%d+)%% against Enemy Hits$", function(chance, resist)
		local less = chance * (resist - 75) / 25
		return string.format("%d%% less Elemental Damage taken from Hits", math.floor(less + 0.5)),
			string.format("averaged at 75%% resistances: a hit meeting %d%% instead of 75%% deals %d%% instead of 25%%, so "
				.. "%d%% chance x (25-%d)/25 = %g%% less; recompute with your own resistances", resist, 100 - resist, chance,
				100 - resist, less)
	end },
	{ "^(%d+)%% of Damage from Hits is taken from Marked Target's Life before you$", function(share)
		return string.format("%d%% less Damage taken from Hits", share),
			string.format("the Marked enemy's Life takes %d%% of each hit, so you take %d%% of it while that enemy lives",
				share, 100 - share)
	end },
	{ "^%+?(%d+)%% more Damage with Hits and Ailments for each stage$", function(perStage)
		return string.format("%d%% more Damage with Hits and Ailments", perStage),
			string.format("per stage, and PoB has no stage count for this skill: with N stages released use (%d x N)%% more "
				.. "Damage with Hits and Ailments (one final multiplier, not N separate ones)", perStage)
	end },
	{ "^Supported Skills deal (%d+)%% more Damage for each prior Mine in Detonation Sequence$", function(perMine)
		return string.format("%d%% more Damage", perMine),
			string.format("per prior mine: in a sequence of n mines the average mine has (n-1)/2 mines before it, so use "
				.. "(%d x (n-1)/2)%% more Damage, e.g. %d%% for 5 mines", perMine, perMine * 2)
	end },
	{ "^(%d+)%% increased Attack and Movement Speed", function(speed)
		return string.format("%d%% increased Attack Speed", speed),
			string.format("PoB reads only the Movement Speed half of 'Attack and Movement Speed'; this is the Attack Speed "
				.. "half, so also add '%d%% increased Movement Speed' if movement matters, and apply both only while the line's "
				.. "condition holds", speed)
	end },
	{ "^With (%d+) Corrupted Items Equipped: (%d+)%% of Chaos Damage taken does not bypass Energy Shield, and (%d+)%% of "
		.. "Physical Damage taken bypasses Energy Shield$", function(items, chaos, physical)
		return string.format("%d%% of Chaos Damage taken does not bypass Energy Shield", chaos),
			string.format("needs %d Corrupted Items equipped; PoB has no modifier for Physical Damage bypassing Energy Shield, "
				.. "so the other half is missing: %d%% of each physical hit goes to Life directly", items, physical)
	end },
	{ "^(%d+)%% chance to Defend with (%d+)%% of Armour per (%d+)%% missing Energy Shield$", function(chance, armour, step)
		return string.format("%d%% chance to Defend with %d%% of Armour", chance, armour),
			string.format("per %d%% missing Energy Shield: at m%% missing use (%d x m/%d)%% chance to Defend with %d%% of "
				.. "Armour (0 at full Energy Shield)", step, chance, step, armour)
	end },
}

local function formula(line)
	local text = line:gsub("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)", "%2")
	for _, entry in ipairs(FORMULAS) do
		local captures = { text:match(entry[1]) }
		if captures[1] then
			for i, value in ipairs(captures) do
				captures[i] = tonumber(value)
			end
			return entry[2](unpack(captures))
		end
	end
end

--- For a line scaled by a count PoB does not track ("per Stage", "for each Map Item Modifier"), the modifier for one
--- unit and how to scale it.
local function perUnit(line)
	local text = line:gsub("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)", "%2")
	for _, joiner in ipairs({ " per ", " for each " }) do
		local at = text:find(joiner, 1, true)
		if at then
			local head, unit = text:sub(1, at - 1), text:sub(at + #joiner)
			if not unit:find("[Ss]econd") and fullyParsed(head) then
				return head, string.format("applies once per %s, which PoB does not count: multiply the value by that count "
					.. "(a 'more' or 'less' value becomes one modifier with the multiplied percentage)", unit)
			end
		end
	end
end

--- A custom mod PoB parses for the line: the line itself (gem stats PoB leaves unmapped), a rewording, or either without
--- its condition; the longest wins.
local function conditionFree(line)
	local best
	local function try(text)
		text = U.clean(text):gsub("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)", "%2"):gsub("^%l", string.upper)
		if text ~= "" and fullyParsed(text) and (not best or #text > #best) then
			best = text
		end
	end
	local variants = { line }
	for _, rewrite in ipairs(REWRITES) do
		local text, count = line:gsub(rewrite[1], rewrite[2])
		if count > 0 then
			table.insert(variants, text)
		end
	end
	for _, variant in ipairs(variants) do
		try(variant)
		for _, lead in ipairs(LEADING) do
			local stripped = variant:gsub(lead, "")
			try(stripped)
			for _, trail in ipairs(TRAILING) do
				try((stripped:gsub(trail, "")))
			end
		end
		for _, trail in ipairs(TRAILING) do
			try((variant:gsub(trail, "")))
		end
	end
	return best
end

-- WHY: PoB keeps some wrapped modifiers as two lines; a half ending in one of these words goes on in the next line.
local DANGLING = { ["of"] = true, ["per"] = true, ["for"] = true, ["to"] = true, ["with"] = true, ["deal"] = true,
	["deals"] = true, ["the"] = true, ["a"] = true, ["an"] = true, ["their"] = true, ["and"] = true, ["by"] = true,
	["from"] = true, ["Splash"] = true, ["Energy"] = true, ["Upfront"] = true, ["Raised"] = true }

local function wraps(first, second)
	return second:find("^%l") or DANGLING[first:match("(%S+)$") or ""]
end

-- WHY: these reasons mean PoB cannot use the line at all, so config options that merely share its words are noise.
local DEFINITIVE = { ["not simulated"] = true, ["non-combat"] = true, ["restriction"] = true,
	["applied elsewhere"] = true }

--- Suggestions for modelling an ignored line: config options naming the same mechanic and a condition-free custom mod,
--- or why PoB's calculations leave it out. context (a gem name) also counts as words of the line; previous and following
--- are the neighbouring lines, joined to it when the modifier wraps across them.
function U.modelHints(line, context, previous, following)
	if line:find("\n") then
		return nil
	end
	local hints = {}
	local whole = line
	if previous and wraps(previous, line) then
		whole = previous .. " " .. whole
	end
	if following and wraps(line, following) then
		whole = whole .. " " .. following
	end
	if whole ~= line then
		hints.partOf = whole
		line = whole
	end
	local known = U.noEffectLine(line)
	local outside = not known and U.outsideCalc(line)
	if outside and DEFINITIVE[outside.category] then
		hints.outsideCalc = outside
		return hints
	end
	local options = U.configMatches(line, context)
	if #options > 0 then
		hints.config = options
	end
	local derived, derivation = formula(line)
	local customMod = known and known.customMod or derived or conditionFree(line)
	if not customMod and not known and not outside then
		customMod, derivation = perUnit(line)
	end
	if customMod then
		hints.customMod = customMod
	end
	hints.derivation = not known and derivation or nil
	hints.noEffect = known and known.reason or nil
	hints.outsideCalc = not hints.config and not hints.customMod and outside or nil
	return next(hints) and hints or nil
end

return M
