-- Items: equip from text or unique name, inspect, list, remove, toggle flasks.
local U = POBMCP.util
local M = {}

local function itemsTab()
	return U.build().itemsTab
end

-- WHY: PoB parses a timeless jewel's conquest line to no modifiers on purpose; the jewel's seed line rewrites the
-- passives in its radius instead.
local CONQUEST = "^Passives [%a ]+ are Conquered by "

local function modLines(item, list, tag)
	local out = {}
	for _, modLine in ipairs(list or {}) do
		if item:CheckModLineVariant(modLine) then
			local formatted = itemLib.formatModLine(modLine)
			local line = formatted and U.clean(formatted)
			if line and line ~= "" then
				local flags = {}
				if tag then table.insert(flags, tag) end
				if modLine.crafted and tag ~= "enchant" then table.insert(flags, "crafted") end
				if modLine.fractured then table.insert(flags, "fractured") end
				if modLine.disabled then table.insert(flags, "disabled") end
				if #flags > 0 then
					line = line .. " (" .. table.concat(flags, ", ") .. ")"
				end
				if modLine.extra then
					line = line .. " [NOT SUPPORTED BY POB: '" .. U.clean(modLine.extra) .. "']"
				elseif modLine.modList and #modLine.modList == 0 and line:find(CONQUEST) then
					line = line .. " [applied to the passives in radius: tree_node shows conqueredBy and their new stats]"
				elseif modLine.modList and #modLine.modList == 0 then
					line = line .. " [no calculation effect]"
				end
				table.insert(out, line)
			end
		end
	end
	return out
end

