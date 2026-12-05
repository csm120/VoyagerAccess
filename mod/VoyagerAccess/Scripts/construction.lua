-- Building a room (2026-10-14). The construction ring's room choices
-- (STVRadialCommand_ConstructRoom: RoomType, Width) send the game into a
-- construction view where a sighted player clicks a slot; a slot only turns
-- green where the room fits, and nothing told a blind player that. Every
-- crew room is 2 spaces wide, and the only empty space on Deck 2 was 1 wide
-- (a damaged room beside it), so nothing could be placed and no reason was
-- given.
--
-- Room slots are STVRoomHull actors with BP_GetSlotIndex(); a hull covers
-- GridSize.Y slots along a deck and GridSize.Z decks (superseded: this said
-- GridSize.X, which is not the width; Casey's ship, 2026-12-01), numbered
-- left to right along a deck. Empty building
-- space is room type 0 ("None"), one slot per hull; clearing a ruined room
-- leaves two of them side by side. STVConstructionManager.ConfirmBuild(Slot,
-- RoomTypeToBuild) starts the build (work team, cycles and cost taken as
-- the game's own build does; tried at slot 222: "building, 6 cycles",
-- Duranium 100 to 75).
--
-- So the mod checks the fit when a room is read in the ring, and Enter
-- builds it straight away at the selected space.

local speech = require("speech")

local M = {}

local function path_of(o)
    return o:GetFullName():match("^%S+%s+(.+)$")
end

-- The room choice behind a ring button, or nil.
function M.command_of(b)
    local ok, cmd = pcall(function() return b.Command end)
    if not (ok and cmd and cmd:IsValid()) then return nil end
    if cmd:GetClass():GetFName():ToString() ~= "STVRadialCommand_ConstructRoom" then return nil end
    return cmd
end

local ROOM_CONFIG = "/Game/STVoyager/ConstructionSideview/Data/DA_RoomConfig.DA_RoomConfig"

-- The room config of the ship in play: the construction manager's
-- RoomConfig. The Q Trials Equinox has its own (DA_RoomConfig_Equinox), and
-- the campaign's, read by path, gave it Voyager's footprints and costs
-- (mode guard review, 2026-11-25, A1). The path is the fallback.
local function room_config()
    local ok, rc = pcall(function()
        local m = FindFirstOf("STVConstructionManager")
        local c = m and m:IsValid() and m.RoomConfig
        if c and c:IsValid() then return c end
    end)
    if ok and rc then return rc end
    return StaticFindObject(ROOM_CONFIG)
end
M.room_config = room_config

local function empty(h)
    return h ~= nil and h:GetRoomType() == 0
end

-- A room's footprint, in spaces wide and decks tall: its level 0 config's
-- Extent. The ring command's Width is 2 for every room and is not the
-- footprint: a Phaser Control Room is 4 by 1, a Bio Lab 3 by 1, a Holodeck
-- 3 by 3, and ConfirmBuild quietly refused a Phaser room on 3 free spaces
-- (VM, 2026-10-16; the game's own mouse footprint covered 4 cells).
function M.extent(t)
    local w, d = 2, 1
    pcall(function()
        local out = {}
        room_config():GetRoomConfig(t, 0, out)
        local e = out.OutConfig.Extent
        w, d = math.floor(e.X + 0.5), math.floor(e.Y + 0.5)
    end)
    return math.max(w, 1), math.max(d, 1)
end

-- Slots are cells of the room grid, numbered along a deck row and down
-- the decks a row at a time (STVRoomGrid:GetGridWidth, 88). A room is
-- built from its top left cell: the Holodeck's hull at 399 (deck 4) sits
-- on deck 6.
local function grid_width()
    local ok, w = pcall(function() return FindFirstOf("STVRoomGrid"):GetGridWidth() end)
    return (ok and w and w > 0) and w or 88
end

local function empty_slots()
    local by = {}
    for _, h in ipairs(FindAllOf("STVRoomHull") or {}) do
        if h:IsValid() and path_of(h):find("PersistentLevel", 1, true) and h:GetRoomType() == 0 then
            by[h:BP_GetSlotIndex()] = true
        end
    end
    return by
end

-- Where a room of this footprint fits so that it covers the selected
-- space: its top left slot (the selected space itself when it can be), and
-- how many empty spaces side by side there are on the selected deck.
function M.fit(hull, width, decks)
    decks = decks or 1
    local free = empty_slots()
    local gw = grid_width()
    local s = hull:BP_GetSlotIndex()
    local function fits(a)
        for r = 0, decks - 1 do
            for c = 0, width - 1 do
                if not free[a + c + r * gw] then return false end
            end
        end
        return true
    end
    local start = nil
    for r = 0, decks - 1 do
        for c = 0, width - 1 do
            if not start and fits(s - c - r * gw) then start = s - c - r * gw end
        end
    end
    local first, last = s, s
    -- Within the deck's own row: slot numbers run on into the next deck
    -- (GPT and Fable reviews, 2026-10-26).
    local row = math.floor(s / gw)
    while free[first - 1] and math.floor((first - 1) / gw) == row do first = first - 1 end
    while free[last + 1] and math.floor((last + 1) / gw) == row do last = last + 1 end
    return start, last - first + 1
end

local function spaces(n)
    return n .. (n == 1 and " space" or " spaces")
end

local function size_text(w, d)
    if d > 1 then return spaces(w) .. " wide and " .. d .. " decks tall" end
    return require("tr").fill("{s} wide", spaces(w))
end

-- How wide the empty space around this one is, as the ship view says it
-- ("3 spaces wide"): a sighted player sees the gap's length at once, and
-- Casey had to open the build list and read a room's "does not fit" to
-- learn it (2026-10-26). nil when it cannot be counted.
function M.free_width_text(hull)
    if not (hull and hull:IsValid() and empty(hull)) then return nil end
    local ok, _, run = pcall(M.fit, hull, 1, 1)
    if not (ok and run and run >= 1) then return nil end
    return size_text(run, 1)
end

-- A built room's width in spaces: its hull's GridSize.Y, the cells it
-- covers along the deck (Casey's ship, 2026-12-01: it matched every built
-- room's config footprint, and gave ruined rooms their real 2 to 4, where
-- the config said 1 for all of them). The type's footprint (the build
-- ring's figure) is the fallback. nil for an empty space or when neither
-- has a figure: never a guess.
function M.room_width(hull)
    if not (hull and hull:IsValid()) or empty(hull) then return nil end
    local w = nil
    pcall(function() w = math.floor(hull.GridSize.Y + 0.5) end)
    if w and w >= 1 then return w end
    w = nil
    pcall(function()
        local out = {}
        room_config():GetRoomConfig(hull:GetRoomType(), 0, out)
        w = math.floor(out.OutConfig.Extent.X + 0.5)
    end)
    return (w and w >= 1) and w or nil
end

-- A built room's width as the ship view says it ("3 spaces wide"): a
-- sighted player sees how long a room is on its deck, and Casey could not
-- tell what rearranging would free (2026-12-01).
function M.room_width_text(hull)
    local w = M.room_width(hull)
    return w and size_text(w, 1) or nil
end

-- How many empty spaces side by side dismantling the room would leave on
-- one of its decks (row: 0 for its top deck): its own width plus the empty
-- spaces touching it on that deck. nil when the width is not known.
function M.gap_if_removed(hull, row)
    local w = M.room_width(hull)
    if not w then return nil end
    local free = empty_slots()
    local gw = grid_width()
    local s = hull:BP_GetSlotIndex() + (row or 0) * gw
    local r = math.floor(s / gw)
    local first, last = s, s + w - 1
    while free[first - 1] and math.floor((first - 1) / gw) == r do first = first - 1 end
    while free[last + 1] and math.floor((last + 1) / gw) == r do last = last + 1 end
    return last - first + 1
end

-- Added to "Hold T: Dismantle": ", leaves 7 spaces empty side by side".
function M.gap_text(hull, row)
    local okg, n = pcall(M.gap_if_removed, hull, row)
    if not (okg and n) then return nil end
    -- The count translated first: the line pass did not reach "6 spaces"
    -- inside Japanese, which has no word break after it (reviews, 2026-12-01).
    local tr = require("tr")
    return tr.fill(", leaves {s} empty side by side", tr.fill(n == 1 and "{n} space" or "{n} spaces", n))
end

-- Added to a room choice's reading: its size and whether it fits.
function M.fit_text(b)
    local cmd = M.command_of(b)
    if not cmd then return nil end
    local hull = require("ship").selected_hull()
    if not (hull and hull:IsValid() and empty(hull)) then return nil end
    local w, d = M.extent(cmd.RoomType)
    local start, run = M.fit(hull, w, d)
    if start then return size_text(w, d) .. ", fits here" end
    if d > 1 and run >= w then
        return size_text(w, d) .. ", does not fit: it needs " .. spaces(w) .. " empty side by side on "
            .. d .. " decks, one under the other. Clear ruined rooms for more space"
    end
    return size_text(w, d) .. ", does not fit: " .. (run == 1 and "this empty space is 1 wide"
        or ("only " .. run .. " empty spaces side by side here")) .. ". Clear ruined rooms beside it for more space"
end

-- The ring's centre fills only on a real mouse hover, and on a forum
-- player's computer the game ignored the mouse (2026-10-16). Hooking the
-- centre showed the game calls OnSetRoom(level config, type config, cycles,
-- 0); calling it from Lua fills only part of the centre (name, description
-- and costs are set natively), so the same reading is built from the data:
-- DA_RoomConfig's Configs (type config) and GetRoomConfig (level 0), the
-- room text generator's description (it wants the type config), and the
-- command's CanExecute and IsHardLocked_BP with the construction manager
-- as context (the ring's CommandContextObject). Missing technology is a
-- hard lock; the other reasons are checked here.

local function clean(s)
    s = require("text").prep(s)
    return (s:gsub("<[^>]*>", ""):gsub("[ \t\r\n\f\v]+", " "):gsub("^ ", ""):gsub(" $", ""))
end

-- "BioneuralGelPack" in the room configs (VM, 2026-10-16); the others read
-- as the centre has them ("50 Duranium").
-- n: the amount, for "1 bio-neural gel pack" ("1 bio-neural gel packs" in
-- Casey's play, 2026-11-30); the singular is a lone word, translated here.
local function res_name(name, n)
    if name:lower() == "bioneuralgelpack" then
        if n == 1 then
            local ok, w = pcall(function() return require("tr").word("bio-neural gel pack") end)
            return (ok and type(w) == "string") and w or "bio-neural gel pack"
        end
        return "bio-neural gel packs"
    end
    return (name:gsub("(%l)(%u)", "%1 %2"))
end
M.res_name = res_name

local function shortages(cfg, rm, field)
    local short = {}
    pcall(function()
        cfg[field or "RequiredResourcesToBuild"]:ForEach(function(_, e)
            local r = e:get()
            local name = r.ResourceName:ToString()
            local have = rm:GetResourceAmount(name, false)
            if have < r.ResourceAmount then
                short[#short + 1] = res_name(name) .. ", " .. math.floor(have) .. " of " .. r.ResourceAmount
            end
        end)
    end)
    return #short > 0 and table.concat(short, "; ") or nil
end

-- A built room's next action and what is short for it: "Upgrade" (the next
-- level's build cost) or, for a damaged room, "Repair" (its level's repair
-- cost); nil, nil when nothing is short. The game's own refusal is a bare
-- "Missing resources" toast; the costs are on the room's Management tab
-- (Casey held F on Main Engineering twice and could not tell what was
-- missing, 2026-11-07). GetRoomUpgradeLevelBySlot is 0 for level 1, and
-- the level N+1 config is the upgrade (70 Duranium, 30 Tritanium, 20
-- Dilithium for Main Engineering 1 to 2, as its Management tab says; VM).
function M.room_shortage(hull)
    local cm = FindFirstOf("STVConstructionManager")
    local rm = FindFirstOf("STVResourceManager")
    local rc = room_config()
    if not (hull and hull:IsValid() and cm and rm and rc) then return nil end
    local t = hull:GetRoomType()
    local level = cm:GetRoomUpgradeLevelBySlot(hull:BP_GetSlotIndex())
    -- ESTVRoomState: 1 Building, 2 Upgrading, 3 Repairing, 4 Damaged,
    -- 5 Removing. A room already at work has nothing to pay for (the probe
    -- said "Upgrade" for an upgrading Main Engineering, VM).
    local state = nil
    pcall(function() state = hull.RoomHullWidget.State.State end)
    if state == 1 or state == 2 or state == 3 or state == 5 then return nil end
    -- Upgrades only. A damaged room's repair: the hint already says its cost
    -- ("Hold E: Repair, 100 Duranium, 50 Tritanium, 3 Bio-neural Gel
    -- Pack"), and the level config's RequiredResourcesToRepair is not that
    -- cost (15 Duranium against those 100; VM).
    if state == 4 then return nil end
    if not cm:HasRoomAvailableUpgrade(t, level) then return nil end
    local out = {}
    rc:GetRoomConfig(t, level + 1, out)
    local cfg = out.OutConfig
    if not (cfg and cfg:IsValid()) then return nil end
    -- With no free work team the game's refusal is about that ("No
    -- available work team"), and the costs were added after it (VM).
    local teams = true
    pcall(function()
        for _, w in ipairs(FindAllOf("WBP_WorkTeams_Resource_C") or {}) do
            if w:IsValid() and require("screen").shown(w) then
                local n = tonumber((w.AvailableAmount:GetText():ToString():match("%d+")))
                if n then teams = n >= cfg.RequiredWorkTeamsToBuild end
            end
        end
    end)
    if not teams then return nil end
    local short = shortages(cfg, rm)
    return short and "Upgrade" or nil, short
end

-- The technology that unlocks a room, with its category: "Bio Laboratory,
-- Science". The ring says only "Missing technology", as the game's centre
-- does; a sighted player finds the technology by scanning the tree's tabs
-- in seconds, so the mod names it (Casey, 2026-11-29, reversing his
-- 2026-11-07 choice). The game links rooms to technologies in data the
-- mod cannot read, but the technology has the room's name (Tech_Science_
-- BioLaboratory_Level1_Name "Bio Laboratory"), so it is found by name in
-- the loaded STVTechTree categories. nil when none matches.
-- Each tech tree category's technologies: fn(tree, entry, name) for each,
-- until fn returns anything but nil (false stops too: the technology was
-- found and is not one to name; Fable re-review). nil or the value.
-- The game keeps the Q Trials trees (/Tech/Sandbox/) loaded beside the
-- campaign's, and FindAllOf listed them first: the Shuttle bay upgrade said
-- "Research Shuttle bay Level 3" with it researched in the campaign tree
-- (Casey's play, 2026-12-04; probe in his game). Only the mode's own trees
-- count (the game instance's IsSandboxMode); if that cannot be asked, all.
local function sandbox_mode()
    local ok, sandbox = pcall(function() return FindFirstOf("BP_STVGameInstance_C"):IsSandboxMode() end)
    if ok and type(sandbox) == "boolean" then return sandbox end
    return nil
end
local function in_mode(full, sandbox)
    if sandbox == nil then return true end
    return (full:find("/Tech/Sandbox/", 1, true) ~= nil) == sandbox
end

local function each_tech(fn)
    local sandbox = sandbox_mode()   -- once per walk (Fable review)
    for _, t in ipairs(FindAllOf("STVTechTree") or {}) do
        if t:IsValid() and not t:GetFullName():find("Default__", 1, true) and in_mode(t:GetFullName(), sandbox) then
            local hit = nil
            pcall(function()
                for i = 1, #t.Techs do
                    local e = t.Techs[i]
                    hit = fn(t, e, clean(e.Name:ToString()))
                    if hit ~= nil then return end
                end
            end)
            if hit ~= nil then return hit or nil end
        end
    end
    return nil
end

local function named(t, name)
    local cat = clean(t.Name:ToString())
    return name .. (cat ~= "" and (", " .. cat) or "")
end

-- "Name, Category" for a technology still to be research, or false. Only a
-- researched check that ran counts: a failed call said "Research ..." on
-- every refused upgrade (Fable review, 2026-11-29). The build ring skips
-- the check (no_check): its lock is the missing technology already.
-- A technology the tree still shows as "???" is not named (Casey,
-- 2026-11-30, his option 2: a sighted player cannot find it by name
-- either). The tree's entries (WBP_TechWidget_C) keep the real name in
-- TechName and say bObfuscate (probe in Casey's game: "Astrometrics Lab",
-- hidden). Read live from the game each time, as what is hidden changes
-- with research (Casey); kept 0.5 s and rebuilt when the entries change in
-- number, as the build ring asks once per room. No entries yet (the tree
-- not opened this session): nothing known, so the technology is named.
M.HIDDEN = "not yet revealed"
local hidden_map, hidden_at, hidden_n = nil, -100, -1
local function hidden_names()
    local list = FindAllOf("WBP_TechWidget_C") or {}
    if hidden_map and #list == hidden_n and os.clock() - hidden_at < 0.5 then return hidden_map end
    local map = {}
    for _, w in ipairs(list) do
        pcall(function()
            if w:IsValid() and not w:GetFullName():find("Default__", 1, true) then
                local n = clean(w.TechName:ToString())
                if n ~= "" then
                    -- Revealed wins: a technology never goes back to hidden,
                    -- and a leftover entry from an earlier opening may still
                    -- say hidden (Fable review, 2026-11-30).
                    if w.bObfuscate == true then
                        if map[n] == nil then map[n] = true end
                    else
                        map[n] = false
                    end
                end
            end
        end)
    end
    hidden_map, hidden_at, hidden_n = map, os.clock(), #list
    return map
end

local function to_research(t, e, name, no_check)
    if not no_check then
        local ok, done = pcall(function() return t:IsTechAlreadyResearched(e.NameTag) end)
        if not ok or done ~= false then return false end
    end
    if hidden_names()[name] then return M.HIDDEN end
    return named(t, name)
end

-- The words after the reason: "Research Bio Laboratory, Science", or "Not
-- yet revealed" for a hidden technology.
function M.research_words(tech)
    if tech == M.HIDDEN then return "Not yet revealed" end
    local ok, s = pcall(function() return require("tr").fill("Research {s}", tech) end)
    return (ok and s) or ("Research " .. tech)
end

-- The technology a room config needs, by its own tag (RequiredAbilityToBuild
-- on USTVSingleRoomConfigClass): the room and its technology are named
-- apart in some languages (Spanish "Deflector de navegación" against
-- "Deflector principal Nivel 2"; GPT review, 2026-11-29).
function M.tech_for_config(cfg, no_check)
    local tag = nil
    pcall(function() tag = cfg.RequiredAbilityToBuild.TagName:ToString() end)
    if not tag or tag == "" or tag == "None" then return nil end
    local found = each_tech(function(t, e, name)
        local okn, n = pcall(function() return e.NameTag.TagName:ToString() end)
        if okn and n == tag then return to_research(t, e, name, no_check) end
    end)
    print("[VoyagerAccess] construction: technology for tag " .. tag .. ": " .. tostring(found) .. "\n")
    return found
end

-- The build ring's: its hard lock is the missing technology, so no check.
function M.missing_tech(room)
    if type(room) ~= "string" or room == "" then return nil end
    local found = each_tech(function(t, e, name)
        if name == room then return to_research(t, e, name, true) end
    end)
    print("[VoyagerAccess] construction: technology for " .. room .. ": " .. tostring(found) .. "\n")
    return found
end

-- The technology a room's upgrade to level n needs, with its category
-- ("Navigational Deflector Level 2, Science"), or nil. The room window's
-- upgrade says only "missing technology" as well (Casey's play,
-- 2026-11-29). By name: it starts with the room's and ends with n
-- ("Level 2", "Stufe 2"), and is not researched yet.
function M.upgrade_tech(room, n)
    if type(room) ~= "string" or room == "" or not n then return nil end
    local want = tostring(n)
    return each_tech(function(t, e, name)
        if name ~= room and name:sub(1, #room) == room and name:match("(%d+)$") == want then
            return to_research(t, e, name)
        end
    end) or nil
end

function M.blocked(cmd, cm, cfg, tc)
    local ok, can = pcall(function() return cmd:CanExecute(cm) end)
    if not ok or can then return nil end
    local hard = false
    pcall(function() hard = cmd:IsHardLocked_BP(cm) end)
    if hard then return "Missing technology" end
    local hull = require("ship").selected_hull()
    local ls = true
    pcall(function()
        if tc.bRequiresLifesupport and hull then ls = cm:IsLifeSupportActiveForSlot(hull:BP_GetSlotIndex()) end
    end)
    if not ls then return "No life support" end
    local rm = FindFirstOf("STVResourceManager")
    -- Free work teams: the HUD counter C reads. The resource "WorkTeams"
    -- lags (still 1 with C saying "Work teams 0 of 2 available", VM,
    -- 2026-10-16).
    local teams = true
    pcall(function()
        for _, w in ipairs(FindAllOf("WBP_WorkTeams_Resource_C") or {}) do
            if w:IsValid() and require("screen").shown(w) then
                local n = tonumber((w.AvailableAmount:GetText():ToString():match("%d+")))
                if n then teams = n >= cfg.RequiredWorkTeamsToBuild end
            end
        end
    end)
    if not teams then return "No available work team" end
    -- Which ones and how many you have: a sighted player sees the short cost
    -- in red; "Missing resources" alone sent you to C to work it out (VM,
    -- 2026-10-17).
    local short = shortages(cfg, rm)
    if short then return "Missing resources: " .. short end
    return "Not possible now"
end

-- The game's own centre says "Missing resources." with no detail: which
-- ones, for focus.lua to add after it.
function M.shortages(b)
    local cmd = M.command_of(b)
    if not cmd then return nil end
    local rc = room_config()
    if not (rc and rc:IsValid()) then return nil end
    local out = {}
    rc:GetRoomConfig(cmd.RoomType, 0, out)
    local cfg = out.OutConfig
    local rm = FindFirstOf("STVResourceManager")
    if not (cfg and cfg:IsValid() and rm and rm:IsValid()) then return nil end
    return shortages(cfg, rm)
end

-- What the centre would say for a room choice: { text, check }, check being
-- the start of the description, to tell whether a hover reached this room.
-- The game's room description, split into its prose and its effects (the
-- sentences with a figure: "Raises MORALE by +6 per CYCLE", "+3000
-- Deuterium storage capacity"), so the effects can come first (Casey,
-- 2026-11-08).
function M.split_desc(desc)
    local prose, effects = {}, {}
    local pos = 1
    local list = {}
    for s, e in desc:gmatch("(.-[%.!%?])%s+()") do list[#list + 1] = s pos = e end
    local rest = desc:sub(pos):gsub("^%s+", ""):gsub("%s+$", "")
    if rest ~= "" then list[#list + 1] = rest end
    for _, s in ipairs(list) do
        if s:find("%d") then effects[#effects + 1] = s else prose[#prose + 1] = s end
    end
    return table.concat(prose, " "), table.concat(effects, " ")
end

function M.ring_text(b)
    local cmd = M.command_of(b)
    if not cmd then return nil end
    local t = cmd.RoomType
    local rc = room_config()
    if not (rc and rc:IsValid()) then return nil end
    local tc = nil
    rc.Configs:ForEach(function(k, v) if k:get() == t then tc = v:get() end end)
    local out = {}
    rc:GetRoomConfig(t, 0, out)
    local cfg = out.OutConfig
    if not (tc and tc:IsValid() and cfg and cfg:IsValid()) then return nil end
    local cm = FindFirstOf("STVConstructionManager")
    local desc = ""
    pcall(function() desc = clean(cm:GetRoomTextGenerator(cm):GetRoomDescriptionText(t, tc, 0):ToString()) end)
    local parts = { require("ship").type_name(t) }
    local why = M.blocked(cmd, cm, cfg, tc)
    if why then parts[#parts + 1] = why end
    -- The technology to research, its own part after the reason, so
    -- focus.lua can still put the game's words in the reason's place.
    local tech = nil
    if why == "Missing technology" then tech = M.tech_for_config(cfg, true) or M.missing_tech(parts[1]) end
    if tech then parts[#parts + 1] = M.research_words(tech) end
    -- Construction (right after the reason), then the fit and the place
    -- (check is the part after Construction), effect, operation, then
    -- the description (Casey,
    -- 2026-11-08); check is the first words after the reason, where
    -- focus.ring_order puts the fit and the place in the list.
    local prose, effects = M.split_desc(desc)
    local first = #parts + 1
    local operation = string.format("Operation: energy %d, crew %d", math.floor(cfg.EnergyCostWhenActive + 0.5), math.floor(cfg.RequiredCrewMembersToOperate + 0.5))
    local build = {}
    cfg.RequiredResourcesToBuild:ForEach(function(_, e)
        local r = e:get()
        build[#build + 1] = r.ResourceAmount .. " " .. res_name(r.ResourceName:ToString(), r.ResourceAmount)
    end)
    local wt, cy = cfg.RequiredWorkTeamsToBuild, cfg.CyclesToBuild
    build[#build + 1] = wt .. (wt == 1 and " work team" or " work teams")
    build[#build + 1] = cy .. (cy == 1 and " cycle" or " cycles")
    -- What it costs to build first of all (Casey, 2026-11-08: "I have to
    -- hear what elements it needs way down after the description").
    parts[#parts + 1] = "Construction: " .. table.concat(build, ", ")
    if effects ~= "" then parts[#parts + 1] = effects end
    parts[#parts + 1] = operation
    if prose ~= "" then parts[#parts + 1] = prose end
    for i, s in ipairs(parts) do parts[i] = s:gsub("%.%s*$", "") end
    return { text = table.concat(parts, ". "), check = (parts[first + 1] or ""):sub(1, 30), why = why and why:gsub("%.%s*$", ""), tech = tech }
end

-- Enter on a room choice. True when the mod handled it (built, or said why
-- not); the game's own click is then not used.
function M.enter(b, label)
    local cmd = M.command_of(b)
    if not cmd then return false end
    local hull = require("ship").selected_hull()
    if not (hull and hull:IsValid()) then return false end
    if not empty(hull) then
        speech.say("This space is no longer empty. Escape closes the ring.", true)
        return true
    end
    -- Where it fits first: that reason is more exact than the game's
    -- "Not possible now" (review, 2026-10-16).
    local start = M.fit(hull, M.extent(cmd.RoomType))
    if not start then
        speech.say("Cannot build here. " .. M.fit_text(b), true)
        return true
    end
    -- The game's own check, now. The ring's reading can be out of date:
    -- with the duranium just in, "Cannot build. Missing resources" was said
    -- from it (VM, 2026-10-17). The reading is used only when the check
    -- cannot be made.
    local cm0 = FindFirstOf("STVConstructionManager")
    local okb, why = pcall(function()
        local rc = room_config()
        local tc = nil
        rc.Configs:ForEach(function(k, v) if k:get() == cmd.RoomType then tc = v:get() end end)
        local out = {}
        rc:GetRoomConfig(cmd.RoomType, 0, out)
        return M.blocked(cmd, cm0, out.OutConfig, tc)
    end)
    if okb and why then
        speech.say("Cannot build. " .. why, true)
        return true
    end
    if not okb and label and (label:find("Missing", 1, true) or label:find("No available", 1, true)
        or label:find("Not possible", 1, true)) then
        speech.say("Cannot build. " .. label, true)
        return true
    end
    -- The name as the ring reads it; CommandName is internal ("Build
    -- EnlistedQuarter").
    local name = label and label:match("^([^%.]+)") or ""
    print(string.format("[VoyagerAccess] construction: build %s (type %s) at slot %d\n", name, tostring(cmd.RoomType), start))
    local cm = FindFirstOf("STVConstructionManager")
    local ok, err = pcall(function() cm:ConfirmBuild(start, cmd.RoomType) end)
    if not ok then
        print("[VoyagerAccess] construction: ConfirmBuild failed: " .. tostring(err) .. "\n")
        speech.say("The build did not start", true)
        return true
    end
    -- The game can refuse with no error: in a Q Trial, ConfirmBuild on a
    -- just-cleared space did nothing and "Building Cargo Bay" was said
    -- (VM, 2026-10-16). Check the space really has work under way.
    local started = false
    pcall(function()
        local a, b2 = {}, {}
        cm:GetRoomCurrentActionTimeBySlot(start, a, b2)
        started = (a.OutRemainingCycles or -1) > 0
        if not started then
            for _, h in ipairs(FindAllOf("STVRoomHull") or {}) do
                if h:IsValid() and h:BP_GetSlotIndex() == start and h:GetRoomType() ~= 0 then started = true end
            end
        end
    end)
    if not started then
        print("[VoyagerAccess] construction: ConfirmBuild did not start a build at " .. start .. "\n")
        speech.say("The game did not start the build here. Escape closes the ring.", true)
        return true
    end
    -- The ring stays open after a build, on its room page (OnCloseRadial is
    -- only an event). Left open, it sat behind the next offer and then
    -- behind Game Over, and its categories took the arrows there (VM,
    -- 2026-10-15). GoBackToLastMenu steps back one level a call: the first
    -- reaches the categories, the second closes the ring.
    speech.say("Building " .. (name ~= "" and name or "the room"), true)
    ExecuteInGameThreadWithDelay(300, function()
        pcall(function()
            for _ = 1, 3 do
                -- The ring from popups' record of open windows, not a search.
                local open = require("popups").open_of({ WBP_RadialMenu_C = true })
                if not open then break end
                open:GoBackToLastMenu()
            end
        end)
    end)
    return true
end

return M
