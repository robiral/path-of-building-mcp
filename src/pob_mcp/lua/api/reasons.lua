-- Why PoB's calculations leave a line out: reason categories by wording, and parsed lines that change no number.
local U = POBMCP.util
local M = {}

local OUTSIDE = {
	{ "PoB gap", "PoB parses only the older Rigwald's Quills wording 'Projectiles Fork' and ignores 'Arrows Fork'; "
		.. "arrows are your attack projectiles, so 'Projectiles from Attacks Fork' carries it",
		{ "^Arrows Fork$" } },
	{ "PoB gap", "PoB knows this radius jewel line (Hazardous Research before 3.17) only as 'With at least 40 "
		.. "Intelligence in Radius, Spark fires 2 additional Projectiles'; equip the jewel with that wording (equip_item) "
		.. "so PoB adds the projectiles",
		{ "^With at least 40 Intelligence in Radius, 2 additional Spark Projectiles$" } },
	{ "non-combat", "changes experience, loot, fishing or looks, not combat stats",
		{ "[Ee]xperience", "Footprints$", "Character Size", "^Glows", "[Ff]ish", "Rarity of Items", "Quantity of Items", "Shrine",
			"Dropped", "drop an additional", "^Found %a+ Items", "Monster Category", "increased Stealth", "Runesmith", "Enchanted by",
			"Uncorrupted Support Gems", "Worm Bait$", " Lure$", "^Light Radius", "open Chests", "steal a Modifier" } },
	{ "not simulated", "PoB puts hexes on you only from Configuration (its 'Cursed with' options), so a line deciding which "
		.. "hexes are on you changes none of its numbers until you set them (in scope 'build', model.estimate gives those "
		.. "config values from the build's curse skills)",
		{ "^Hex Reflection$", "^Curse Auras from Socketed Skills also affect you$",
			"^Hexes applied by Socketed Curse Skills are Reflected back to you$" } },
	{ "not simulated", "PoB has no Spectral Totem state (a totem that survives being killed for a few seconds); it "
		.. "calculates each totem as alive, so lines about Spectral Totems change none of its numbers",
		{ "Spectral Totem" } },
	{ "not simulated", "PoB does not calculate reflected damage, so this line changes none of its numbers (in scope "
		.. "'build', model.estimate gives the reflect map mods' damage per hit with the share prevented, and flat "
		.. "reflect per hit)",
		{ "[Rr]eflect" } },
	{ "not simulated", "PoB has no Mercenary actor (it only reads Mercenary modifiers as item data), so lines about your "
		.. "Mercenary change none of its numbers",
		{ "[Mm]ercenar" } },
	{ "not simulated", "PoB takes the enemy's hit from Configuration as a fixed value and does not roll enemy damage, so the "
		.. "luck of enemy damage changes none of its numbers (model.estimate gives the average multiplier from PoB's "
		.. "monster damage spread and, in scope 'build', the enemy hit damage config scaled by it)",
		{ "Hitting you is Unlucky", "Hits against you is Lucky", "Hitting you is Lucky$" } },
	{ "not simulated", "changes minion behaviour or corpse availability (including kills that shatter or destroy "
		.. "the corpse), which PoB does not simulate; it calculates each minion's and skill's values as if it is always "
		.. "in use",
		{ "are Aggressive$", "do not require a [Cc]orpse", "does not require a [Cc]orpse", "count as corpses",
			"do not travel between Areas", "cannot be Damaged$", "cannot be Re%-armed", "Effects do not Queue", "randomly chosen",
			"are Defensive$", "Movement Speed is Capped", "^Doubles have .- Movement Speed", "^Illusion moves at",
			"^Summoned Raging Spirits take %d+%% of their Maximum Life per second", "Kill with Hits Shatter$",
			"you Kill are destroyed$", "Killed by your Hits are destroyed" } },
	{ "not simulated", "changes enemies, allies, shells or ailments on you over time (enemy regeneration, enemies "
		.. "leeching from you or suppressing your spells, spawned enemies, Somatic Shell's shells, allies' action speed, "
		.. "Desecrated Ground or burning hoofprints, ailment stacking or immunity after an ailment), which PoB does not "
		.. "simulate; it models you, your minions and one enemy set in Configuration",
		{ "Enemy cannot Regenerate", "Writhing Worm", "Desecrated Ground$",
			"Cannot Be inflicted on you while you already have one", "Shell before target", "taken from Shells",
			"new Shell", "Shell cannot be reapplied", "^Allies within %d+ metres cannot have their Action Speed",
			"less Movement Speed when the Debuff starts", "^Enemies Cannot Leech", "^Monsters cannot Suppress",
			"create Desecrated Ground", "^Burning Hoofprints$",
			"^You cannot be Chilled for [%d%.]+ seconds after being Chilled$" } },
	{ "not simulated", "changes your totems' own recovery, or stuns or slows applied to them, stuns on you from only some "
		.. "hits, recovery or retaliation when you are stunned, or interruption of your skills and Energy Shield recharge by "
		.. "stuns or damage; PoB keeps one stun avoidance chance for every hit and calculates totem life, stun and recharge "
		.. "values without a timeline of hits taken, so these change none of its numbers (model.estimate gives totem "
		.. "regeneration from PoB's totem life)",
		{ "^Totems' Action Speed cannot be modified", "^Totems Regenerate", "ignore interruption from Stuns",
			"Recharge is not interrupted by Damage", "Recharge is not delayed by Damage", "Energy Shield starts at zero",
			"^Cannot be Stunned by", "^Totems cannot be Stunned$", "when Stunned$", "when you're Stunned$",
			"from Stunning Hits is Recovered as" } },
	{ "not simulated", "PoB uses each trap or mine once and never repeats its trigger or detonation; model.estimate "
		.. "scales the main trap or mine skill's hit DPS by the expected uses",
		{ "Chance for Traps? to Trigger an additional time$", "Detonated an [Aa]dditional [Tt]ime$" } },
	{ "applied elsewhere", "PoB already applies this: the gem's skill types carry the tag, the line it labels is "
		.. "calculated, the item data already lists the changed values, Corrupted is read as an item property (it counts "
		.. "toward corrupted-item conditions), the trigger support PoB adds for the item already makes the spells "
		.. "costless, PoB's skill setup already leaves the other supports off (Constriction), or the skill's calculation "
		.. "already scales its strike or wave frequency by trap throwing speed; nothing is missing",
		{ "also count as Blessing Skills$", "^Passage$", "^Implicit Modifier magnitudes are tripled$", "^Corrupted$",
			"^Socketed Lightning Spells have no Cost if Triggered$", "^Supported Skills cannot be Supported by other Supports$",
			"^Modifiers to Trap Throwing Speed also apply to [%a ]+Frequency$" } },
	{ "grants skill", "grants or triggers a separate skill; PoB calculates a skill only as its own skill group, so add it with "
		.. "add_skill_group when search_gems finds it (otherwise PoB cannot calculate it); a skill a support adds to its "
		.. "group is already calculated there, and model.estimate gives its numbers when that group is the main skill",
		{ "^Grants Level %d+ ", "^Grants Call of", "^Triggers ", "^This Skill is Triggered", "^Supported %a+ Trigger ",
			"Trigger a Socketed Spell", "^Supported Skills are Triggered", "^Supported Skills Trigger ", "^Supported Attacks Trigger ",
			"Triggered by this Item", "^Trigger Summon " } },
	{ "not simulated", "changes movement, targeting, projectile paths or shape, which PoB does not simulate; it calculates per-hit "
		.. "and per-second values, so estimate extra hits with Configuration options or custom mods (in scope 'build', "
		.. "model.estimate gives splash damage and spread ailments per extra enemy for the main skill, returning "
		.. "projectiles' second hit, projectiles after forks and per mine in a detonation sequence, Blade Trap's hits per "
		.. "trap and Boneshatter's pulse area)",
		{ "angle$", "[Rr]otation", "[Ss]piral", "in a circle", "random directions", "[Kk]nockback", "Knock %a+ Back",
			"Attachment Range", "[Cc]haining range", "[Rr]eturn to you", "Projectiles Return", "Size$", "to Flee", "increased Range$",
			"Fork", "[Cc]hain when", "[Cc]an Chain", "can Split", "[Ss]pread$", "no spread", "Deceleration", "Pierce",
			"Detonation Speed", "Projectile for every %d prior Mines", "^Wave ", "fissures", "^Wall ",
			"Locks enemy in place", "Teleport", "Circle Radius", "caught Projectile", "Throws Chains", "sequences? of arrows",
			"firing points", "not attached to you", "Returning Projectiles have", "[Ss]plash", "[Ss]urrounding [Tt]argets",
			"increased angle", "beam width", "between appearance", "fissure branching", "[Ll]inger in the ground", "Lingering Blade",
			"Linger on you", "perpendicular lines", "Payload Arrow", "spread to other [Ee]nemies", "^Spreads when", "[Kk]nocks? [Bb]ack",
			"Hex Transfer range", "points on each side", "in a smaller Area", "^Pulse has", "have Chained", "be able to Chain",
			"Projectile Speed per second", "Split into", "[Aa]ttachment [Rr]ange", "Chain on impacting", "charge distance",
			"Placement range", "Orb Movement Speed", "[Ss]trikes? %+?%d+ targets?", "changes? direction %d+ times",
			"maximum Direct Flight", "also affect areas in front of", "cascade up to %d+ times", "^Rotates %+?%d+ times?",
			"travel distance$", "further away$", "cannot target additional Enemies", "additional enemies near the target",
			"always target", "thrown randomly around", "already having Split", "^Central wave has",
			"Area of Effect cannot be modified", "to length per", "chance for an additional$", "are Crab Totems$",
			"target the previous location", "beam length$", "Cast at the targeted location",
			"can be hit by your Projectiles up to" } },
	{ "not simulated", "changes the timing of a buff, debuff or skill use (instant use, base duration, lingering, expiry) "
		.. "that PoB treats as up while it is enabled; it calculates the effect while active, so this matters only if the "
		.. "build cannot keep it up",
		{ "is Instant$", "Linger for %d", "[Bb]ase [Dd]uration is", "has a Base Duration of", "expiry rate cannot be modified",
			"Storms dissipate", "Effects cannot be removed", "Mine Detonation Time", "Buff Duration is refreshed after",
			"at a time until all fired", "^Can queue up to", "chance for Lightning to Strike the Marker",
			"Duration of Curses on you", "^Mine lasts [%d%.]+ seconds$", "^Phantasms last [%d%.]+ seconds$",
			"have a Base Duration of", "become Usable for" } },
	{ "build-up", "changes how fast Valour, Fortification, Intensity, Warcry Power or charges build up or drain; PoB takes "
		.. "these counts from Configuration (Banner Valour, # of Fortification Stacks, # of Intensity, Warcry Power, charge "
		.. "counts) or uses the maximum, so set the count the build sustains instead",
		{ "Valour gained", "can gain Valour", "^Fortifying Hits ", "Intensity every", "Charges gained by Other Flasks",
			"^Gains no Charges during", "^Loses all Charges when", "^Consumes Maximum Charges to use", "without removing Charges",
			"Counts total Power", "^Consumes %d+ Charges? per", "Gathering Lightning on", "increased Damage each time it Hits$" } },
	{ "event", "happens on an event (using a skill or flask, being hit, a kill, a death or a timer); PoB calculates sustained "
		.. "per-hit and per-second values and does not simulate event procs, so add an averaged custom mod if it matters "
		.. "(in scope 'build', model.estimate gives the amount per event and, where the build sets the rate, that mod)",
		{ "when you [Uu]se", "when you [Ww]arcry", "[Ww]hen you [Dd]ie", "on Minion Death", "when [Hh]it", "[Ww]hen you [Tt]ake",
			"after each Hit you take", "on Kill", "when you [Kk]ill", "dies$", "^Every %d+ seconds", "when you [Cc]onsume",
			"when you [Pp]lace", "[Ww]hen you leave", "on Hit$", "on Hitting$", "Cull", "^Gain %d+ %a+ Souls? per second",
			"Fortification lost", " on [Uu]se$", "when Used$", "when you are Hit", "when you Stun", "after Spending",
			"when you spend", "^Gain a %a+ Charge every", "to place a Banner", "chance to Summon a Phantasm", "[Ww]hen a Minion",
			"^Buff is removed", "is removed when", "remove a Hex after", "inflict Malignant Madness", "in sequence$",
			"every third time", "^Explosion deals", "Removed life is Regenerated", "when your Totems die", "on Death$",
			"on Rampage$", "damaging Retaliation skill to$", "life removed this way$", "when used$",
			"only Attack when you fire", "Touched by Tormented Spirits", "become Usable every",
			"^Every %a+ Retaliation Skill you use", "used by Spectral Totems" } },
	{ "limit", "sets how many instances (minions, projectiles, corpses, charges, stages) can exist; PoB calculates one instance "
		.. "and only the counts it models (Calcs tab, Configuration counts), so scale by the count yourself or set that count "
		.. "(a gem's count multiplies it in full_dps; model.estimate adds minions, overlapping instances and targets up, "
		.. "or gives the DPS of the skill part PoB counts it in)",
		{ "^Maximum %d", "^Maximum of %d", "^%d+ Maximum ", "^Summons %d", "^Can have up to %d", "Maximum number of corpses",
			"^Creates %d", "^%d+ Bolts$", "^Summon %d+ additional", "can Summon up to %d", "cannot Summon more than",
			"^Causes %d+ ", "^Each wave has %d", "^Has %d+ Flames", "creates %d+ additional explosions", "^Fires %d+ secondary",
			"at up to %d+ ", "on up to %d+ enemies", "%d+ maximum Beam Targets", "^Sends beams? to", "^Sends a beam", "^Call down %d+",
			"disappears after %d+", "ends after %d+", "^Fires up to %d+", "^%d+ Blades fall", "fires %d+ Thorn Arrows",
			"leaves %d+ Spore Pod", "target %d+ additional Enemies", "an additional Burst", "fires an additional %d+ projectiles",
			"%d+ additional %a+ Projectiles", "additional Projectiles simultaneously", "to maximum Divine Charges",
			"detonate an additional corpse", "always fire at least %d", "^Modifiers to number of Projectiles",
			"Projectile fired remains", "Can only be Hit once every", "to Summon Skeleton Cooldown", "an additional Brand",
			"^Maximum [%a ]+ is equal to", "^%d+ maximum Beam Target$", "[Aa]nimates? up to %d+", "Animate create an additional",
			"^Hits up to %d+ Enemies", "Attack %d+ times before", "Offering of each type", "^Maximum %(%d",
			"Curse can be applied to you", "to maximum Steel Shards", "from up to %d+ Frostbolt Projectiles",
			"Cooldown Use per Statue Summoned", "chance to summon an extra Minion" } },
	{ "restriction", "limits (or lifts a limit on) which items, gems, skills or minions the build can use; it changes no stat "
		.. "of the build as it stands, and PoB does not enforce it (in scope 'build', model.estimate checks the minion, "
		.. "herald, flask, Chaos Inoculation and Bane level rules against the build and names what breaks them, and caps "
		.. "the main skill's totems with config)",
		{ "^This Gem can only", "Can use Items requiring", "^Cannot be used with", "Sockets cannot be modified",
			"^Cannot have Minions other than", "^Can't use %a+ Flasks", "^Cannot Summon", "^You can only have one",
			"^Cannot gain %a+ %a+ while", "^You cannot have ", "Quality has no effect", "^Maximum Quality is",
			"^Has not Consumed", "Flasks cannot be Used", "is Disabled$",
			"are Disabled while", "cannot apply Auras on you unless", "Insufficient Mana doesn't prevent",
			"Jewels Socketed in your Passive Skill Tree have no effect", "Skills cannot choose %a+$", "^You can only Socket",
			"^Can consume Charges from", "cannot Exert", "^You cannot use this Skill yourself", "Skills cannot be used with",
			"can only be used with" } },
	{ "PoB gap", "PoB counts one hit per cast or attack for this skill and never reads this interval; hits per second on "
		.. "one target are 1/interval times the share of impacts that reach it, so multiply PoB's average hit (AverageHit) "
		.. "by that rate instead of using its cast-rate DPS",
		{ "^One impact every", "^Strikes an Enemy every", "^Hammerfalls occur once every", "explosion rate is once per" } },
	{ "PoB gap", "PoB does not link Life to Essence Drain's debuff: per second you regenerate (or, for 'Lose', lose) this "
		.. "percentage of the debuff's damage per second (the skill's DotDPS); add it as 'Regenerate N Life per second' "
		.. "(or a degeneration) with N = percentage/100 x DotDPS",
		{ "of Debuff Damage as Life$", "^Lose Life and Energy Shield equal to" } },
	{ "PoB gap", "PoB has no use speed for Call of Steel; its uses per second scale by (1 + increase), so scale its "
		.. "per-second numbers by that factor",
		{ "^Call of Steel has .- increased Use Speed" } },
	{ "PoB gap", "PoB counts exerted attacks from the warcry's exert count and averages them with normal attacks "
		.. "(Configuration 'Exerted/Boosted calc mode'); a chance not to use up an exertion makes each warcry exert "
		.. "1/(1-chance) times as many attacks, and when non-exerted attacks deal no damage the DPS is the exert uptime "
		.. "x the DPS with every attack exerted",
		{ "to not count that Attack$", "^Non%-Exerted Attacks deal no Damage$" } },
	{ "PoB gap", "PoB gives Brand Recall no share of the recalled Brands' cost; add this share of each recalled Brand's "
		.. "cost to the Recall cost yourself",
		{ "^Spends %d+%% of Brand's Cost$" } },
	{ "PoB gap", "PoB knows this radius jewel line only as '1% increased Melee Physical Damage while Unarmed per 3 "
		.. "Dexterity Allocated in Radius'; equip the jewel with that wording (equip_item) so PoB calculates it",
		{ "with Unarmed Attacks per 3 Dexterity Allocated in Radius$" } },
	{ "PoB gap", "allies include your minions, and PoB has no modifier for Lucky minion or ally hits; Lucky damage rolls "
		.. "twice and keeps the higher roll, so a hit's average becomes min + (max-min) x 2/3 instead of the midpoint",
		{ "^Damage with Hits of Allies within" } },
	{ "PoB gap", "PoB does not model these mechanics: Shared Suffering (all damage from hits causes the elemental "
		.. "ailments you are suffering, which are then removed from you), Petrified (no actions for the flask's short "
		.. "effect, plus physical damage reduction poedb lists without a value) and Pact Boons (each Pact use grants one "
		.. "of 12 Boons for 10 seconds, at most 5 at once); set the matching Configuration options or custom mods while "
		.. "they apply (model.estimate gives them for the build)",
		{ "^Shared Suffering$", "^Petrified during Effect$", "grant Boons instead of Afflictions$" } },
	{ "PoB gap", "PoB counts one hit per use for this skill; these extra hits or eruptions can strike the same target, so "
		.. "single-target hits per use are up to 1 + N: multiply PoB's average hit (AverageHit) by the hits that reach one "
		.. "target",
		{ "^Arrows Damage final target %d+ additional times", "^Fissure erupts %d+ additional times" } },
	{ "PoB gap", "PoB calculates Plague Bearer's incubating poison penalty but deals no damage with it: Plague Value gains "
		.. "40% of the poison damage you deal, up to the gem's maximum, and while Infecting deals this percentage of Plague "
		.. "Value per second as chaos damage that your damage modifiers don't change; compute it from your poison DPS",
		{ "^While Infecting, deals Chaos Damage per second equal to", "^Plague Bearer has %d+%% increased Maximum Plague Value" } },
	{ "PoB gap", "PoB reads Mjolner's trigger only as 'Trigger a Socketed Lightning Spell on Hit, with a 0.25 second "
		.. "Cooldown'; equip the item with that wording (equip_item) so PoB adds the trigger, whose rate the cooldown caps",
		{ "^%d+%% chance to Trigger a Socketed Lightning Spell on Hit, with a" } },
	{ "PoB gap", "PoB calculates no damage for an item's damage aura: it deals this chaos damage per second to enemies "
		.. "near you, on top of the DPS PoB shows",
		{ "^Deals %d+ Chaos Damage per second to Enemies within" } },
	{ "PoB gap", "PoB has no life-to-Energy-Shield conversion for minions: each minion moves this percentage of its maximum "
		.. "Life per 1% Chaos Resistance it has into maximum Energy Shield (Life falls by the same amount, at most all of it)",
		{ "^Minions Convert %d+%% of their Maximum Life to Maximum Energy Shield per" } },
	{ "PoB gap", "PoB has no Sacrifice of Blood (poedb): Life Recovery from Regeneration grants Blood Barrier while on Full "
		.. "Life, up to 30% of maximum Life; damage from hits is taken from Blood Barrier before Life or Energy Shield; and "
		.. "50% less Life Regeneration Rate. Add the custom mod '50% less Life Regeneration Rate' and count the barrier as "
		.. "extra pool against hits",
		{ "^You have Sacrifice of Blood if at least %d+ Corrupted Items are Equipped$" } },
}

-- Parsed lines that moved no PoB output or Calcs cell in any setup of the node context sweeps, with the PoB
-- modifier that does carry the mechanic.
local NO_EFFECT = {
	["Create Fungal Ground instead of Consecrated Ground"] = {
		customMod = "You have Fungal Ground around you while stationary",
		reason = "PoB only reveals the Fungal Ground options for this line; Fungal Ground's effects (+25% Chaos Resistance "
			.. "for you, -10% to all enemy Resistances) need this custom mod plus 'Are you on Fungal Ground?' and 'Is the "
			.. "enemy on Fungal Ground?'",
	},
}

--- Known model for a line PoB parses but turns into no number, or nil.
function U.noEffectLine(line)
	return NO_EFFECT[line]
end

--- The reason category a line PoB ignores falls under, or nil.
function U.outsideCalc(line)
	for _, entry in ipairs(OUTSIDE) do
		for _, pattern in ipairs(entry[3]) do
			if line:find(pattern) then
				return { category = entry[1], reason = entry[2] }
			end
		end
	end
end

return M