function U.itemSummary(item, detail)
	if not item then
		return nil
	end
	local entry = {
		id = item.id,
		name = U.clean(item.name),
		rarity = item.rarity,
		base = item.baseName,
		type = item.type,
	}
	if detail then
		entry.quality = item.quality
		entry.itemLevel = item.itemLevel
		entry.levelRequirement = item.requirements and item.requirements.level or nil
		entry.corrupted = item.corrupted or nil
		entry.influences = {}
		for _, inf in ipairs(itemLib.influenceInfo.all) do
			if item[inf.key] then
				table.insert(entry.influences, inf.display)
			end
		end
		if item.sockets and #item.sockets > 0 then
			local parts = {}
			for i, socket in ipairs(item.sockets) do
				parts[#parts + 1] = socket.color .. ((item.sockets[i + 1] and item.sockets[i + 1].group == socket.group) and "-" or " ")
			end
			entry.sockets = U.clean(table.concat(parts))
		end
		entry.enchants = modLines(item, item.enchantModLines, "enchant")
		entry.implicits = modLines(item, item.implicitModLines)
		entry.explicits = modLines(item, item.explicitModLines)
		if item.scourgeModLines and #item.scourgeModLines > 0 then
			entry.scourge = modLines(item, item.scourgeModLines)
		end
		if item.crucibleModLines and #item.crucibleModLines > 0 then
			entry.crucible = modLines(item, item.crucibleModLines)
		end
		if item.armourData then
			entry.defences = {}
			for _, key in ipairs({ "Armour", "Evasion", "EnergyShield", "Ward", "BlockChance" }) do
				if item.armourData[key] and item.armourData[key] > 0 then
					entry.defences[key] = item.armourData[key]
				end
			end
		end
		local weapon = item.weaponData and item.weaponData[1]
		if weapon then
			entry.weapon = {
				physicalDps = U.round(weapon.PhysicalDPS, 1),
				elementalDps = U.round(weapon.ElementalDPS, 1),
				chaosDps = U.round(weapon.ChaosDPS, 1),
				totalDps = U.round(weapon.TotalDPS, 1),
				attackRate = U.round(weapon.AttackRate, 2),
				critChance = U.round(weapon.CritChance, 2),
				range = weapon.range,
			}
		end
		if item.variantList and #item.variantList > 1 then
			entry.variants = item.variantList
			entry.selectedVariant = item.variant
		end
		entry.raw = U.clean(item:BuildRaw())
	end
	return entry
end

--- Whether PoB shows a slot: an allocated socket, or a slot its tree version, weapon set or parent item enables.
function U.slotShown(slot)
	return (slot.nodeId and U.build().spec.allocNodes[slot.nodeId] ~= nil) or (not slot.nodeId and slot:GetProperty("shown")) and true or false
end

local WICKERMAN = { Head = true, Body = true, Arm = true, Leg = true }

local function hiddenReason(slot)
	local version = U.build().spec.treeVersion
	local display = (treeVersions[version] or {}).display or tostring(version)
	if slot.slotName:match("^Graft") then
		return string.format("Graft slots exist only on the 3.27 passive tree (this build uses %s)", display)
	elseif WICKERMAN[slot.slotName] then
		return string.format("Wickerman slots (Head, Body, Arm, Leg) exist only on the 3.30 passive tree (this build uses %s)", display)
	elseif slot.slotName == "Ring 3" then
		return "Ring 3 needs a modifier that grants an additional Ring slot"
	elseif slot.parentSlot then
		return string.format("the item in '%s' has fewer Abyssal sockets", slot.parentSlot.slotName)
	end
	return "Path of Building hides it for this build"
end

-- WHY: swap weapon slots are hidden while the other weapon set is active, yet equipping them on request is valid.
local function requireShown(slot)
	if slot.nodeId or U.slotShown(slot) or (slot.weaponSet and not slot.inactive) then
		return slot
	end
	U.fail("Slot '%s' is not available: %s.", slot.slotName, hiddenReason(slot))
end

local function slotFor(name)
	local slots = itemsTab().slots
	if slots[name] then
		return slots[name]
	end
	local lname = U.lower(name)
	for slotName, slot in pairs(slots) do
		if U.lower(slotName) == lname or U.lower(slot.label) == lname then
			return slot
		end
	end
	local ok, node = pcall(U.findNode, name, true)
	if ok and node and itemsTab().sockets[node.id] then
		return itemsTab().sockets[node.id]
	end
	U.fail("Unknown item slot '%s'. Use list_items to see slot names (e.g. 'Body Armour', 'Ring 2', 'Flask 3', 'Jewel 26725').", tostring(name))
end

local function slotHint(item)
	if item.clusterJewel or (item.base and item.base.subType == "Blightcore") then
		return "It only fits an outer (Large Jewel Socket) socket: allocate one, then pass its slot."
	elseif item.type == "Jewel" then
		return "Allocate a jewel socket first (search_passives 'Jewel Socket'), then pass its slot."
	end
	local tab = itemsTab()
	local mainHand = tab.items[tab.activeItemSet["Weapon 1"].selItemId or 0]
	local mainType = mainHand and mainHand.base.type or "nothing"
	if item.type == "Quiver" then
		return "Quivers need a bow in Weapon 1 (currently " .. mainType .. ")."
	end
	return "Weapon 2 needs an empty or one-handed Weapon 1 (currently " .. mainType .. "); a bow only takes a quiver."
end

local function pickSlot(item, requested)
	local tab = itemsTab()
	if requested then
		local slot = requireShown(slotFor(requested))
		if not tab:IsItemValidForSlot(item, slot.slotName) then
			U.fail("%s (%s) cannot be equipped in '%s'. %s", U.clean(item.name), item.type, slot.slotName, slotHint(item))
		end
		return slot
	end
	local fallback
	for _, slot in ipairs(tab.orderedSlots) do
		if U.slotShown(slot) and tab:IsItemValidForSlot(item, slot.slotName) then
			if slot.selItemId == 0 then
				return slot
			end
			fallback = fallback or slot
		end
	end
	if not fallback then
		U.fail("No valid slot for %s (%s). %s", U.clean(item.name), tostring(item.type), slotHint(item))
	end
	return fallback
end

--- Allocates the cheapest path to a free jewel socket that fits the item and returns its slot name and cost.
local function autoSocket(item)
	local tab, spec, best = itemsTab(), U.build().spec, nil
	for nodeId, slot in pairs(tab.sockets) do
		local node, held = spec.nodes[nodeId], tab.items[spec.jewels[nodeId] or 0]
		local path = node and not node.alloc and U.allocationPath(node)
		local cost = node and (node.alloc and 0 or path and #path)
		if cost and not held and tab:IsItemValidForSlot(item, slot.slotName)
			and (not best or cost < best.cost or (cost == best.cost and nodeId < best.node.id)) then
			best = { node = node, cost = cost, slot = slot }
		end
	end
	if not best then
		U.fail("No free jewel socket fits %s (%s); allocate one or free one first.", U.clean(item.name), item.baseName)
	end
	if not best.node.alloc then
		spec:AllocNode(best.node)
		tab:UpdateSockets()
	end
	return best.slot.slotName, { socketNode = best.node.id, pointsSpent = best.cost }
end

local function equip(item, slotName)
	local tab, socket = itemsTab(), nil
	if U.lower(slotName) == "auto-socket" then
		slotName, socket = autoSocket(item)
	end
	local slot = pickSlot(item, slotName)
	local previous = slot.selItemId ~= 0 and tab.items[slot.selItemId] or nil
	tab:AddItem(item, true)
	slot:SetSelItemId(item.id)
	tab:PopulateSlots()
	tab:AddUndoState()
	if item.clusterJewel or (previous and previous.clusterJewel) or item.baseName == "Timeless Jewel" then
		U.build().spec:BuildClusterJewelGraphs()
	end
	return slot, previous, socket
end

local function makeItem(text)
	local item = new("Item"):Item(text)
	if not item.base then
		U.fail("Path of Building did not recognise the item base. First lines must be 'Rarity: X', the item name, then the base type (e.g. 'Vaal Regalia').")
	end
	return item
end

function M.items_equip(args)
	return U.mutate("equip item", function()
		local item = makeItem((args.text or ""):gsub("\r\n", "\n"))
		local slot, previous, socket = equip(item, args.slot)
		return { equipped = U.itemSummary(item, true), slot = slot.slotName, replaced = previous and U.clean(previous.name) or nil,
			craftCheck = U.craftCheck(item), autoSocket = socket }
	end)
end

function M.items_list(args)
	local tab = itemsTab()
	local equipped, used = {}, {}
	for _, slot in ipairs(tab.orderedSlots) do
		local item = slot.selItemId ~= 0 and tab.items[slot.selItemId] or nil
		local shown = U.slotShown(slot)
		local side = args.includeSide and (slot.weaponSet or slot.slotName:match("^Graft")) and not slot.inactive
		if (shown or side) and (item or args.includeEmpty) then
			local entry = { slot = slot.slotName, item = item and U.itemSummary(item, args.detail) or nil }
			if not shown then entry.shown = false end
			if item and (item.type == "Flask" or item.type == "Tincture") then
				entry.active = tab.activeItemSet[slot.slotName] and tab.activeItemSet[slot.slotName].active or false
			end
			if slot.nodeId then
				entry.socketNode = slot.nodeId
			end
			table.insert(equipped, entry)
		end
		if item then
			used[item.id] = true
		end
	end
	local unequipped = {}
	for _, id in ipairs(tab.itemOrderList) do
		if not used[id] and tab.items[id] then
			table.insert(unequipped, U.itemSummary(tab.items[id]))
		end
	end
	return { equipped = equipped, unequipped = unequipped }
end

local function resolveItem(args)
	local tab = itemsTab()
	if args.id then
		local item = tab.items[tonumber(args.id)]
		if not item then
			U.fail("No item with id %s", tostring(args.id))
		end
		return item
	end
	local slot = slotFor(args.slot or "")
	local item = slot.selItemId ~= 0 and tab.items[slot.selItemId] or nil
	if not item then
		U.fail("Nothing equipped in '%s'", slot.slotName)
	end
	return item, slot
end

function M.items_get(args)
	local item, slot = resolveItem(args)
	local out = U.itemSummary(item, true)
	out.slot = slot and slot.slotName or nil
	out.craftCheck = U.craftCheck(item)
	return out
end

function M.items_remove(args)
	return U.mutate("remove item", function()
		local tab = itemsTab()
		local item, slot = resolveItem(args)
		local users = not args.keepInInventory and U.otherItemUsers(item.id) or {}
		if args.keepInInventory or users[1] then
			for _, held in pairs(slot and { slot } or tab.slots) do
				if held.selItemId == item.id then
					held:SetSelItemId(0)
				end
			end
			tab:PopulateSlots()
		else
			tab:DeleteItem(item)
		end
		return { removed = U.clean(item.name), slot = slot and slot.slotName or nil, keptForOtherLoadouts = users[1] and true or nil,
			usedBy = users[1] and users or nil }
	end)
end

function M.items_set_active(args)
	return U.mutate("toggle flask", function()
		local tab = itemsTab()
		local slot = slotFor(args.slot or "")
		local state = tab.activeItemSet[slot.slotName]
		if not state then
			U.fail("Slot '%s' has no active toggle", slot.slotName)
		end
		state.active = args.active ~= false
		slot.active = state.active
		if slot.controls and slot.controls.activate then
			slot.controls.activate.state = state.active
		end
		return { slot = slot.slotName, active = state.active }
	end)
end

function M.items_slots()
	local tab = itemsTab()
	local out = {}
	for _, slot in ipairs(tab.orderedSlots) do
		if U.slotShown(slot) then
			table.insert(out, slot.slotName)
		end
	end
	return { slots = out }
end

function U.setSlotShown(slot, itemSet, spec)
	if slot.parentSlot then
		local parent = itemSet[slot.parentSlot.slotName]
		local item = parent and itemsTab().items[parent.selItemId]
		if not item or (item.abyssalSocketCount or 0) < (tonumber(slot.slotName:match("(%d+)$")) or math.huge) then return false end
	end
	if slot.weaponSet then return slot.weaponSet == (itemSet.useSecondWeaponSet and 2 or 1), true end
	if slot.slotName:match("^Graft") then return (spec.treeVersion or ""):find("3_27") ~= nil, true end
	if WICKERMAN[slot.slotName] then return (spec.treeVersion or ""):find("3_30") ~= nil end
	if slot.slotName ~= "Ring 3" then return true end
	for _, node in pairs(spec.allocNodes) do
		if node.modList and node.modList:Flag(nil, "AdditionalRingSlot") then return true end
	end
	return false
end

local SOCKET_SIZES = { [0] = "small", [1] = "medium", [2] = "large", basic = true, small = true, medium = true, large = true, charm = true }

--- Jewel sockets with their size, contents and the points a path to each costs.
function M.items_jewel_sockets(args)
	local tab, spec, out = itemsTab(), U.build().spec, {}
	local wanted = args.size and U.lower(args.size)
	if wanted and SOCKET_SIZES[wanted] ~= true then
		U.fail("size must be basic, small, medium, large or charm")
	end
	for nodeId, slot in pairs(tab.sockets) do
		local node = spec.nodes[nodeId]
		local size = node and (node.charmSocket and "charm" or node.expansionJewel and SOCKET_SIZES[node.expansionJewel.size] or "basic")
		if node and (not wanted or wanted == size) and (node.alloc or args.includeUnallocated ~= false) then
			local path = not node.alloc and U.allocationPath(node)
			local jewel = tab.items[spec.jewels[nodeId] or 0]
			table.insert(out, { slot = slot.slotName, socketNode = nodeId, name = node.dn, size = size, allocated = node.alloc or false,
				pointsToAllocate = path and #path or nil, reachable = node.alloc or path ~= nil, jewel = jewel and U.clean(jewel.name) or nil })
		end
	end
	table.sort(out, function(a, b)
		local ca, cb = a.allocated and 0 or a.pointsToAllocate or 999, b.allocated and 0 or b.pointsToAllocate or 999
		return ca < cb or (ca == cb and a.socketNode < b.socketNode)
	end)
	return { count = #out, sockets = out }
end

U.equipItem, U.makeItem, U.pickSlot, U.slotFor, U.resolveItem = equip, makeItem, pickSlot, slotFor, resolveItem

return M
