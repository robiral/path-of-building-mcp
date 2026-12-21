-- Uniques: find one in PoB's database and equip it with a variant, timeless seed, Foulborn mutations, a vestigial
-- implicit, anoint, sockets and corruption implicits.
local U = POBMCP.util
local M = {}

local function findUnique(name)
	local wanted, bases, matches = U.lower(name), {}, {}
	for _, entry in ipairs(U.uniques()) do
		if U.lower(entry.name) == wanted then
			return entry.item
		elseif U.lower(entry.item.title) == wanted then
			table.insert(bases, entry.name)
		elseif U.matches(entry.name, name) then
			table.insert(matches, entry)
		end
	end
	if #bases > 0 then
		U.fail("'%s' comes on %d bases; pass the name as one of: %s", name, #bases, table.concat(bases, " | "))
	end
	if #matches == 1 then
		return matches[1].item
	end
	for i, entry in ipairs(matches) do
		matches[i] = entry.name
	end
	for baseName in pairs(U.build().data.itemBases) do
		if U.lower(baseName) == U.lower(name) then
			U.fail("'%s' is an item base, not a unique. Use equip_item with text 'Rarity: Normal\n%s' (or Magic/Rare with mod lines).", baseName, baseName)
		end
	end
	U.fail("Unique '%s' not found%s", name, #matches > 0 and (". Did you mean: " .. table.concat(U.limit(matches, 10), ", ")) or "")
end

local function selectVariant(item, wanted)
	local index = tonumber(wanted)
	if not index then
		for i, label in ipairs(item.variantList or {}) do
			if U.matches(label, wanted) then
				index = i
				break
			end
		end
	end
	if not index or not (item.variantList or {})[index] then
		U.fail("Unknown variant '%s'. Variants: %s", tostring(wanted), table.concat(item.variantList or {}, " | "))
	end
	item.variant = index
	item:BuildAndParseRaw()
end

--- Applies the authoring options equip_unique and modify_item share; returns what each one changed.
function U.applyItemOptions(item, args)
	local applied = {}
	if args.seed then
		applied.seed = U.applySeed(item, args.seed)
	end
	if args.foulborn then
		applied.foulborn = U.applyFoulborn(item, args.foulborn)
	end
	if args.vestigial then
		applied.vestigial = U.applyVestigial(item, args.vestigial)
	end
	if args.anoint then
		applied.anoint = U.applyAnoint(item, args.anoint)
	end
	if args.sockets then
		U.applySockets(item, args.sockets)
		applied.sockets = args.sockets
	end
	if args.eldritch then
		applied.eldritch = U.applyEldritch(item, args.eldritch, tonumber(args.roll) or 0.5)
	end
	if args.corruptedImplicits then
		applied.corruptedImplicits = U.applyCorruptedImplicits(item, args.corruptedImplicits, tonumber(args.roll) or 0.5)
	end
	return next(applied) and applied or nil
end

function M.items_equip_unique(args)
	return U.mutate("equip unique", function()
		local template = findUnique(args.name or "")
		local item = U.makeItem(template.raw)
		local variant = args.variant or args.conqueror
		if args.variant and args.conqueror and args.variant ~= args.conqueror then
			U.fail("Pass variant or conqueror, not both")
		end
		if variant then
			selectVariant(item, variant)
		end
		if args.text then
			item = U.makeItem(item:BuildRaw() .. "\n" .. args.text)
		end
		local applied = U.applyItemOptions(item, args)
		local slot, previous, socket = U.equipItem(item, args.slot)
		return { equipped = U.itemSummary(item, true), slot = slot.slotName, replaced = previous and U.clean(previous.name) or nil,
			applied = applied, autoSocket = socket }
	end)
end

U.findUnique = findUnique

return M
