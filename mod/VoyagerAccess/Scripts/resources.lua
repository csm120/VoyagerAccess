-- C (for cargo) reads the resource bar along the top of the screen, which
-- the Basic Resources tutorial points to and nothing else speaks. C is
-- unbound in the game (the game uses A D E F M Q S T W).
--
-- Each resource is an STVSingleResourceWidget named after the resource
-- (Deuterium, Duranium, ...) with CurrentResourceAmountText and CyclePreview
-- ("-24" per cycle, "-" for none). Crew and work teams show AvailableAmount
-- and TotalAmount; Cycles shows CyclesAmount, the cycles the Deuterium lasts.
-- Read 2026-10-11.

local speech = require("speech")
local screen = require("screen")

local M = {}

-- Spoken order: fuel and building materials first.
local ORDER = { "Deuterium", "Duranium", "Tritanium", "Food", "Dilithium",
    "SciencePoints", "BioNeuralGelPack", "BorgNanites" }
local NAMES = { SciencePoints = "Science points", BioNeuralGelPack = "Bio-neural gel packs",
    BorgNanites = "Borg nanites" }

local function text_of(w)
    if not (w and w:IsValid()) then return "" end
    local ok, s = pcall(function() return w:GetText():ToString() end)
    return ok and s or ""
end

