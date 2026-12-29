-- Game data lookups: uniques, item bases, rollable/crafted/essence mods, enchantments, anoints and build sites.
local U = POBMCP.util
local M = {}

local function modText(mod)
	local lines = {}
	for _, line in ipairs(mod) do
		table.insert(lines, U.clean(line))
	end
	return table.concat(lines, " / ")
end

function M.data_search_uniques(args)
	local results = {}
	for _, unique in ipairs(U.uniques()) do
		local item = unique.item
		local hay = item.title .. " " .. (item.baseName or "") .. " " .. (item.type or "")
		if args.searchMods then
			hay = hay .. " " .. (item.raw or "")
		end
		if U.matches(hay, args.query) and (not args.type or U.lower(item.type) == U.lower(args.type)) then
			local entry = { name = unique.name, base = item.baseName, type = item.type }
			if args.detail then
				entry.levelRequirement = item.requirements and item.requirements.level or nil
				entry.variants = item.variantList
				entry.text = U.splitLines(item.raw)
			end
			table.insert(results, entry)
		end
	end
	local limited, truncated = U.limit(results, args.limit or 30)
	return { count = #results, truncated = truncated, uniques = limited }
end

local function baseEntry(name, base, detail)
	local entry = { name = name, type = base.type, subType = base.subType, levelRequirement = base.req and base.req.level or 1 }
	if detail then
		entry.implicit = base.implicit and U.splitLines(base.implicit) or nil
		entry.requirements = base.req
		entry.armour = base.armour
		entry.weapon = base.weapon
		entry.flask = base.flask
		entry.tags = U.sortedKeys(base.tags or {})
		entry.socketLimit = base.socketLimit
	end
	return entry
end

function M.data_search_bases(args)
	local results = {}
	for _, name in ipairs(U.sortedKeys(data.itemBases)) do
		local base = data.itemBases[name]
		local hay = name .. " " .. (base.type or "") .. " " .. (base.subType or "") .. " " .. (base.implicit or "")
		if not base.hidden and U.matches(hay, args.query) and (not args.type or U.lower(base.type) == U.lower(args.type)) then
			table.insert(results, baseEntry(name, base, args.detail))
		end
	end
	table.sort(results, function(a, b)
		if (a.levelRequirement or 0) ~= (b.levelRequirement or 0) then
			return (a.levelRequirement or 0) > (b.levelRequirement or 0)
		end
		return a.name < b.name
	end)
	local limited, truncated = U.limit(results, args.limit or 30)
	return { count = #results, truncated = truncated, bases = limited }
end

function U.sampleItem(baseName, influences)
	local base = data.itemBases[baseName]
	if not base then
		for name, candidate in pairs(data.itemBases) do
			if U.lower(name) == U.lower(baseName) then
				baseName, base = name, candidate
			end
		end
	end
	if not base then
		U.fail("Unknown item base '%s'. Use search_bases.", tostring(baseName))
	end
	local item = new("Item"):Item("Rarity: Rare\nSample\n" .. baseName)
	for _, influence in ipairs(influences or {}) do
		local found = false
		for _, info in ipairs(itemLib.influenceInfo.all) do
			if U.lower(info.display) == U.lower(influence) or U.lower(info.key) == U.lower(influence) then
				item[info.key] = true
				found = true
			end
		end
		if not found then
			U.fail("Unknown influence '%s'", tostring(influence))
		end
	end
	return item, base
end

-- Mods that can roll or be crafted on a given base, with tiers, levels and spawn weights.
function M.data_search_mods(args)
	if not args.base then
		U.fail("Provide 'base' (an item base name such as 'Vaal Regalia' or 'Two-Stone Ring')")
	end
	local item, base = U.sampleItem(args.base, args.influences)
	local cluster = item.clusterJewel and U.clusterSetup(item, args)
	local tags = U.clusterTags(item)
	local source = args.source or "natural"
	local results = {}
	local function consider(id, mod, kind, extra)
		local text = modText(mod)
		if U.matches(text .. " " .. (mod.affix or "") .. " " .. (mod.group or ""), args.query)
			and (not args.affixType or U.lower(mod.type) == U.lower(args.affixType)) then
			local entry = {
				id = id, text = text, affixType = mod.type, affix = mod.affix, group = mod.group,
				level = mod.level, source = kind, tags = mod.modTags,
			}
			for k, v in pairs(extra or {}) do
				entry[k] = v
			end
			table.insert(results, entry)
		end
	end
	if source == "natural" then
		for id, mod in pairs(item.affixes or {}) do
			if mod.type == "Prefix" or mod.type == "Suffix" then
				local weight = item:GetModSpawnWeight(mod, tags)
				if weight > 0 then
					consider(id, mod, "natural", { weight = weight })
				end
			end
		end
	elseif source == "crafted" then
		for id, mod in pairs(data.masterMods) do
			if mod.types and mod.types[base.type] then
				consider(id, mod, "crafted")
			end
		end
	elseif source == "essence" then
		for _, essence in pairs(data.essences) do
			local modId = essence.mods and essence.mods[base.type]
			local mod = modId and data.itemMods.Item[modId]
			if mod then
				consider(modId, mod, "essence", { essence = essence.name, essenceTier = essence.tier })
			end
		end
	elseif source == "veiled" then
		for id, mod in pairs(data.veiledMods) do
			if item:GetModSpawnWeight(mod) > 0 then
				consider(id, mod, "veiled")
			end
		end
	else
		U.fail("source must be natural, crafted, essence or veiled")
	end
	table.sort(results, function(a, b)
		if a.affixType ~= b.affixType then
			return tostring(a.affixType) < tostring(b.affixType)
		end
		if a.group ~= b.group then
			return tostring(a.group) < tostring(b.group)
		end
		return (a.level or 0) > (b.level or 0)
	end)
	local each = (base.type == "Jewel" or base.type == "Graft") and 2 or 3
	local limited, truncated = U.limit(results, args.limit or 60)
	return {
		base = base and args.base, itemType = base.type, cluster = cluster, source = source, count = #results, truncated = truncated,
		mods = limited,
		note = "Item text uses the mod text with a rolled value inside each (min-max) range. Prefix/suffix limit is " .. each .. " each on rares.",
	}
end

function M.data_search_enchantments(args)
	local slot = args.slot or "Helmet"
	local list = data.enchantments[slot]
	if not list then
		U.fail("No enchantments for '%s'. Slots: %s", tostring(slot), table.concat(U.sortedKeys(data.enchantments), ", "))
	end
	local results = {}
	for _, key in ipairs(U.sortedKeys(list)) do
		local value = list[key]
		if type(value) == "table" then
			for _, tier in ipairs(U.sortedKeys(value)) do
				for _, line in ipairs(type(value[tier]) == "table" and value[tier] or {}) do
					local text = type(line) == "table" and table.concat(line, " / ") or tostring(line)
					if U.matches(key .. " " .. text, args.query) then
						table.insert(results, { group = key, tier = tier, text = U.clean(text) })
					end
				end
			end
		end
	end
	local limited, truncated = U.limit(results, args.limit or 40)
	return { slot = slot, count = #results, truncated = truncated, enchantments = limited }
end

-- Notables that can be anointed onto an amulet with Blight oils.
function M.data_search_anoints(args)
	local results = {}
	for _, node in pairs(U.build().spec.tree.nodes) do
		if node.recipe and node.type == "Notable" then
			local stats = {}
			for _, line in ipairs(node.sd or {}) do
				table.insert(stats, U.clean(line))
			end
			if U.matches(node.dn .. " " .. table.concat(stats, " "), args.query) then
				table.insert(results, {
					name = node.dn, id = node.id, oils = node.recipe, stats = stats,
					amuletText = "Allocates " .. node.dn,
				})
			end
		end
	end
	table.sort(results, function(a, b) return a.name < b.name end)
	local limited, truncated = U.limit(results, args.limit or 30)
	return { count = #results, truncated = truncated, anoints = limited }
end

function M.data_build_sites()
	local out = {}
	for _, site in ipairs(buildSites.websiteList) do
		local example = site.linkURL and ("https://" .. site.linkURL:gsub("%%1", "<id>")):gsub("%%(%p)", "%1") or nil
		table.insert(out, { label = site.label, id = site.id, example = example, protocol = "pob://" .. site.id:lower() .. "/<id>" })
	end
	return { sites = out }
end

-- Maps a build-sharing URL to the raw-code download URL using PoB's own site table.
function M.data_resolve_build_url(args)
	local url = U.clean(args.url or "")
	url = buildSites.ParseImportLinkFromURI(url) or url
	url = url:gsub("^http://", "https://")
	if not url:match("^https://") then
		url = "https://" .. url
	end
	for _, site in ipairs(buildSites.websiteList) do
		if url:match(site.matchURL) and url:match(site.regexURL) then
			local download = url:gsub(site.regexURL, site.downloadURL)
			if not download:match("^https://") then
				download = "https://" .. download:gsub("^%a+://", "")
			end
			return { site = site.label, downloadUrl = download }
		end
	end
	U.fail("Unsupported build URL. Supported sites: Maxroll, pob.codes, pobb.in, poe.ninja, pastebin.com, rentry.co, poedb.tw (or pob://<site>/<id> links)")
end

return M
