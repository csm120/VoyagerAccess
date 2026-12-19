-- The ship view (side view of Voyager's decks): arrow keys walk the rooms,
-- Enter opens the selected one. The game only offers the mouse and the
-- gamepad here (IMC_ShipManagement, the game's own key bindings).
--
-- Each room slot is an STVRoomHull actor in the level (95 in the first
-- sector). Its height gives the deck: decks are 400 units apart, and the
-- top one (the Bridge's) is Deck 1. Its sideways position orders rooms on
-- a deck; the quest's "lower left" Stellar Cartography has a high Y, so
-- screen left is high Y (inferred from one room; check with Casey).
-- The hull's widget (WBP_Button_RoomSelection) shows the state: Damaged,
-- Offline, Removing, and cycles left.

local speech = require("speech")
local screen = require("screen")
local crumb = require("crumb")

local M = {}

local TOP_DECK_Z = 1003300
local DECK_HEIGHT = 400

-- Internal names that differ from what the game shows. Fill in from the
-- room windows as they are seen.
local NAMES = {
    RuinedRoom = "Ruined room",
    -- A cleared room: read "None, on" (2026-10-14).
    None = "Empty building space",
    -- The game calls it Emergency Quarters (2026-10-14).
    EnlistedQuarter = "Emergency quarters",
    TurboShaft = "Turbolift",
    TacticalScannerAndSensorArray = "Tactical scanner and sensor array",
    -- The build ring's centre says Engineering Office (2026-10-16).
    EngineeringOffices = "Engineering office",
    -- Names the game shows (build ring, tech tree, VM, 2026-10-15 and 16).
    OfficersQuarter = "Officers' quarters",
    PhaserArray = "Phaser control room",
    DisruptorArray = "Disruptor control room",
    -- The quest's "Stellar Cartography": powering this room completed it.
    AstrometricsLaboratory = "Stellar cartography",
}

local ROOM_TYPE = nil
local function raw_name(t)
    ROOM_TYPE = ROOM_TYPE or StaticFindObject("/Script/STVoyager.ESTVRoomType")
    return (ROOM_TYPE:GetNameByValue(t):ToString():gsub("^ESTVRoomType::", ""))
end

-- The game's own name for a room type, in the game's language
-- (STVConstructionUtils RoomTypeToText; outside review, 2026-10-17): the
-- names made from the internal ones differed from what the game shows
-- ("Main deflector" for Navigational Deflector, "Bio lab" for Bio
-- Laboratory) and were English only. Kept per type.
local KEEP = { None = true, TurboShaft = true }
local game_names = {}
local function game_name(t)
    if game_names[t] ~= nil then return game_names[t] or nil end
    local ok, s = pcall(function()
        return StaticFindObject("/Script/STVoyager.Default__STVConstructionUtils")
            :RoomTypeToText(FindFirstOf("STVConstructionManager"), t):ToString()
    end)
    if ok and s and s ~= "" then game_names[t] = s; return s end
    return nil
end

local function room_name(t)
    local raw = raw_name(t)
    if KEEP[raw] then return NAMES[raw] end
    local g = game_name(t)
    if g then return g end
    if NAMES[raw] then return NAMES[raw] end
    raw = raw:gsub("^Tutorial_", "")
    -- AstrometricsLaboratory -> Astrometrics laboratory
    local words = raw:gsub("(%l)(%u)", "%1 %2"):lower()
    return (words:gsub("^%l", string.upper))
end

local selected = nil   -- { deck = n, y = number } of the selected room

-- The selection is kept in a file: a mod reload (an update, or development)
-- wiped it, and leaving a room then started over at Deck 1 (2026-10-11).
local SELECTED_FILE = (os.getenv("LOCALAPPDATA") or ".") .. "\\VoyagerAccess\\ship-selected.txt"

local function save_selected()
    local f = io.open(SELECTED_FILE, "w")
    if f then
        f:write(string.format("%d %f\n", selected.deck, selected.y))
        f:close()
    end
end

do
    local f = io.open(SELECTED_FILE, "r")
    if f then
        local deck, y = (f:read("l") or ""):match("^(%d+) (%S+)$")
        f:close()
        if deck and tonumber(y) then selected = { deck = tonumber(deck), y = tonumber(y) } end
    end
end

local function path_of(o)
    return o:GetFullName():match("^%S+%s+(.+)$")
end

-- All room hulls as { hull, deck, y }, looked up fresh (never kept).
local function rooms()
    local list = {}
    for _, h in ipairs(FindAllOf("STVRoomHull") or {}) do
        if h:IsValid() and path_of(h):find("PersistentLevel", 1, true) then
            local loc = h:K2_GetActorLocation()
            local deck = math.floor((TOP_DECK_Z - loc.Z) / DECK_HEIGHT + 0.5) + 1
            list[#list + 1] = { hull = h, deck = deck, low = deck, y = loc.Y }
            -- A room more than one deck tall is on each deck it covers
            -- (deck is its lowest): the Holodeck on decks 4 to 6 was only
            -- reached on deck 6, though a sighted player sees it on all
            -- three (firefly82's review, 2026-10-19). The upper decks get
            -- the same room again, marked so the J list shows it once.
            local tall = 1
            pcall(function() tall = math.max(math.floor(h.GridSize.Z + 0.5), 1) end)
            for k = 1, tall - 1 do
                list[#list + 1] = { hull = h, deck = deck - k, low = deck, y = loc.Y, upper = true }
            end
        end
    end
    -- Top deck first; on a deck, screen left (high Y) first.
    table.sort(list, function(a, b)
        if a.deck ~= b.deck then return a.deck < b.deck end
        return a.y > b.y
    end)
    -- Decks are counted from the ship's own top deck. TOP_DECK_Z is
    -- Voyager's, so the Equinox (8 decks, Q Trials) read Decks 5 to 12,
    -- with its Bridge on "Deck 5" (Equinox DLC, VM, 2026-10-19). Voyager's
    -- top deck is already 1, so nothing changes there.
    local top = list[1] and list[1].deck or 1
    if top > 1 then
        for _, r in ipairs(list) do r.deck = r.deck - top + 1; r.low = r.low - top + 1 end
    end
    return list
end

-- The label widget has one part per state and shows the one that applies.
-- Read 2026-10-10: Stellar Cartography showed "Offline" before its power
-- was switched on and no state part after; the Bridge and Main Engineering
-- show none. So a working room with no state part is "Online".
local STATE_PARTS = {
    { "Damaged_NoLifeSupport_State", "Damaged, no life support" },
    { "Damaged_State", "Damaged" },
    { "Offline_State", "off" },
    { "PauseImage", "Paused" },
}
-- Ruined rooms and turbolifts are not rooms you power. Life support is:
-- each deck has one, and it shows Offline_State when switched off (read
-- 2026-10-11). "on" and "off" match the power button (Casey, 2026-10-11).
local NO_POWER = { RuinedRoom = true, TurboShaft = true, None = true }

local function room_state(h, raw)
    local w = h.RoomHullWidget
    if not (w and w:IsValid()) then return "" end
    -- Work in progress ("Repairing, 3 cycles", "Building", "Removing"): a
    -- room under repair was read "on" (2026-10-14). IsVisible is true on
    -- every room's template text; only screen.shown tells the real ones.
    local ok, busy = pcall(function()
        -- Up to the hull widget only: a Bio Lab just started was read "on"
        -- because its whole hull widget was Hidden, with "Building, 10
        -- cycles" correct inside it (VM, 2026-10-17).
        if not require("screen").shown(w.StateText, w) then return nil end
        local st = w.StateText:GetText():ToString()
        local cy = w.CycleText:GetText():ToString()
        if st == "" then return nil end
        -- Finished work waits for the Construction Report's Close: the cycle
        -- text says "Ready", read "Cargo bay, building, ready" (VM,
        -- 2026-10-16).
        -- Decided from the room button's own State (ESTVRoomState: 1
        -- Building, 2 Upgrading, 3 Repairing, 5 Removing) and its
        -- RemainingCycles, read in the VM: the English "ready" missed it in
        -- every other language, and the work-team rule below then added a
        -- wrong "paused" (firefly82's review, 2026-10-19). The word stays as
        -- a fallback.
        local kind, left = nil, nil
        pcall(function() kind, left = w.State.State, w.State.RemainingCycles end)
        local working = kind == 1 or kind == 2 or kind == 3 or kind == 5
        if (working and left == 0) or cy:lower() == "ready" then
            -- A cleared ruin read "Empty building space, removing done".
            if raw == "None" and (kind == 5 or st:lower():find("^remov")) then return "just cleared" end
            -- Enter on the room finishes it (VM, 2026-10-19); the screen
            -- shows "Ready", which says as much to a sighted player.
            -- The screen's own word for it, from the cycle text: "{s} done"
            -- read "Wird repariert fertig" where the German screen shows
            -- "Bereit" (firefly82, 2026-10-24). "done" only when that text
            -- is empty.
            local tr = require("tr")
            local said = cy ~= "" and (tr.lower(st) .. ", " .. tr.lower(cy)) or tr.fill("{s} done", tr.lower(st))
            -- Every time, not as a first-two-times hint: "Engineering
            -- Office, building, ready" with no word of what to do left Casey
            -- unable to finish it (2026-11-29). It is rare, and the room
            -- does nothing until Enter.
            return said .. ", Enter finishes it"
        end
        -- Paused work keeps its text ("removing, 3 cycles") but has no
        -- work team (VM, 2026-10-16: 0 teams paused, 1 after Resume).
        -- The room button's own IsPaused flag, which the game sets with
        -- OnSetState (firefly82's review, 2026-10-20: the mod's work-team
        -- count rebuilt the game's rule); the count is the fallback.
        local paused = nil
        pcall(function() if type(w.IsPaused) == "boolean" then paused = w.IsPaused end end)
        if paused == nil then
            paused = false
            pcall(function()
                local d = FindFirstOf("STVConstructionManager"):BP_GetRoomDataBySlot(h:BP_GetSlotIndex())
                paused = #d.AssignedWorkTeams == 0
            end)
        end
        return require("tr").lower(st) .. (paused and ", paused" or "") .. (cy ~= "" and (", " .. require("tr").lower(cy)) or "")
    end)
    if ok and busy then return busy end
    for _, part in ipairs(STATE_PARTS) do
        local x = w[part[1]]
        if x and x:IsValid() and x:IsVisible() then return part[2] end
    end
    return NO_POWER[raw] and "" or "on"
end

-- Whether a deck's life support is running. A building space on a deck
-- without it is inaccessible (the game's own Life Support description), and
-- Enter on one opened nothing and said nothing (deck 3, life support
-- damaged, VM, 2026-10-18).
-- Asked of the game for a slot on that deck (IsLifeSupportActiveForSlot,
-- which construction.lua uses too) rather than rebuilt from the Life
-- Support room's state (firefly82's review, 2026-10-20); the room's state
-- is the fallback.
local function deck_has_life(deck)
    local ok, ans = pcall(function()
        local cm = FindFirstOf("STVConstructionManager")
        for _, r in ipairs(rooms()) do
            if r.deck == deck and not r.upper then return cm:IsLifeSupportActiveForSlot(r.hull:BP_GetSlotIndex()) end
        end
        return nil
    end)
    if ok and type(ans) == "boolean" then return ans end
    for _, r in ipairs(rooms()) do
        if r.deck == deck and raw_name(r.hull:GetRoomType()) == "LifeSupport" then
            return room_state(r.hull, "LifeSupport") == "on"
        end
    end
    return true   -- a deck with no life support room of its own (not seen)
end

-- How many decks a room spans (its hull's GridSize.Z: Holodeck 3, Main
-- Engineering 2). r.deck is its lowest deck. The Holodeck on decks 4 to 6
-- read "Deck 6, Holodeck, Damaged, no life support" while decks 5 and 6
-- had life support; deck 4's was damaged, and a sighted player sees the
-- tall room and the dark deck (VM, 2026-10-18).
local function decks_tall(r)
    local z = 1
    pcall(function() z = math.floor(r.hull.GridSize.Z + 0.5) end)
    return math.max(z, 1)
end

-- A prompt marker the game shows on a room, or on the navigation bar's
-- Ship button for all of them (WBP_RoomPrompt: an icon and CounterDisplay;
-- FSTVRoomPromptData.Counter). The Bridge showed a side mission icon with
-- "10" and the mod said only "Deck 1, Bridge, on" (room prompt probe,
-- 2026-10-21). Said as the screen shows it: the icon's kind and the
-- number, which the game does not label. An icon not known yet is logged,
-- not guessed.
local IMG_CLASS, PANEL_CLASS = nil, nil
local function prompt_icon(p)
    IMG_CLASS = IMG_CLASS or StaticFindObject("/Script/UMG.Image")
    PANEL_CLASS = PANEL_CLASS or StaticFindObject("/Script/UMG.PanelWidget")
    local found = nil
    local function walk(x, d)
        if found or d > 10 or not (x and x:IsValid() and x:IsVisible()) then return end
        if x:IsA(IMG_CLASS) then
            local ok, r = pcall(function()
                local ro = x.Brush.ResourceObject
                return ro and ro:IsValid() and ro:GetFName():ToString() or nil
            end)
            if ok and r and (r:find("Mission", 1, true) or not r:find("Gradient", 1, true)) then found = r end
        elseif x:IsA(PANEL_CLASS) then
            for i = 0, x:GetChildrenCount() - 1 do walk(x:GetChildAt(i), d + 1) end
        end
    end
    pcall(function() walk(p.WidgetTree.RootWidget, 0) end)
    return found
end

function M.prompt_words(p, stop)
    if not (p and p:IsValid() and require("screen").shown(p, stop)) then return nil end
    local icon = prompt_icon(p)
    local kind = icon and (icon:find("MainMission", 1, true) and "main mission"
        or icon:find("SideMission", 1, true) and "side mission") or nil
    if not kind then
        print("[VoyagerAccess] ship: prompt marker with icon " .. tostring(icon) .. ", not said\n")
        return nil
    end
    local n = ""
    pcall(function()
        local c = p.CounterDisplay
        if c and c:IsValid() and c:IsVisible() then n = c:GetText():ToString() end
    end)
    return kind .. (n:match("^%d+$") and (" " .. n) or "")
end

-- The markers on one room's button (its PromptVisArray), shown ones only.
local function room_prompts(h)
    local out = {}
    pcall(function()
        local w = h.RoomHullWidget
        local arr = w.PromptVisArray
        for i = 1, #arr do
            local s = M.prompt_words(arr[i], w)
            if s then out[#out + 1] = s end
        end
    end)
    return out
end

-- The heroes posted to a room, as its tile shows them: a portrait on the
-- room (WBP_Button_RoomSelection's Hero overlay, hasHero). The ids come
-- from the game's own OnSetState (EquippedHeroes) and the names from the
-- game (events.hero_name). The mod said "Deck 5, Sick bay, on" with the
-- Doctor's face on the tile (VM, 2026-10-29).
local room_heroes = {}   -- slot -> { hero id, ... }
local function tile_heroes(r)
    local names = {}
    pcall(function()
        local hw = r.hull.RoomHullWidget
        if not (hw and hw:IsValid() and hw.hasHero == true and hw.Hero:IsVisible()) then return end
        local ids = room_heroes[r.hull:BP_GetSlotIndex()]
        if not ids or #ids == 0 then
            print("[VoyagerAccess] ship: hero portrait on a room with no hero id recorded, not said\n")
            return
        end
        for _, id in ipairs(ids) do names[#names + 1] = require("events").hero_name(id) end
    end)
    return names
end

local function describe(r, with_deck, no_width)
    local t = r.hull:GetRoomType()
    local text = room_name(t)
    -- Empty space: how wide the gap is, first (construction.free_width_text).
    -- Not for the state-change check (no_width), whose "bare name says no
    -- change" test is the absence of a comma (Fable review, 2026-10-26).
    if raw_name(t) == "None" and not no_width then
        local okw, wide = pcall(require("construction").free_width_text, r.hull)
        if okw and wide then text = text .. ", " .. wide end
    end
    -- A built room's width, after its name: a sighted player sees its length
    -- on the deck (Casey, 2026-12-01, rearranging rooms).
    if raw_name(t) ~= "None" and not no_width then
        local okw, wide = pcall(require("construction").room_width_text, r.hull)
        if okw and wide then text = text .. ", " .. wide end
    end
    local state = room_state(r.hull, raw_name(t))
    local low = r.low or r.deck
    if raw_name(t) == "None" and state == "" and not deck_has_life(low) then state = "no life support" end
    -- A switched-off room on a deck whose life support is down: its tile says
    -- Offline, but the game's info panel says No life support and offers no
    -- action (the room state's bLifeSupportEnabled). "off" alone invited E,
    -- which does nothing there (Profile 01, deck 3 Phaser Control Room, VM,
    -- 2026-10-22). The demo's room button has no State struct; the deck's
    -- life support answers there.
    local dark = false
    if state == "off" and raw_name(t) ~= "LifeSupport" then
        local ok, life = pcall(function() return r.hull.RoomHullWidget.State.bLifeSupportEnabled end)
        if ok and type(life) == "boolean" then dark = not life else dark = not deck_has_life(low) end
        if dark then state = "off, no life support" end
    end
    local tall = decks_tall(r)
    if tall > 1 and state:find("no life support", 1, true) then
        local dark = {}
        for d = low - tall + 1, low do
            if not deck_has_life(d) then dark[#dark + 1] = tostring(d) end
        end
        -- Three decks read "on deck 4 and 5 and 6" (VM, 2026-10-20): a list
        -- reads "on decks 4, 5 and 6".
        -- Translated here (tr.fill): as a line-pass template its {s} took
        -- the rest of the line, ", decks 4 to 6" included, and that stayed
        -- English (German table under lupa, 2026-10-20).
        local tr = require("tr")
        local said = nil
        if #dark == 1 then
            said = tr.fill("no life support on deck {s}", dark[1])
        elseif #dark > 1 then
            local list = table.concat(dark, ", ", 1, #dark - 1) .. tr.word(" and ") .. dark[#dark]
            said = tr.fill("no life support on decks {s}", list)
        end
        if said then state = state:gsub("no life support", (said:gsub("%%", "%%%%")), 1) end
    end
    -- A lone state word in the game's language (tr.lua); longer states are
    -- phrases the line pass translates.
    -- tr.word: on | off
    if dark then
        -- "off" is a lone word (tr.word); the rest is a phrase the line pass
        -- translates.
        text = text .. ", " .. require("tr").word("off") .. state:sub(4)
    elseif state ~= "" then text = text .. ", " .. require("tr").word(state) end
    -- Not in the state-change key (no_width), so posting a hero is not a change.
    if not no_width then
        for _, s in ipairs(tile_heroes(r)) do text = text .. ", " .. s end
    end
    for _, s in ipairs(room_prompts(r.hull)) do text = text .. ", " .. s end
    -- "after": the J list, where a room is looked for by its name, so the
    -- name comes first and the deck after it (Casey, 2026-11-07: hearing
    -- each deck first slowed finding a room down).
    if with_deck == "after" then
        if tall > 1 then
            text = text .. ", decks " .. (low - tall + 1) .. " to " .. low
        else
            text = text .. ", Deck " .. low
        end
    elseif with_deck then
        -- A tall room says the deck the player is on first: moving down a
        -- turbo lift said "Decks 2 to 9, Turbo lift" four times over decks
        -- 6 to 9, which sounded stuck (firefly82's review, 2026-10-20).
        if tall > 1 then
            text = "Deck " .. r.deck .. ", " .. text .. ", decks " .. (low - tall + 1) .. " to " .. low
        else
            text = "Deck " .. low .. ", " .. text
        end
    end
    return text
end

-- True while the ship view's own input is applied and nothing sits on top.
local SHIP_CONTEXT = nil
function M.active()
    local sub = nil
    for _, s in ipairs(FindAllOf("EnhancedInputLocalPlayerSubsystem") or {}) do
        if s:IsValid() and path_of(s):find("^/Engine/Transient%.") then sub = s end
    end
    if not sub then return false end
    if not (SHIP_CONTEXT and SHIP_CONTEXT:IsValid()) then
        SHIP_CONTEXT = nil
        for _, ctx in ipairs(FindAllOf("InputMappingContext") or {}) do
            if ctx:GetFName():ToString() == "IMC_ShipManagement" then SHIP_CONTEXT = ctx end
        end
    end
    return SHIP_CONTEXT ~= nil and sub:HasMappingContext(SHIP_CONTEXT, {})
end

-- How far a room reaches either side of its centre. A room's position is
-- its centre, so a Bio Lab built on the space you chose was as near as the
-- empty space beside it, and "Empty building space" was read after building
-- (VM, 2026-10-17). Cells are the grid's DefaultRoomExtend.Y (400) wide.
-- The width is the hull's own (GridSize.Y, as describe says it), the type's
-- level 0 config only when that cannot be read. It was cached per room type
-- from the first ship seen: after Voyager (Main Engineering 6 wide) the
-- Equinox's 4-wide Main Engineering seemed to cover Life Support beside it,
-- and Left from Life Support skipped Main Engineering (Casey's play,
-- 2026-12-18).
-- cell: the grid's cell width, looked up once per search by the caller
-- (Opus review, 2026-12-18); nil looks it up here.
local function half_span(h, cell)
    local t = h:GetRoomType()
    local ok, half = pcall(function()
        cell = cell or FindFirstOf("STVRoomGrid").DefaultRoomExtend.Y
        local w = nil
        pcall(function() w = math.floor(h.GridSize.Y + 0.5) end)
        -- A ruin has its own width too (4 wide on the Equinox; GPT review,
        -- 2026-12-18); with none to read, ruins and shafts count as none.
        if not (w and w >= 1) then
            if NO_POWER[raw_name(t)] then return 0 end
            w = require("construction").extent(t)
        end
        return (w - 1) * cell / 2
    end)
    if not (ok and half and half >= 0) then return 0 end
    return half
end

-- The room on the selected deck that covers the selected place; when two
-- do (touching edges), the one whose centre is nearer.
local function index_of_selected(list)
    if not selected then return nil end
    local best, best_d, best_c = nil, math.huge, math.huge
    local cell = nil
    pcall(function() cell = FindFirstOf("STVRoomGrid").DefaultRoomExtend.Y end)
    for i, r in ipairs(list) do
        if r.deck == selected.deck then
            local c = math.abs(r.y - selected.y)
            local d = math.max(0, c - half_span(r.hull, cell))
            if d < best_d or (d == best_d and c < best_c) then best, best_d, best_c = i, d, c end
        end
    end
    return best
end

-- The game's own room keys (E power or repair, F upgrade, T demolish) act
-- on the room under the mouse pointer, picked again on every key press:
-- with the Science Laboratory announced, E switched off the Mess Hall under
-- the resting pointer (firefly82's review, 2026-10-19; reproduced in the VM
-- the same day, E left the announced lab on). So the pointer goes onto the
-- room the arrows reach, the way a sighted player points at it. Pointing
-- only: nothing is clicked.
-- A room off screen cannot be pointed at (the Workshop on deck 11 with the
-- camera on deck 5: E then switched off the lab under the old pointer,
-- VM, 2026-10-19), so the camera goes to it first with the game's own
-- ForceCameraOnRoom(slot), which centred the room and stayed in the ship
-- view, and the pointer follows once the camera is there.
-- A fixed 600 ms wait for the camera put the pointer on other rooms while
-- the camera still moved (slot 411 hovered 404, then 408: firefly82's
-- review, 2026-10-20). So the pointer follows the room until the game
-- itself says it rests there: the ship view's info panel is filled by
-- SetHoverInfo(HoverSlot, ...) for the hovered room and emptied by
-- RemoveInfo (hooked below).
local hover_slot = nil     -- the slot the game's info panel shows, or nil
local hover_action = nil   -- the room's actions, from the same call: { desc, key, costs = { {id, n} }, more = { {desc, key} } }

-- The keyboard key the game maps to an input action, from its own Enhanced
-- Input subsystem (QueryKeysMappedToAction; probe 2026-10-22). The first
-- key that is not a gamepad button: "E", "F", "T", or "LeftMouseButton".
-- Kept per action: the game has no key rebinding in its settings.
local key_cache = {}
local function key_for(a)
    local name = a:GetFName():ToString()
    if key_cache[name] then return key_cache[name] end
    local found = false
    pcall(function()
        local sub = nil
        for _, s in ipairs(FindAllOf("EnhancedInputLocalPlayerSubsystem") or {}) do
            if s:IsValid() and not s:GetFullName():find("Default__", 1, true) then sub = s end
        end
        if not sub then return end
        local keys = sub:QueryKeysMappedToAction(a)
        for _, k in ipairs(keys or {}) do
            local kk = (type(k) == "userdata" and k.get) and k:get() or k
            local n = kk.KeyName:ToString()
            if not n:find("^Gamepad") then found = n break end
        end
    end)
    -- Hits only: a miss while the ship's input context is not applied (a
    -- hover as a window closes) would have left "E:" out for the whole
    -- session (Fable review, 2026-10-22).
    if not found then print("[VoyagerAccess] ship: no keyboard key for " .. name .. "\n"); return nil end
    key_cache[name] = found
    return found
end
-- True when the input action fires only on a held key: one of its Triggers
-- is an InputTriggerHold (Upgrade and Demolish, game data, 2026-10-23).
local hold_cache = {}
local function held_action(a)
    local name = a:GetFName():ToString()
    if hold_cache[name] ~= nil then return hold_cache[name] end
    local hold = false
    local ok = pcall(function()
        a.Triggers:ForEach(function(_, t)
            local tr = t:get()
            if tr and tr:IsValid() and tr:GetClass():GetFName():ToString():find("Hold", 1, true) then hold = true end
        end)
    end)
    if ok then hold_cache[name] = hold end
    return hold
end
local hover_waiters = {}   -- slot -> functions to run once it is hovered
local hover_hooked = false
-- The slot the pointer is being brought to, until the game says it is
-- hovered. The pointer is moved again on each hover change the game reports
-- while the camera travels (SetHoverInfo for another room, RemoveInfo), not
-- every 100 ms: the census of 2026-10-21 showed ForceCameraOnRoom moving the
-- camera with no event of its own (OnCameraChanged never came), but every
-- room passing under the pointer reported (firefly82, 2026-10-21).
local target_slot = nil

-- Moves the pointer onto the hull: "on", or "off" when it is off screen.
local function aim(hull)
    local ok, where = pcall(function()
        local pc = FindFirstOf("PlayerController")
        local size = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary"):GetViewportSize(pc)
        local w, h = size.X, size.Y
        local st = {}
        pc:ProjectWorldLocationToScreen(hull:K2_GetActorLocation(), st, false)
        if not (w and h and h > 0 and st.X and st.Y) then return nil end
        if st.X < 0 or st.Y < 0 or st.X > w or st.Y > h then return "off" end
        local r = 350 / 1080 * h   -- the helper's ring radius
        speech.ring_mouse((st.X - w / 2) / r, (st.Y - h / 2) / r)
        return "on"
    end)
    return ok and where or nil
end

local function hull_at(slot)
    for _, r in ipairs(rooms()) do
        if r.hull:BP_GetSlotIndex() == slot then return r.hull end
    end
    return nil
end

-- True from a ForceCameraOnRoom until the game says the camera has
-- stopped (camera_arrived): a hover that comes while it moves is a room
-- passing under the pointer, not where it will rest.
local camera_moving = false
local camera_token = 0

-- The game places every room the arrows reach: ForceCameraOnRoom centres
-- it, as for a room off screen before. Whether a room could be pointed at
-- where it was is not the mod's to judge from the screen: rooms at the top
-- edge (y 6 and 42 of 768, centres inside the window) were never hovered,
-- and eight in a row were said only by a 2 s fallback (2026-10-24, the
-- player's choice of the game's camera that day). The pointer goes on the
-- room now and again once the camera has stopped.
local function point_at(hull)
    pcall(function()
        local slot = hull:BP_GetSlotIndex()
        target_slot = slot
        -- Already under the pointer, unless the camera is still on its way
        -- to another room: Down then Up at once in a room list left the
        -- camera going to the room below while the list said this one (GPT
        -- review, 2026-12-12).
        if hover_slot == slot and not camera_moving then target_slot = nil return end
        camera_moving = true
        -- Cleared by the game's zoom end, or after 1.5 s at the latest: a
        -- move the event never reports (hook not installed, or no move
        -- needed) left the flag on for the session, and every later hover
        -- pulled the pointer back (Fable review, 2026-10-24).
        camera_token = camera_token + 1
        local mine = camera_token
        ExecuteInGameThreadWithDelay(1500, function()
            if camera_token == mine then camera_moving = false end
        end)
        print("[VoyagerAccess] ship: camera to slot " .. slot .. "\n")
        FindFirstOf("STVConstructionPawn"):ForceCameraOnRoom(slot)
        aim(hull)
        -- The pointer follows the room while the camera glides (about
        -- 0.5 s): set only at the start, it sat over the rooms passing by,
        -- and an E pressed 0.4 s after Enter in the Shift+J list switched
        -- the Cargo Bay off on the way to Hydroponics (Casey's play,
        -- 2026-12-11; his choice of fix). Every 50 ms, at most 30 times,
        -- until the camera has arrived or another room is chosen. A room
        -- still off screen is left to the next look (aim says "off").
        local n = 0
        local function follow()
            ExecuteInGameThreadWithDelay(50, function()
                n = n + 1
                if n > 30 or not camera_moving or camera_token ~= mine or target_slot ~= slot then return end
                -- Not once the ship view has lost the pointer (a window or
                -- the map opened): the pointer was moved under a new focus
                -- (GPT review, 2026-12-12).
                local oka, act = pcall(M.active)
                if not (oka and act) then
                    -- Nor by the camera's arrival or a hover change after
                    -- (both re-reviews, 2026-12-12).
                    if target_slot == slot then target_slot = nil end
                    return
                end
                pcall(function()
                    local h = hull_at(slot)
                    if h then aim(h) end
                end)
                follow()
            end)
        end
        follow()
    end)
end

-- The camera has finished moving: ForceCameraOnRoom runs the construction
-- pawn's zoom move, and the pawn's Blueprint gets AudioPassSetZoomLevelEnd
-- when it ends (probe 2026-10-21: ZoomStart at the call, ZoomEnd about
-- 0.47 s later, for both jumps). Only then is the room where the camera put
-- it, so the pointer is set on it once now (its screen position from the
-- game); the game's hover then confirms it. Before, nothing moved the
-- pointer after the camera had arrived, and the room was never said.
local function camera_arrived()
    camera_moving = false
    if not target_slot then return end
    -- The ship view left during the glide: the pointer is no longer the
    -- ship's (both re-reviews, 2026-12-12).
    local oka, act = pcall(M.active)
    if not (oka and act) then target_slot = nil return end
    local h = hull_at(target_slot)
    if h then
        print("[VoyagerAccess] ship: camera arrived, pointer to slot " .. target_slot .. "\n")
        aim(h)
    end
end

-- A hover change the game reported (on the next tick of SetHoverInfo or
-- RemoveInfo): the pointer goes after the room again if it is not there.
local function hover_changed()
    if not target_slot then return end
    local oka, act = pcall(M.active)
    if not (oka and act) then target_slot = nil return end
    if hover_slot == target_slot and not camera_moving then
        print("[VoyagerAccess] ship: pointer on slot " .. target_slot .. "\n")
        target_slot = nil
        return
    end
    -- Not while the camera moves: each room passing under the pointer
    -- sent the pointer after the target again, six to ten real mouse moves
    -- per arrow (speech.txt, 2026-10-25); camera_arrived points it once
    -- the game says the camera has stopped.
    if camera_moving then return end
    local h = hull_at(target_slot)
    if h then aim(h) end
end

-- Runs fn once the game's info panel shows slot. Only the newest wish per
-- purpose counts (moving on to the next room drops the last one's). The
-- 2 s fallback was the cause of two-second waits at the top of the screen
-- on 24 October; the game centres every room now (point_at), so the
-- pointer reaches it and the fallback should never run. It stays as the
-- bounded backstop the mod keeps behind every event (a room never hovered
-- would otherwise say nothing at all), and logs when it does run.
local HOVER_FALLBACK_MS = 2000
local function when_hovered(slot, fn, purpose)
    purpose = purpose or "say"
    for s, list in pairs(hover_waiters) do
        if list[purpose] then
            print("[VoyagerAccess] ship: slot " .. s .. " never hovered for " .. purpose .. "\n")
            list[purpose] = nil
        end
    end
    if not hover_hooked then
        -- The panel's class is not loaded yet: at once, as nothing else can
        -- tell when the pointer is there.
        print("[VoyagerAccess] ship: hover hook missing, " .. purpose .. " at once\n")
        return fn()
    end
    if hover_slot == slot then return fn() end
    hover_waiters[slot] = hover_waiters[slot] or {}
    hover_waiters[slot][purpose] = fn
    ExecuteInGameThreadWithDelay(HOVER_FALLBACK_MS, function()
        local list = hover_waiters[slot]
        if not (list and list[purpose] == fn) then return end
        list[purpose] = nil
        if target_slot == slot then target_slot = nil end
        print("[VoyagerAccess] ship: slot " .. slot .. " not hovered in " .. HOVER_FALLBACK_MS .. " ms, " .. purpose .. " anyway\n")
        pcall(fn)
    end)
end

-- What the hovered room's actions do, each with its key, in the game's words
-- and with the quick action's costs or returns, as the info panel shows them
-- ("E: Energie umschalten. F: Verbessern. T: Demontieren"), from
-- SetHoverInfo's QuickAction, QuickActionCostOrReturn and
-- AdditionalDisplayActions. The panel shows each key as an icon
-- (InputIconImage), so the key is said as text. nil when the room has none
-- (a ruined room on a deck without life support).
-- The key is the game's own mapping, not a letter written here: 0.3.70 said
-- "E" for every quick action, also "Raum bauen", which the game puts on the
-- left mouse button (probe 2026-10-22: E for ExecuteRoomSpecific,
-- RepairRoom, ClearDebris; F for UpgradeRoom; T for DemolishRoom;
-- LeftMouseButton for OpenRadialMenu).
local function action_line(desc, key, hold)
    if not (desc and desc ~= "") then return nil end
    -- The left mouse button clicks the room, which the mod's Enter does.
    if key == "LeftMouseButton" then key = require("tr").word("Enter") end
    -- Upgrade and Demolish take the key only held (InputTriggerHold, 0.66 s
    -- in IA_SideView_UpgradeRoom and _DemolishRoom): F tapped on the
    -- Holodeck did nothing, three times, after "F: Upgrade" (VM, 2026-10-23).
    if key and hold then key = require("tr").fill("Hold {s}", key) end
    return key and (key .. ": " .. desc) or desc
end
-- A repair with no free work team: E does nothing, and the game's panel
-- still says "REPAIR 4" (the top bar shows the teams as 000/002). Casey's
-- play, 2026-12-01; heard in the VM with 0 of 2 teams free. The words are
-- the mod's existing "No available work team".
function M.no_team_note(action_name, free)
    if action_name ~= "IA_SideView_RepairRoom" or type(free) ~= "number" or free > 0 then return "" end
    return ". " .. "No available work team"
end
local function free_work_teams()
    local ok, n = pcall(function() return FindFirstOf("STVHeroManager"):GetUnassignedWorkTeamsAmount() end)
    return ok and n or nil
end
-- The gap dismantling the room r would leave on the deck the player is on
-- (construction.gap_text), for the Dismantle action's line. "" when unknown.
-- w has only numbers (slot, deck, low): the hull is looked up again here,
-- since this runs from a hover up to 2 s after the room was chosen and a
-- hull is replaced when a build ends or a ruin is cleared (reviews,
-- 2026-12-01: never keep a UObject across ticks).
local function dismantle_gap(w)
    if not (w and w.slot) then return "" end
    local hull = hull_at(w.slot)
    if not (hull and hull:IsValid()) then return "" end
    local tall = decks_tall({ hull = hull })
    local low = w.low or w.deck
    if not low then return "" end
    local row = math.max((w.deck or low) - (low - tall + 1), 0)
    local ok, t = pcall(require("construction").gap_text, hull, row)
    return (ok and t) or ""
end
local function quick_action_text(r)
    local a = hover_action
    if not a then return nil end
    local out = {}
    local first = action_line(a.desc, a.key, a.hold)
    local note = M.no_team_note(a.name, a.name == "IA_SideView_RepairRoom" and free_work_teams() or nil)
    if first then
        local costs = {}
        -- In English the game's id was said as it is: "1 BioNeuralGelPack" (demo,
        -- VM, 2026-10-22). The words the room window uses instead.
        local WORDS = { BioNeuralGelPack = { "bio-neural gel pack", "bio-neural gel packs" },
            SciencePoints = { "science points", "science points" }, BorgNanites = { "Borg nanites", "Borg nanites" } }
        for _, c in ipairs(a.costs or {}) do
            local name = require("text").game_resource_name(c.id)
            if not name then
                local w = WORDS[c.id]
                -- tr.word: bio-neural gel pack | bio-neural gel packs | science points | Borg nanites
                name = w and require("tr").word(tonumber(c.n) == 1 and w[1] or w[2]) or c.id
            end
            costs[#costs + 1] = c.n .. " " .. name
        end
        out[#out + 1] = first .. (#costs > 0 and (", " .. table.concat(costs, ", ")) or "") .. note
    end
    for _, m in ipairs(a.more or {}) do
        local line = action_line(m.desc, m.key, m.hold)
        -- Dismantle: how much empty space side by side it would leave
        -- (Casey, 2026-12-01, rearranging rooms).
        if line and m.name == "IA_SideView_DemolishRoom" then line = line .. dismantle_gap(r) end
        if line then out[#out + 1] = line end
    end
    if #out == 0 then return nil end
    return table.concat(out, ". ")
end

-- Whether the game's info panel offers F (upgrade) for the room in slot:
-- the construction manager's HasRoomAvailableUpgrade said yes for rooms
-- whose upgrade still needs research, where F does nothing (VM, 2026-11-07).
local function offers_key(slot, key)
    local a = hover_action
    if hover_slot ~= slot or not a then return false end
    if a.key == key then return true end
    for _, m in ipairs(a.more or {}) do
        if m.key == key then return true end
    end
    return false
end
M.offers_key = offers_key

-- At either end of a deck Left and Right repeat the room, with no extra
-- words (Casey, 2026-10-10). prefix is optional text said first.
local function select(r, with_deck, prefix)
    point_at(r.hull)
    selected = { deck = r.deck, y = r.y }
    save_selected()
    local text = describe(r, with_deck)
    -- Decks of identical "Ruined room"s gave no sign of moving or of the
    -- deck's end (2026-10-14), so say the room's place on its deck.
    local n, count, best = 0, 0, math.huge
    for _, o in ipairs(rooms()) do
        if o.deck == r.deck then
            count = count + 1
            local d = math.abs(o.y - r.y)
            if d < best then n, best = count, d end
        end
    end
    if count > 1 and n > 0 then text = string.format("%s, %d of %d", text, n, count) end
    if prefix then text = prefix .. ": " .. text end
    -- Said once the game says the pointer rests on the room, so the room
    -- heard is the one E acts on (agreed with firefly82, 2026-10-21: while
    -- the camera travels, E hit rooms passing under the pointer), with what
    -- E does there.
    local slot = r.hull:BP_GetSlotIndex()
    -- A room the game marks as not interactable (bIsInteractable false: the
    -- turbolift, room types 21 and 22) gets no hover at all, no info panel and
    -- no quick action (probe 2026-10-21: the pointer on slot 227 brought no
    -- OnHoveredRoom and no SetHoverInfo), so waiting for one left it silent
    -- (firefly82, 2026-10-21). It is said at once.
    local interactable = true
    pcall(function() interactable = r.hull.bIsInteractable ~= false end)
    if not interactable then
        target_slot = nil
        -- The last room's wish to be said is over too.
        for _, list in pairs(hover_waiters) do list.say = nil end
        print("[VoyagerAccess] ship: " .. text .. "\n")
        speech.say(text, true)
        return
    end
    -- The room, its deck and state are said at once, from the room's own
    -- data (describe), and the actions ("E: ...") when the game's info
    -- panel shows the room. Waiting for the panel left the ship view silent
    -- while the camera moved: a next arrow within the wait dropped the line,
    -- so at about one key a second nothing was said ("slot ... never
    -- hovered for say"; firefly82's proposal, 2026-10-24). The actions
    -- coming is still the sign that E acts on this room. Without the hover
    -- hook, or with the room already hovered, it is one line as before.
    local where = { slot = slot, deck = r.deck, low = r.low }
    if hover_hooked and hover_slot ~= slot then
        print("[VoyagerAccess] ship: " .. text .. "\n")
        speech.say(text, true)
        when_hovered(slot, function()
            local qa = (hover_slot == slot) and quick_action_text(where) or nil
            if qa then
                print("[VoyagerAccess] ship: actions: " .. qa .. "\n")
                speech.say(qa, false)
            end
        end, "say")
        return
    end
    when_hovered(slot, function()
        local qa = (hover_slot == slot) and quick_action_text(where) or nil
        local said = qa and (text .. ". " .. qa) or text
        print("[VoyagerAccess] ship: " .. said .. "\n")
        speech.say(said, true)
    end, "say")
end

-- The ship view is a grid, so it uses all four arrows (Casey, 2026-10-11:
-- Page Up and Page Down are hard to find on laptops). Left and Right: the
-- next room on this deck.
function M.step(dir)
    crumb.at("ship: step")
    local list = rooms()
    if #list == 0 then return end
    local i = index_of_selected(list)
    if not i then return select(list[1], true) end
    local r = list[i + dir]
    if not (r and r.deck == list[i].deck) then
        return select(list[i], false)
    end
    select(r, false)
end

-- Home and End: the first and last room on this deck.
function M.edge(last)
    local list = rooms()
    if #list == 0 then return end
    local i = index_of_selected(list)
    if not i then return select(list[1], true) end
    local deck = list[i].deck
    local pick = nil
    for _, r in ipairs(list) do
        if r.deck == deck and (last or not pick) then pick = r end
    end
    select(pick, false)
end

-- Up and Down (or Page Up and Page Down): the nearest room on the next deck
-- that has rooms.
function M.deck(dir)
    crumb.at("ship: deck")
    local list = rooms()
    if #list == 0 then return end
    local i = index_of_selected(list)
    if not i then return select(list[1], true) end
    local here = list[i]
    local target, best_d = nil, math.huge
    local want = nil
    for _, r in ipairs(list) do
        if (dir > 0 and r.deck > here.deck) or (dir < 0 and r.deck < here.deck) then
            if not want or (dir > 0 and r.deck < want) or (dir < 0 and r.deck > want) then want = r.deck end
        end
    end
    if not want then
        return select(here, true)
    end
    for _, r in ipairs(list) do
        if r.deck == want and math.abs(r.y - here.y) < best_d then target, best_d = r, math.abs(r.y - here.y) end
    end
    select(target, true)
end

-- J: the ship's rooms as a list (Casey, 2026-10-14: what a sighted player
-- sees at a glance gets a key). Ruined rooms and turbolifts are left out,
-- since a deck of "Ruined room"s hid Stellar Cartography. Up and Down move,
-- Home and End go to the ends, Enter selects the room in the ship view
-- (Enter again opens it), Backspace or J closes.
local jump = nil   -- { items = { {deck, y, text} }, index }

function M.list_open() return jump ~= nil end

-- The room is described again each time it is said, from the game's room
-- as it is now: the text made when J opened stayed as it was, so a room
-- built, finished or switched off while the list was open was heard in its
-- old state (review of 0.3.70, 2026-10-22). The list itself (which rooms,
-- in which order) stays as J made it. The made text is kept for a room no
-- longer found.
local function say_jump()
    local it = jump.items[jump.index]
    local text = it.text
    local found = nil
    local y = it.at_y or it.y
    pcall(function()
        for _, r in ipairs(rooms()) do
            if r.deck == it.deck and math.abs(r.y - y) < 1 then
                found = r
                text = describe(r, "after")
                break
            end
        end
    end)
    -- The camera and pointer go to the room said, as with the ship view's
    -- arrows: the game's E acts on the room under its pointer, and E held on
    -- Aeroshuttle Bay in Shift+J switched the Shield Generator (the room
    -- before the list) off and on four times (Casey's play, 2026-12-12).
    -- The ship view's room becomes this one too, so L and leaving agree.
    if found then
        point_at(found.hull)
        selected = { deck = found.deck, y = found.y }
        save_selected()
    end
    speech.say(string.format("%s, %d of %d", text, jump.index, #jump.items), true)
end

-- Shift+J: only the rooms that need work, damaged, ruined or under repair
-- (paused repairs too). The game has no such list (the Overview's tabs and
-- the Bridge give none); a sighted player picks them out of the deck view
-- (Casey, 2026-11-29).
-- Which group a room is in: "damaged" (no repair started), "repair" (under
-- repair, paused or not), "ruined", or nil. From the room button's State
-- (ESTVRoomState 3 Repairing, 4 Damaged) and its Damaged state parts, not
-- from room_state: that counts the "Enter finishes it" hint, which the search
-- used up unsaid (GPT review, 2026-11-29).
-- Known gap: the demo's room button has no State struct, so a demo repair
-- under way is not found once its Damaged part is gone.
function M.work_group(r)
    local raw = raw_name(r.hull:GetRoomType())
    if raw == "RuinedRoom" then return "ruined" end
    if raw == "TurboShaft" or raw == "None" then return nil end
    local w = r.hull.RoomHullWidget
    if not (w and w:IsValid()) then return nil end
    local kind, left = nil, nil
    pcall(function() kind, left = w.State.State, w.State.RemainingCycles end)
    -- Work done and waiting for Enter on the room (building, upgrading,
    -- repairing; removing ends without it): first in Shift+J, since a
    -- sighted player sees "Ready" on the tile (Casey, 2026-12-09: "really
    -- irritating to find sometimes"). As room_state decides it, with the
    -- state text really shown.
    if (kind == 1 or kind == 2 or kind == 3) and left == 0 then
        local ok, shown = pcall(function() return require("screen").shown(w.StateText, w) end)
        if ok and shown then return "ready" end
    end
    if kind == 3 then return "repair" end
    if kind == 4 then return "damaged" end
    for _, n in ipairs({ "Damaged_NoLifeSupport_State", "Damaged_State" }) do
        local ok, shown = pcall(function() local x = w[n]; return x and x:IsValid() and x:IsVisible() end)
        if ok and shown then return "damaged" end
    end
    return nil
end
function M.needs_work(r) return M.work_group(r) ~= nil end

-- Finished work waiting for Enter first (Casey, 2026-12-09), then damaged
-- rooms, then repairs under way, ruined rooms last, each in ship order
-- (Casey, 2026-11-29; repairs after damage, GPT review).
function M.work_order(items)
    local out = {}
    for _, g in ipairs({ "ready", "damaged", "repair", "ruined" }) do
        for _, it in ipairs(items) do if it.group == g then out[#out + 1] = it end end
    end
    return out
end

function M.list_toggle(work)
    local kind = work and "work" or "all"
    if jump and jump.kind == kind then
        jump = nil
        speech.say("Closed", true)
        return
    end
    -- J over Shift+J (or the reverse) starts from the room the open list is
    -- on (Fable review, 2026-11-29).
    local from = selected
    if jump then from = jump.items[jump.index] or from end
    local items = {}
    -- The items' text is kept as a fallback, not said (say_jump describes
    -- the room again), so no hint is used up building it.
    local hints = require("hints")
    hints.quiet = true
    local okb, errb = pcall(function()
        local gap = nil   -- the empty gap the last item started: { item, deck, slot }
        for _, r in ipairs(rooms()) do
            local raw = raw_name(r.hull:GetRoomType())
            -- Empty building space is listed: it is where rooms are built.
            local listed, group = false, nil
            if work then
                group = M.work_group(r)
                listed = group ~= nil
            else listed = raw ~= "RuinedRoom" and raw ~= "TurboShaft" end
            -- One item per empty gap, not one per space: a 4 space gap was
            -- said four times in a row (Casey's play, 2026-12-14; his
            -- choice). The item keeps the gap's far end for opening on it.
            local slot = nil
            if raw == "None" then pcall(function() slot = r.hull:BP_GetSlotIndex() end) end
            if listed and not work and slot and gap and gap.deck == r.deck and gap.slot + 1 == slot then
                gap.slot = slot
                gap.item.y2 = r.y
                listed = false
            elseif raw ~= "None" or work then
                gap = nil
            end
            if listed and not r.upper then
                items[#items + 1] = { deck = r.deck, y = r.y, text = describe(r, "after"), group = group }
                if raw == "None" and slot and not work then gap = { item = items[#items], deck = r.deck, slot = slot } end
            end
        end
    end)
    hints.quiet = false
    if not okb then error(errb, 0) end
    if work then items = M.work_order(items) end
    -- An open list stays open when the other one would be empty: it closed
    -- silently, and the next Down moved the ship view (Fable review).
    if #items == 0 then
        speech.say(work and "No rooms need repair" or "No rooms", true)
        return
    end
    -- The list opens on the room the ship view is on, or the nearest listed
    -- one when that room is left out (a ruined room, a turbolift): it opened
    -- on the first room then (Casey, 2026-10-27: "start from where you are").
    local index = 1
    -- Shift+J's list is in order of need, so it opens at its top.
    if from and not work then
        local best = math.huge
        for i, it in ipairs(items) do
            local dy = math.abs(it.y - from.y)
            -- Anywhere in an empty gap's spaces is on its one item.
            if it.y2 and from.y <= it.y and from.y >= it.y2 then dy = 0 end
            local d = math.abs(it.deck - from.deck) * 1e6 + dy
            if d < best then index, best = i, d end
        end
        -- Opened inside a gap: the pointer stays on the space it was on,
        -- not the gap's first, so Left, Right and a build start from there
        -- (GPT review, 2026-12-14). Only for this opening.
        local it = items[index]
        if it.y2 and it.deck == from.deck and from.y <= it.y and from.y >= it.y2 then it.at_y = from.y end
    end
    -- One of the mod's lists at a time: Ctrl+F1 or Ctrl+F12 open under it
    -- kept the arrows (GPT review, 2026-11-29); C was the only one closed.
    jump = nil
    pcall(function() require("focus").dismiss_mod_lists("room list") end)
    require("resources").dismiss()
    jump = { items = items, index = index, kind = kind }
    require("focus").park_focus()
    say_jump()
end

function M.list_step(dir)
    if jump.items[jump.index + dir] then
        jump.items[jump.index].at_y = nil
        jump.index = jump.index + dir
    end
    say_jump()
end

function M.list_edge(last)
    local to = last and #jump.items or 1
    if to ~= jump.index then jump.items[jump.index].at_y = nil end
    jump.index = to
    say_jump()
end

-- Closed without a word when another of the mod's lists opens over it.
function M.list_dismiss()
    jump = nil
end

-- Closed by moving in the ship view: the move starts from the room the
-- list was on, not the one the ship view had before J (Casey, 2026-10-27).
function M.list_leave()
    if not jump then return end
    local it = jump.items[jump.index]
    jump = nil
    selected = { deck = it.deck, y = it.at_y or it.y }
    save_selected()
end

function M.list_close()
    if not jump then return false end
    jump = nil
    speech.say("Closed", true)
    return true
end

function M.list_enter()
    local it = jump.items[jump.index]
    jump = nil
    -- The space the list opened on inside a gap (GPT re-review, 2026-12-14).
    local y = it.at_y or it.y
    for _, r in ipairs(rooms()) do
        if r.deck == it.deck and math.abs(r.y - y) < 1 then return select(r, true) end
    end
end

-- The selected room's hull actor, or nil (construction.lua builds there).
function M.selected_hull()
    local list = rooms()
    local i = index_of_selected(list)
    return i and list[i].hull or nil
end

-- For L (where am I): the selected room with its deck, or nil.
function M.where()
    local list = rooms()
    local i = index_of_selected(list)
    return i and describe(list[i], true) or nil
end

-- The state of the first room of a raw type ("MainDeflector"): "Damaged",
-- "off", "on" and so on, or nil when the ship has none. For the hull line
-- in C (resources.lua).
function M.state_of(raw)
    for _, r in ipairs(rooms()) do
        local t = r.hull:GetRoomType()
        if raw_name(t) == raw then return room_state(r.hull, raw) end
    end
    return nil
end

-- I pressed twice: the selected room's details, as the game's info panel
-- shows them when the pointer rests on the room (level, energy, crew, what
-- E does there and what it costs), opened as a list (Casey, 2026-10-19).
-- The pointer is put on the room first, so the panel is this room's.
function M.details()
    local list = rooms()
    local i = index_of_selected(list)
    if not i then
        speech.say("No room selected. Use the arrow keys to choose one.", true)
        return
    end
    local slot, title = list[i].hull:BP_GetSlotIndex(), describe(list[i], true)
    point_at(list[i].hull)
    -- Read once the game shows this room in its info panel (a room off
    -- screen waits for the camera: the Shuttle bay gave "No details" at
    -- 400 ms with a fixed wait).
    when_hovered(slot, function()
        pcall(function()
            local tip = require("tooltip")
            -- After the fallback the panel may show another room.
            local panel = (hover_slot == slot) and tip.room_panel() or nil
            if not panel then
                speech.say("No details shown for this room", true)
                return
            end
            require("resources").show_details(title, tip.lines(panel))
        end)
    end, "details")
end

-- The selected room's own state word ("on", "off", "Damaged"), for its
-- power button: deciding from the button's English label ("Switch Off")
-- failed in every other language (firefly82's review, 2026-10-19).
function M.selected_state()
    local list = rooms()
    local i = index_of_selected(list)
    if not i then return nil end
    return room_state(list[i].hull, raw_name(list[i].hull:GetRoomType()))
end

-- When the state hook (on_set_state, below) last said each slot's line.
local state_said = {}   -- slot -> os.clock()

-- Enter on finished work finishes it, and nothing was said: the game's
-- state change came with the tile still showing "ready", a line the state
-- hook drops, and the tile read "on" only by the next Enter 3 s later
-- (Main Engineering and Regeneration Alcoves, Casey's play, 2026-12-11).
-- Looked at again at 0.5, 1.5 and 3 s until the tile no longer offers
-- Enter; then its line is said, unless the state hook said that room since
-- or a room window opened (its reader says it).
local function say_finished(slot, pressed)
    local waits, n = { 500, 1000, 1500 }, 0
    local function look()
        n = n + 1
        if not waits[n] then return end
        ExecuteInGameThreadWithDelay(waits[n], function()
            pcall(function()
                if not M.active() then return end
                if (state_said[slot] or -100) >= pressed then return end
                local okw, win = pcall(function() return require("rooms").window_open() end)
                if okw and win then return end
                for _, r in ipairs(rooms()) do
                    if not r.upper and r.hull:BP_GetSlotIndex() == slot then
                        if M.work_group(r) == "ready" then return look() end
                        local text = describe(r, false, true)
                        -- The tile's text can still offer Enter after the
                        -- state moved on: "Cargo Bay, repairing, ready, Enter
                        -- finishes it" 0.5 s after Enter finished it (Fable
                        -- review, 2026-12-12, Casey's log). Looked at again.
                        if text:find("Enter finishes it", 1, true) then return look() end
                        print("[VoyagerAccess] ship: finished on Enter: " .. text .. "\n")
                        speech.say(text, false)
                        return
                    end
                end
            end)
        end)
    end
    look()
end

-- Enter: what a mouse click on the room does.
function M.open()
    crumb.at("ship: open")
    local list = rooms()
    local i = index_of_selected(list)
    if not i then
        speech.say("No room selected. Use the arrow keys to choose one.", true)
        return
    end
    print("[VoyagerAccess] ship: open " .. describe(list[i], true) .. "\n")
    if raw_name(list[i].hull:GetRoomType()) == "None" and not deck_has_life(list[i].deck) then
        speech.say("Not possible: deck " .. list[i].deck .. " has no life support running, so its building space is closed. Repair or switch on its Life Support first.", true)
        return
    end
    -- ClickedRoom opens the HOVERED room, not this hull's: with the mouse
    -- resting over Life Support it opened Life Support (2026-10-11; also
    -- why the Aeroshuttle bay opened Stellar Cartography). Hover it first.
    -- A turbo lift opens nothing for a click either, and Enter on it was
    -- silent (VM, 2026-11-07).
    if raw_name(list[i].hull:GetRoomType()) == "TurboShaft" then
        speech.say("A turbo lift has nothing to open.", true)
        return
    end
    local finishing = M.work_group(list[i]) == "ready"
    list[i].hull:OnHoveredRoom()
    list[i].hull:ClickedRoom()
    if finishing then say_finished(list[i].hull:BP_GetSlotIndex(), os.clock()) end
    -- Work finished while the Construction Report was left with Enter Ship
    -- waits as "repairing done"; clicking the room finishes it, with nothing
    -- opening (Workshop, Q Trial, VM, 2026-10-19). The state hook below says
    -- the new state; saying it here too said it twice (firefly82's review,
    -- 2026-10-20).
end

-- Development (tools\vm\vm-room.ps1): select the first room whose reading
-- matches a Lua pattern, as the room list's Enter does. Walking decks with
-- the arrows to reach one took minutes (2026-10-16).
function M.select_matching(pattern)
    for _, r in ipairs(rooms()) do
        if describe(r, true):lower():find(pattern:lower()) then
            select(r, true)
            return describe(r, true)
        end
    end
    return nil
end

-- A room type's spoken name (the build ring's reading without the mouse).
M.type_name = room_name

-- Development: every room as the mod would speak it.
function M.preview()
    local out = {}
    for _, r in ipairs(rooms()) do out[#out + 1] = describe(r, true) end
    return table.concat(out, " | ")
end

-- A room's new state, whatever changed it (the game's E key, the room
-- window, damage, a finished job): a sighted player sees "Offline" appear
-- on the room, and after E the mod said nothing, so a wrong E went
-- unnoticed (firefly82's review, 2026-10-19; E on the lab was silent in the
-- VM the same day). Hooked after the room button's own OnSetState
-- (WBP_Button_RoomSelection), which the game calls once per change; the
-- quest condition listener hooked before arrived 8 times per change and
-- exists only while a quest waits on buildings (firefly82's review,
-- 2026-10-20). A room is said only when its reading differs from the last
-- one seen, so loading a save says nothing and Enter on finished work is
-- said once. Said only in the ship view.
-- The room button tells its own slot (RoomSlot) and passes the new state in
-- the call (OnSetState(State, bPlayAnimation, bIsPaused, EquippedHeroes);
-- probe 2026-10-21: one call per E, State and PrevState in it). A room is
-- said when its state, life support or pause differs from the last call
-- seen for it, so a save loading (one or two calls per room, the first
-- ones) says nothing, and a call that only moves the cycles left on says
-- nothing either (it used to compare the whole reading, cycles and all).
local last_state = {}   -- slot -> "state|life support|paused"
local state_hooked = false
local room_closed_at = -100   -- os.clock() when a room window last closed

-- The line for a room whose state changed, or nil. Finished work waiting for
-- Enter is said in any view, name first and deck after as in J ("Crew
-- Quarters, repairing, ready, Enter finishes it, Deck 5"): Casey missed
-- which room was waiting (2026-12-09). Any other change only in the ship
-- view (in_ship_view), without the deck, as before.
-- kind: the new ESTVRoomState the game passed to OnSetState, when known. A
-- kind that is not work (1 Building, 2 Upgrading, 3 Repairing, 5 Removing)
-- means the work just ended: the tile may still show its old "Ready" text,
-- and that was said after Enter finished a repair (Casey, 2026-12-09), so a
-- line still offering "Enter finishes it" is dropped then.
function M.change_line(r, in_ship_view, kind)
    local ended = type(kind) == "number" and kind ~= 1 and kind ~= 2 and kind ~= 3 and kind ~= 5
    if not ended and M.work_group(r) == "ready" then return describe(r, "after", true) end
    if not in_ship_view then return nil end
    local text = describe(r, false, true)
    if ended and text:find("Enter finishes it", 1, true) then return nil end
    -- A bare name says no change: switching a deck's Life Support on changed
    -- every room on it, and "Ruined Room" came four times and "Empty building
    -- space" twice (VM, 2026-10-22).
    if not text:find(",", 1, true) then return nil end
    return text
end

local function on_set_state(slot, key, button)
    pcall(function()
        local list = rooms()
        -- The demo's room button has no RoomSlot and no State struct (VM,
        -- 2026-10-22: every change was silent there): the room is the one
        -- whose own button this is, and its reading without the cycles left
        -- stands in for the state.
        if type(slot) ~= "number" then
            for _, r in ipairs(list) do
                local hw = (not r.upper) and r.hull.RoomHullWidget
                if button and hw and hw:IsValid() and hw:GetAddress() == button then
                    slot = r.hull:BP_GetSlotIndex()
                    -- Without the count and its word: "3 cycles" to "1
                    -- cycle" was said as a change (demo, VM, 2026-10-22).
                    if not key then key = (describe(r, false, true):gsub("%d+%s*[^,%s]*", "")) end
                    break
                end
            end
            if type(slot) ~= "number" or not key then return end
        end
        local before = last_state[slot]
        last_state[slot] = key
        -- When a room last got worse: switched off, damaged or without life
        -- support (quest.lua: a goal that vanishes then, like the Holodeck's
        -- training when it or its deck's Life Support went off, is on hold,
        -- not done; VM, 2026-10-22). Recorded with a room window open too.
        if before and before ~= key then
            pcall(function()
                for _, r in ipairs(list) do
                    if not r.upper and r.hull:BP_GetSlotIndex() == slot then
                        local t = r.hull:GetRoomType()
                        local st = room_state(r.hull, raw_name(t))
                        if st == "off" or st:find("^off,") or st:find("Damaged", 1, true) or st:find("no life support", 1, true)
                            or (raw_name(t) == "None" and not deck_has_life(r.low or r.deck)) then
                            M.state_lost_at = os.clock()
                        end
                        break
                    end
                end
            end)
        end
        if not before or before == key then return end
        for _, r in ipairs(list) do
            if not r.upper and r.hull:BP_GetSlotIndex() == slot then
                -- The game's new state, first in the key (nil in the demo):
                -- work ended means the tile's "Ready" is stale.
                local kind = tonumber(tostring(key):match("^(%-?%d+)|"))
                local ended = kind and kind ~= 1 and kind ~= 2 and kind ~= 3 and kind ~= 5
                local ready = not ended and M.work_group(r) == "ready"
                -- Said when the work turns done (the key's last part), not
                -- again on a later Life Support or pause change while the
                -- room waits for Enter (Fable review, 2026-12-09).
                if ready and tostring(before):match("([^|]*)$") == "true" then return end
                -- Finished work is said in every view and over a room
                -- window: it happens at a cycle's end, not on a key, and
                -- nothing else says it.
                if not ready then
                    -- A room window's own button says its change, and closing
                    -- the window says the room again: Repair there was "Shield
                    -- Generator, repairing, 3 cycles" and then "Ship view. Deck
                    -- 2, Shield Generator, repairing, 3 cycles" (demo, VM,
                    -- 2026-10-22). The change came 3 ms before the window's
                    -- close notice, with the window already hidden, so the line
                    -- waits 100 ms for that notice.
                    local okw, win = pcall(function() return require("rooms").window_open() end)
                    if (okw and win) or os.clock() - room_closed_at < 1 then return end
                end
                local text = M.change_line(r, ready or M.active(), kind)
                if not text then return end
                ExecuteInGameThreadWithDelay(100, function()
                    if not ready and os.clock() - room_closed_at < 1 then return end
                    -- Enter in the wait finished the work: the line would
                    -- offer Enter on a room already done (GPT review,
                    -- 2026-12-09). The room is looked up again, not kept.
                    if ready and last_state[slot] ~= key then return end
                    if ready then
                        local still = false
                        pcall(function()
                            for _, r2 in ipairs(rooms()) do
                                if not r2.upper and r2.hull:BP_GetSlotIndex() == slot then
                                    still = M.work_group(r2) == "ready"
                                    break
                                end
                            end
                        end)
                        if not still then return end
                    end
                    print("[VoyagerAccess] ship: changed (" .. tostring(key) .. "): " .. text .. "\n")
                    state_said[slot] = os.clock()
                    speech.say(text, false)
                end)
                return
            end
        end
    end)
end

-- The room button's class (WBP_Button_RoomSelection_C, loaded at the main
-- menu already: probe 2026-10-21) and the info panel's
-- (WBP_Sideview_InfoPanel_C, loaded with the ship view) are hooked when
-- the game makes their first widget (popups.on_widget), not by trying every
-- 3 s. UE4SS unregisters a mod's hooks itself when the mod is reloaded.
local function install_state(path)
    if state_hooked then return end
    local w = path and StaticFindObject(path)
    if not (w and w:IsValid()) then return end
    local cpath = w:GetClass():GetFullName():match("^%S+%s+(.+)$")
    -- UE4SS calls only the first (pre) callback for this Blueprint function
    -- (VM, 2026-10-20): the values come from the call itself.
    state_hooked = pcall(RegisterHook, cpath .. ":OnSetState", function(ctx, state, _, paused, heroes)
        local slot, key, button = nil, nil, nil
        pcall(function()
            local b = ctx:get()
            button = b:GetAddress()
            slot = b.RoomSlot
        end)
        if type(slot) == "number" then
            pcall(function()
                local ids = {}
                heroes:get():ForEach(function(_, e) ids[#ids + 1] = e:get():ToString() end)
                room_heroes[slot] = ids
            end)
            pcall(function()
                local s = state:get()
                -- Work finishing (cycles left 0) is a change of its own: in
                -- Casey's log the ready line came only because the pause
                -- flag flipped with it (2026-12-09).
                local done = (s.State == 1 or s.State == 2 or s.State == 3) and s.RemainingCycles == 0
                key = tostring(s.State) .. "|" .. tostring(s.bLifeSupportEnabled) .. "|" .. tostring(paused:get())
                    .. "|" .. tostring(done)
            end)
            if not key then return end
        end
        -- The button applies the state inside the call: read it next tick.
        ExecuteInGameThread(function() on_set_state(slot, key, button) end)
    end)
    print("[VoyagerAccess] ship: state hook " .. (state_hooked and "installed" or "not installed") .. "\n")
end

-- The info panel's own calls: pre callbacks, so the panel is filled on the
-- next tick, where the slot is recorded and its waiters run.
local function install_hover(path)
    if hover_hooked then return end
    local w = path and StaticFindObject(path)
    if not (w and w:IsValid()) then return end
    local cpath = w:GetClass():GetFullName():match("^%S+%s+(.+)$")
    -- SetHoverInfo(HoverSlot, RoomState, RoomStateDuration, QuickAction,
    -- QuickActionCostOrReturn, QuickActionDuration, AdditionalDisplayActions,
    -- ...) (STVRoomHoverInfoWidget.h).
    local ok = pcall(RegisterHook, cpath .. ":SetHoverInfo", function(_, slot, _, _, qa, costs, _, extra)
        local oks, s = pcall(function() return slot:get() end)
        if not oks then return end
        local action = { costs = {}, more = {} }
        pcall(function()
            local a = qa:get()
            if a and a:IsValid() then
                action.desc = a.ActionDescription:ToString()
                pcall(function() action.name = a:GetFName():ToString() end)
                action.key = key_for(a)
                action.hold = held_action(a)
            end
        end)
        pcall(function()
            costs:get():ForEach(function(_, e)
                local r = e:get()
                action.costs[#action.costs + 1] = { id = r.ResourceName:ToString(), n = r.ResourceAmount }
            end)
        end)
        -- The panel's other actions (AdditionalDisplayActions, the seventh
        -- parameter): Upgrade on F and Dismantle on T beside the quick
        -- action, each shown with its key icon (probe 2026-10-22, Emergency
        -- Quarters). Never read before; only "E" was said.
        pcall(function()
            extra:get():ForEach(function(_, e)
                local a = e:get()
                if a and a:IsValid() then
                    local nm = nil
                    pcall(function() nm = a:GetFName():ToString() end)
                    action.more[#action.more + 1] = { desc = a.ActionDescription:ToString(), key = key_for(a), hold = held_action(a), name = nm }
                end
            end)
        end)
        ExecuteInGameThread(function()
            hover_slot = s
            hover_action = action
            local list = hover_waiters[s]
            hover_waiters[s] = nil
            for _, fn in pairs(list or {}) do pcall(fn) end
            pcall(hover_changed)
        end)
    end)
    if ok then
        pcall(RegisterHook, cpath .. ":RemoveInfo", function()
            ExecuteInGameThread(function()
                hover_slot = nil
                hover_action = nil
                pcall(hover_changed)
            end)
        end)
    end
    hover_hooked = ok
    print("[VoyagerAccess] ship: hover hook " .. (ok and "installed" or "not installed") .. "\n")
end

-- The construction pawn's zoom end (camera_arrived), hooked on its
-- Blueprint class when the game makes the pawn, or now if it exists.
local camera_hooked = false
local function install_camera(pawn)
    if camera_hooked or not (pawn and pawn:IsValid()) then return end
    local cpath = pawn:GetClass():GetFullName():match("^%S+%s+(.+)$")
    -- The Blueprint's own event (BP_ConstructionPawn_C implements it); the
    -- native one on STVConstructionPawn is never what runs.
    if not (cpath and cpath:find("^/Game/") and StaticFindObject(cpath .. ":AudioPassSetZoomLevelEnd")) then return end
    camera_hooked = pcall(RegisterHook, cpath .. ":AudioPassSetZoomLevelEnd", function()
        -- A pre hook: the move has ended; the room is read on the next tick.
        ExecuteInGameThread(function() pcall(camera_arrived) end)
    end)
    print("[VoyagerAccess] ship: camera end hook " .. (camera_hooked and "installed" or "not installed") .. "\n")
end

function M.install()
    local popups = require("popups")
    -- The game's error toast after a key in the ship view (F to upgrade): it
    -- says only "Missing resources", so what is short follows
    -- (construction.room_shortage). Said only when something is short and a
    -- work team is free, and only within 3 s of a key.
    popups.on_read(function(_, cls)
        if cls ~= "WBP_Toast_Error_C" then return end
        if os.time() - (require("keys").last_key_time or 0) > 3 then return end
        pcall(function()
            if not M.active() then return end
            local hull = M.selected_hull()
            if not (hull and offers_key(hull:BP_GetSlotIndex(), "F")) then return end
            local what, short = require("construction").room_shortage(hull)
            if what and short then
                -- English here: the line pass translates it, and the
                -- resource names in it, as for "Missing resources: {s}".
                speech.say("Upgrade needs: " .. short, false)
            end
        end)
    end)
    pcall(NotifyOnNewObject, "/Script/STVoyager.STVConstructionPawn", function(o)
        local okp, p = pcall(function() return path_of(o) end)
        if okp and p then
            ExecuteInGameThread(function()
                pcall(function() install_camera(StaticFindObject(p)) end)
            end)
        end
    end)
    for _, pw in ipairs(FindAllOf("STVConstructionPawn") or {}) do
        if pw:IsValid() then pcall(install_camera, pw) break end
    end
    popups.on_widget("WBP_Button_RoomSelection_C", install_state)
    popups.on_widget("WBP_Sideview_InfoPanel_C", install_hover)
    -- A room window's buttons are pressed with the mouse, so when it closes
    -- the pointer is where its last button was, and the game's E acts on
    -- whatever is under it: E right after Escape did nothing until the room
    -- was chosen again, and could have hit another room (VM, 2026-10-21).
    -- The pointer goes back to the room heard, after the window's fade.
    -- Any window, not only a room's: Enter on a window's button is a real
    -- click, so after a Construction Report's CLOSE the pointer sat where
    -- that button was, and E on the Phaser Control Room heard next did
    -- nothing (VM, 2026-10-22).
    popups.on_close(function(_, cls)
        -- Not toasts and map markers: they come and go on their own, have no
        -- button, and never moved the pointer.
        cls = cls or ""
        -- A ring too: Clear Debris from a ruined room's ring said "Ruined
        -- room, removing" from the state hook and then the same again in
        -- the view line after the ring closed (firefly82, 2026-10-23, five
        -- times). The ring's focused button makes the view "other", so the
        -- view line always follows a ring and says the new state.
        if cls == "WBP_RoomManagementV2_C" or cls == "WBP_RadialMenu_C" then room_closed_at = os.clock() end
        if cls:find("Toast", 1, true) or cls:find("PoiEventWidget", 1, true) or cls:find("RoomPrompt", 1, true) then return end
        -- Not if the player has chosen another room meanwhile (select()
        -- makes a new selected table; GPT review, 2026-10-21).
        local was = selected
        ExecuteInGameThreadWithDelay(300, function()
            pcall(function()
                if selected ~= was or not M.active() then return end
                -- Not under another window the player opened meanwhile
                -- (Fable review, 2026-10-21).
                for _, wp in ipairs(popups.open_windows()) do
                    if not wp:find("WBP_PoiEventWidget_C", 1, true) and not wp:find("RoomPrompt", 1, true) then return end
                end
                local list = rooms()
                local i = index_of_selected(list)
                if i then point_at(list[i].hull) end
            end)
        end)
    end)
    -- Already made (the main menu has room buttons; a reload in the ship view).
    for cls, fn in pairs({ WBP_Button_RoomSelection_C = install_state, WBP_Sideview_InfoPanel_C = install_hover }) do
        for _, w in ipairs(FindAllOf(cls) or {}) do
            local p = w:IsValid() and path_of(w)
            if p and p:find("^/Engine/Transient%.") then pcall(fn, p) break end
        end
    end
end

return M