local function shown_widgets(cls)
    local out = {}
    for _, w in ipairs(FindAllOf(cls) or {}) do
        local p = w:IsValid() and w:GetFullName():match("^%S+%s+(.+)$")
        if p and p:find("^/Engine/Transient%.") and screen.shown(w) then out[#out + 1] = w end
    end
    return out
end

-- Each line's resource id, for its tooltip (Enter in the list).
local ids = {}

-- Each part of the readout runs on its own: one that throws (a mode whose
-- HUD lacks a field) must not silence the rest of C (2026-11-25 review).
-- The first failure of each part is logged.
local part_failed = {}
local function part(name, fn)
    local ok, err = pcall(fn)
    if not ok and not part_failed[name] then
        part_failed[name] = true
        print("[VoyagerAccess] resources: " .. name .. " failed: " .. tostring(err) .. "\n")
    end
end

-- The warp core's integrity, laid out as the hull line: "Warp core
-- integrity 120, max 160, plus 8 per cycle", the repair only while it is
-- below full. The game gives no notice when the repair ends, so C always
-- lists it (Casey, 2026-11-28). nil without figures.
-- The hull's reasons, each { name, n } with n signed. One reason worth the
-- whole change is said by name only: "plus 6 per cycle from repairs plus 6"
-- said the 6 twice (Casey's play, 2026-11-29).
function M.hull_why(why, total)
    if #why == 1 and why[1].n == total then return why[1].name end
    local out = {}
    for _, w in ipairs(why) do
        out[#out + 1] = w.name .. (w.n > 0 and (" plus " .. w.n) or (" minus " .. -w.n))
    end
    -- "and" before the last reason, so the ear hears where the reasons end
    -- and the list position begins (Casey, 2026-11-29).
    -- No comma before it, which is English only; and a space on each side
    -- whatever the table gives: French " et" glued to the next reason
    -- ("etrepairs") and Chinese "和" did too, so the last reason stayed
    -- English (Fable and GPT reviews, 2026-11-29).
    if #out == 1 then return out[1] end
    local last = table.remove(out)
    local andw = (require("tr").word(" and "):gsub("^%s+", ""):gsub("%s+$", ""))
    return table.concat(out, ", ") .. " " .. andw .. " " .. last
end

function M.warp_core_line(now, top, rate)
    if type(now) ~= "number" or type(top) ~= "number" or top <= 0 then return nil end
    local function fig(x) return tostring(math.floor(x + 0.5)) end
    local t = "Warp core integrity " .. fig(now) .. ", max " .. fig(top)
    if now < top and type(rate) == "number" and rate > 0 then
        t = t .. ", plus " .. (math.abs(rate - math.floor(rate + 0.5)) < 0.05 and fig(rate) or string.format("%.1f", rate)) .. " per cycle"
    end
    return t
end

-- The status lines, each one item (resources, crew, fuel, energy, morale).
local function lines()
    ids = {}
    local by = {}
    part("resource widgets", function()
        for _, w in ipairs(shown_widgets("STVSingleResourceWidget")) do
            by[w:GetFName():ToString()] = w
        end
    end)
    local parts = {}
    -- Hull integrity, in the header beside morale (WBP_HullIntegrity:
    -- CurrentHullValue, HullValuePerCycle). It fell from 150 to 60 while the
    -- deflector was off and C never said so (2026-10-14).
    -- The lookups too (GPT review, 2026-11-25): a widget whose name could
    -- not be read stopped C before crew and energy.
    local okh, hull = pcall(function() return shown_widgets("WBP_HullIntegrity_C")[1] end)
    if okh and hull then
        local ok, text = pcall(function()
            local t = "Hull " .. text_of(hull.CurrentHullValue)
            -- Its maximum: the HUD's bar shows how full the hull is, and C
            -- said only the number (Casey asked, 2026-11-07). The
            -- construction manager's MaxHullIntegrityAtLastUpdate (400 with
            -- a full bar, VM).
            pcall(function()
                local m = FindFirstOf("STVConstructionManager").MaxHullIntegrityAtLastUpdate
                if type(m) == "number" and m > 0 then t = t .. ", max " .. math.floor(m + 0.5) end
            end)
            local change = text_of(hull.HullValuePerCycle)
            if change:match("^[%+%-]%d") then
                t = t .. (change:sub(1, 1) == "-" and ", minus " or ", plus ") .. change:sub(2) .. " per cycle"
            end
            -- Where the change comes from, as the hull's hover tooltip shows
            -- it: "minus 12 per cycle" with no reason left no way to tell
            -- that the offline deflector cost 15 a cycle (VM, 2026-10-17;
            -- HullDepletionMovement is the tooltip's "Deflector Offline", and
            -- it applies standing still too). Out parameters of
            -- STVConstructionManager:GetNextCycleHullChangeInfo.
            pcall(function()
                local cm = FindFirstOf("STVConstructionManager")
                local mv, ph, df, rp, cost, tm, rm, am = {}, {}, {}, {}, {}, {}, {}, {}
                cm:GetNextCycleHullChangeInfo(mv, ph, df, rp, cost, tm, rm, am)
                local why = {}
                local function add(name, n, sign)
                    n = math.floor((tonumber(n) or 0) * sign + 0.5)
                    if n ~= 0 then why[#why + 1] = { name = name, n = n } end
                end
                -- A working deflector deflects the same amount ("minus 15,
                -- deflected plus 15" once repaired), so only the rest counts.
                local offline = (tonumber(mv.HullDepletionMovement) or 0) - (tonumber(df.DeflectedHullDamage) or 0)
                add("deflector offline", math.max(offline, 0), -1)
                add("plasma storm or asteroid field", ph.HullDepletionPhenomena, -1)
                add("repairs", rp.HullRepair, 1)
                add("rooms", rm.RoomHullChange, 1)
                add(require("tr").word("Q"), am.AmusementHullChange, 1)
                -- The shown change as a signed number ("+6", "-12").
                local total = tonumber((change:match("^([%+%-]%d+)") or ""):gsub("^%+", ""), 10)
                -- "plus 6 per cycle from repairs": a bare ": repairs" sounded
                -- tacked on (Casey, 2026-11-29).
                if #why > 0 then t = t .. " from " .. M.hull_why(why, total) end
                -- Which state the Main Deflector is in (Damaged on deck 14,
                -- VM, 2026-10-17), so you know what to fix.
                if offline > 0 then
                    local st = require("ship").state_of("MainDeflector")
                    if st and st ~= "on" then t = t .. ". Main deflector " .. require("tr").lower(st) end
                end
            end)
            return t
        end)
        if ok and text ~= "Hull " then parts[#parts + 1] = text; ids[#parts] = "Hull" end
    end
    -- Only with the ship's header shown (the hull above): without the
    -- resource bar C opened a one-item list of this line and took the arrows
    -- (GPT review, 2026-11-28).
    part("warp core", function()
        if not (okh and hull) then return end
        local cm = FindFirstOf("STVConstructionManager")
        if not (cm and cm:IsValid()) then return end
        local w = M.warp_core_line(cm:GetWarpCoreIntegrity(), cm:GetMaxWarpCoreIntegrity(), cm:GetWarpCoreIntegrityRepairPerCycle())
        if w then parts[#parts + 1] = w; ids[#parts] = "WarpCoreIntegrity" end
    end)
    -- Sector Threat, a bar in the header beside the hull (WBP_ThreatLevel:
    -- Current and max, both 0 in the first sector; found from the game's
    -- widget list, 2026-10-15).
    local okt, threat = pcall(function() return shown_widgets("WBP_ThreatLevel_C")[1] end)
    if okt and threat then
        local ok, cur, max = pcall(function() return threat.Current, threat.max end)
        if ok and type(max) == "number" and max > 0 then
            parts[#parts + 1] = "Sector threat " .. cur .. " of " .. max; ids[#parts] = "ThreatLevel"
        end
    end
    -- Torpedoes, in the header beside the threat bar
    -- (WBP_TorpedoDisplay.TorpedoCount_TextBox, "38"): shown on every map
    -- and C did not say them (map parity audit, 2026-10-21).
    part("torpedoes", function()
        local torp = shown_widgets("WBP_TorpedoDisplay_C")[1]
        if torp then
            local n = text_of(torp.TorpedoCount_TextBox)
            if n:match("^%d+$") then parts[#parts + 1] = "Torpedoes " .. tonumber(n) end
        end
    end)
    -- Storage limits: events said "storage full" and C never said how much
    -- fits (State of Flux, VM, 2026-10-15). Science points (9999) have none
    -- worth saying.
    local okm, manager = pcall(FindFirstOf, "STVResourceManager")
    if not okm then manager = nil end
    for _, key in ipairs(ORDER) do
        local w = by[key]
        if w then part("resource " .. key, function()
            -- tr.word: Food
            local text = (NAMES[key] or require("tr").word(key)) .. " " .. text_of(w.CurrentResourceAmountText)
            local okc, cap = pcall(function() return manager:GetResourceCapacity(key) end)
            if okc and type(cap) == "number" and cap > 0 and cap < 9999 then
                text = text .. ", max " .. cap
                -- Full storage: the HUD's bar shows it at a glance, and more
                -- of it is lost (Casey lost 187 Deuterium to full storage
                -- and could not tell, 2026-11-07).
                local have = tonumber((text_of(w.CurrentResourceAmountText):gsub("%D", "")))
                -- tr.word: storage full
                if have and have >= cap then text = text .. ", " .. require("tr").word("storage full") end
            end
            local change = text_of(w.CyclePreview)
            if change:match("^[%+%-]%d") then
                text = text .. (change:sub(1, 1) == "-" and ", minus " or ", plus ") .. change:sub(2) .. " per cycle"
            end
            parts[#parts + 1] = text; ids[#parts] = key
        end) end
    end
    local function team(name, label, id)
        part(name, function()
            for _, w in ipairs(shown_widgets(name)) do
                parts[#parts + 1] = label .. " " .. text_of(w.AvailableAmount) .. " of " .. text_of(w.TotalAmount) .. " available"
                ids[#parts] = id
            end
        end)
    end
    team("WBP_Crew_Resource_C", require("tr").word("Crew"), "Crew")
    -- The label in the game's language here: inside "{s} {s} of {s}
    -- available" the line pass split it, and "Work teams" stayed English
    -- (German game, 2026-10-21).
    team("WBP_WorkTeams_Resource_C", require("tr").word("Work teams"))
    local cycles = by.Cycles
    -- Not cycles passed: it went 16, then 14 as Deuterium went 396, then 348
    -- at 24 a cycle, so it is how many cycles the fuel lasts.
    if cycles then part("fuel cycles", function()
        local n = text_of(cycles.CyclesAmount)
        parts[#parts + 1] = "Fuel lasts " .. n .. (n == "1" and " cycle" or " cycles"); ids[#parts] = "Cycles"
    end) end
    -- The cycles passed, under the header (WBP_HUD.WBP_PassedCycles:
    -- PassedCycle_TextBox "33" and its own label, "vergangene Zyklen" in the
    -- German game): shown on every map and C did not say it (map parity
    -- audit, 2026-10-21). The label is the game's own text, read from the
    -- widget's own tree; the zero padding (FillDigit_Text) is left out.
    part("passed cycles", function()
        local passed = shown_widgets("WBP_PassedCycles_C")[1]
        if passed then
            local n = text_of(passed.PassedCycle_TextBox)
            local label = nil
            for _, t in ipairs(screen.texts_in(passed)) do
                if not label and require("text").has_letters(t) then label = t end
            end
            -- The game's label is lower case on screen ("passed cycles"), and a
            -- line starting with it sounded cut off (VM, 2026-11-07).
            if label then label = label:gsub("^%l", string.upper) end
            if n:match("^%d+$") and label then parts[#parts + 1] = label .. " " .. tonumber(n) end
        end
    end)
    -- The rest of the strip (2026-10-11): energy (WBP_AggregateEnergy_Energy:
    -- CurrentResourceAmountText the output, UpkeepAmountText what rooms
    -- use), the battery (BatteryAmount stored, ExcessEnergyText the surplus
    -- going in) and morale (MoraleNumber, ChangeTextBlock per cycle).
    local function first(cls)
        return shown_widgets(cls)[1]
    end
    part("energy", function()
        local energy = first("WBP_AggregateEnergy_Energy_C")
        if energy then
            local use = text_of(energy.UpkeepAmountText):gsub("^%-", "")
            parts[#parts + 1] = "Energy " .. text_of(energy.CurrentResourceAmountText)
                .. (use ~= "" and (", rooms use " .. use) or ""); ids[#parts] = "Energy"
        end
    end)
    part("battery", function()
        local battery = first("WBP_AggregateEnergy_Battery_C")
        if battery then
            local excess = text_of(battery.ExcessEnergyText):gsub("^%+", "")
            parts[#parts + 1] = "Battery " .. text_of(battery.BatteryAmount)
                .. (excess:match("^%d") and (", charging " .. excess) or "")
            -- The bar's own id for it (its ResourceString, VM, 2026-10-20).
            ids[#parts] = "Batteries"
        end
    end)
    part("morale", function()
    local morale = first("WBP_Morale_03_C")
    if morale then
        -- The change per cycle is ChangeTextBlock of the bar's own
        -- HappinessWidget (USTVMoraleWidget, header dump): read there, not
        -- by searching every TextBlock in the game for its path (rule 42;
        -- the map audit found the same kind of search over every Image
        -- holding the game 55 ms, 2026-10-21).
        local change = ""
        pcall(function()
            local t = morale.HappinessWidget.ChangeTextBlock
            if t and t:IsValid() and screen.shown(t) then change = text_of(t) end
        end)
        local text = "Morale " .. text_of(morale.MoraleNumber)
        if change:match("^[%+%-]%d") then
            text = text .. (change:sub(1, 1) == "-" and ", minus " or ", plus ") .. change:sub(2) .. " per cycle"
        end
        -- The crew's conditions beside the bar, each a number by an icon
        -- (USTVMoraleWidget: SickOrInjuredWidget, HungryWidget,
        -- HomelessWidget and the others, each with MildConditionTextBlock
        -- and SevereConditionTextBlock): "3, 96, 36" on screen and C said
        -- none of them (map parity audit, 2026-10-21). Only those shown.
        local CONDITIONS = {
            { "SickOrInjuredWidget", "{n} sick or injured" }, { "SickWidget", "{n} sick" },
            { "InjuredWidget", "{n} injured" }, { "HungryWidget", "{n} hungry" },
            -- The Ex-Borg's own count: "72 homeless, 97 homeless" told
            -- them apart only by an icon (VM, 2026-10-21).
            { "HomelessWidget", "{n} homeless" }, { "HomelessWidgetExBorg", "{n} homeless Ex-Borg" },
        }
        for _, c in ipairs(CONDITIONS) do
            pcall(function()
                local w = morale[c[1]]
                if not (w and w:IsValid() and screen.shown(w)) then return end
                local mild = w.MildConditionTextBlock
                local n = (mild and mild:IsValid() and screen.shown(mild)) and text_of(mild) or ""
                if not n:match("^%d+$") then return end
                local said = ", " .. c[2]:gsub("{n}", tostring(tonumber(n)))
                local severe = w.SevereConditionTextBlock
                local m = (severe and severe:IsValid() and screen.shown(severe)) and text_of(severe) or ""
                if m:match("^%d+$") and tonumber(m) > 0 then said = said .. " (" .. tonumber(m) .. " severe)" end
                text = text .. said
            end)
        end
        parts[#parts + 1] = text; ids[#parts] = "Morale"
    end
    end)
    return parts
end

-- C opens the status as a list, one item at a time (Casey, 2026-10-11:
-- "each item on its own line"): Up and Down move, Home and End go to the
-- ends, Backspace or C again closes it.
local items, index = nil, nil
-- A details list (what the game's tooltip shows for one thing) uses the same
-- keys; back is the list it was opened from, which Backspace or Escape
-- returns to (Casey, 2026-10-19: "all the info in a list they can take
-- their time with", closed like the other lists).
local back = nil
local item_ids = nil
local in_details = false

local function say_item()
    speech.say(string.format("%s, %d of %d", items[index], index, #items), true)
end

function M.list_open()
    return items ~= nil
end

-- Opens lines as a list; title is said first.
function M.show_details(title, list)
    if #list == 0 then
        speech.say("No details here", true)
        return
    end
    back = items and { items = items, index = index } or nil
    in_details = true
    items, index = list, 1
    require("focus").park_focus()
    speech.say(title .. ".", true)
    speech.say(string.format("%s, %d of %d", items[index], index, #items), false)
end

function M.say()
    if items then
        items, back, in_details = nil, nil, false
        speech.say("Closed", true)
        -- Opening the list parked focus: a pause menu under it gets its
        -- focus back (focus.refocus_pause; Casey's play, 2026-12-14).
        pcall(function() require("focus").refocus_pause() end)
        return
    end
    -- Not over the tech tree: the list opened ("Torpedoes 0, 1 of 16") and
    -- the arrows went on moving the tree under it (firefly82, 2026-10-23).
    -- The player's choice: a full screen like the tree says so instead.
    if require("techtree").showing() then
        speech.say("Resources are not shown here", true)
        return
    end
    local parts = lines()
    if #parts == 0 then
        speech.say("Resources are not shown here", true)
        return
    end
    -- One of the mod's lists at a time: C over the open J list left the
    -- arrows moving the room list under it (firefly82, 2026-10-21).
    require("ship").list_dismiss()
    items, index = parts, 1
    item_ids = ids
    require("focus").park_focus()
    say_item()
end

-- Enter on a line of C: the game's tooltip for it as a details list
-- (Casey, 2026-10-19), what a sighted player reads hovering the bar.
-- In a details list Enter says the item again.
function M.enter()
    if in_details then return say_item() end
    local id = item_ids and item_ids[index]
    if not id then
        speech.say("No details for this line", true)
        return
    end
    local ok, list = pcall(function() return require("tooltip").resource_lines(id) end)
    if not ok then print("[VoyagerAccess] details error: " .. tostring(list) .. "\n") list = {} end
    M.show_details(items[index], list)
end

function M.step(dir)
    if items[index + dir] then index = index + dir end
    say_item()
end

function M.edge(last)
    index = last and #items or 1
    say_item()
end

-- Closed without a word when another of the mod's lists opens over it.
function M.dismiss()
    items, back, in_details = nil, nil, false
end

function M.close()
    if not items then return false end
    in_details = false
    if back then
        items, index, back = back.items, back.index, nil
        say_item()
        return true
    end
    items = nil
    speech.say("Closed", true)
    pcall(function() require("focus").refocus_pause() end)
    return true
end

-- C asks for the module each press: in Casey's game (2026-12-11) a second
-- copy of this file was loaded mid-session, C opened the start copy's list
-- and the arrows (focus.lua, require at each key) read the other, closed
-- one, so Down moved the map. What loaded it again is not known; the line
-- logged here once is for finding it.
local warned = false
function M.install()
    require("keys").on("c", function()
        local cur = require("resources")
        if cur ~= M and not warned then
            warned = true
            print("[VoyagerAccess] resources: a second copy of resources.lua is loaded\n")
        end
        return cur.say()
    end)
end

return M
