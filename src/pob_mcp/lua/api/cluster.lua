-- Cluster jewels: the enchant (added small passives) and passive count that decide which notables and mods can roll,
-- written as PoB's crafting pane writes them.
local U = POBMCP.util
local M = {}

-- WHY: PoB's crafting pane leaves out the attribute enchants, which only exist on unique cluster jewels.
local UNAVAILABLE = { affliction_strength = true, affliction_dexterity = true, affliction_intelligence = true }
local SOCKETS = { Large = "2 Added Passive Skills are Jewel Sockets", Medium = "1 Added Passive Skill is a Jewel Socket" }

local function enchants(jewel, wanted)
	local found, all = {}, {}
	for id, skill in pairs(jewel.skills) do
		if not UNAVAILABLE[id] then
			all[#all + 1] = skill.name
			local exact = U.lower(skill.name) == wanted
			if exact or U.matches(skill.name .. " " .. table.concat(skill.enchant, " ") .. " " .. id, wanted) then
				found[#found + 1] = { id = id, name = skill.name, exact = exact }
			end
		end
	end
	table.sort(found, function(a, b)
		if a.exact ~= b.exact then
			return a.exact
		end
		return a.name < b.name
	end)
	table.sort(all)
	return found, all
end

-- Sets the cluster enchant and passive count on a sample cluster jewel; fails with the choices when they do not fit.
function U.clusterSetup(item, args)
	local jewel = item.clusterJewel
	local found, all = enchants(jewel, U.lower(args.cluster or ""))
	if not found[1] or (found[2] and not found[1].exact) then
		local names = {}
		for _, entry in ipairs(found[1] and found or {}) do
			names[#names + 1] = entry.name
		end
		U.fail("Pass cluster as one %s enchant: %s", item.baseName, table.concat(names[1] and names or all, ", "))
	end
	local count = math.floor(tonumber(args.passives) or jewel.minNodes)
	if count < jewel.minNodes or count > jewel.maxNodes then
		U.fail("A %s adds %d to %d passives", item.baseName, jewel.minNodes, jewel.maxNodes)
	end
	item.clusterJewelSkill, item.clusterJewelNodeCount = found[1].id, count
	return { enchant = found[1].name, passives = count }
end

-- The include-tags that let a cluster's notables and mods roll: the enchant's tag.
function U.clusterTags(item)
	local skill = item.clusterJewel and item.clusterJewel.skills[item.clusterJewelSkill or ""]
	return skill and { [skill.tag] = true } or {}
end

function U.clusterLines(item)
	local jewel, lines = item.clusterJewel, {}
	if jewel and item.clusterJewelSkill then
		lines[1] = "Adds " .. item.clusterJewelNodeCount .. " Passive Skills"
		lines[#lines + 1] = SOCKETS[jewel.size]
		for _, line in ipairs(jewel.skills[item.clusterJewelSkill].enchant) do
			lines[#lines + 1] = line
		end
	end
	return lines
end

return M
