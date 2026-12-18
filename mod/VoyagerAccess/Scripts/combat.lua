-- Space combat (first met 2026-10-14 in the Val Jean test fight). The game's
-- own keys work in combat (Space pause, 1 to 6 abilities, E targeting,
-- arrows for energy), but nothing on the screen is a focusable button, and
-- the panels are numbers beside pictures. Read live:
--   * WBP_CombatMainWidget: PlayerView and EnemyView (ShipNameText,
--     T_HullIntegrity "240 / 400", Shield_Front/Back/Left/Right.TXT_SHIELD),
--     txt_selectedManeuver ("ATTACK  //"), FireControlWidget.CT_TorpedoAmmo,
--     WBP_CombatObjectives.EndingConditionText, and WBP_InfoPanel's
--     button_open_radial (a plain Button: ORDERS, which opens the order
--     wheel, a WBP_RadialMenu);
--   * WBP_SubsystemResponsive, one per subsystem of both ships, top-level
--     widgets: SubsystemNameText, CurrentHealth, MaxHealth, MySubsystem
--     (its outer is the ship actor);
--   * the wheel's Offensive Actions page: WBP_RadialButtonCombatOffensive,
--     icon only, with hoverText ("Weapons") and hp ("30").

local screen = require("screen")
local speech = require("speech")

local M = {}

local function path_of(o)
    return o:GetFullName():match("^%S+%s+(.+)$")
end

local function live(o)
    return o and o:IsValid() and o:GetFullName():find(" /Engine/Transient.", 1, true) ~= nil
end

local function text_of(w)
    if not (w and w:IsValid()) then return "" end
    local ok, s = pcall(function() return w:GetText():ToString() end)
    return ok and s or ""
end

local function plain(s)
    s = require("text").prep(s)  -- icons beside numbers, list line breaks (text.lua)
    return (s:gsub("<[^>]*>", ""):gsub("[ \t\r\n\f\v]+", " "):gsub("^ ", ""):gsub(" $", ""))
end

-- The combat screens the game has made (popups.on_widget, in M.install),
-- path -> true; a gone one is forgotten. main() runs on every focus look
-- and every arrow key, also far from any battle, and searched every object
-- for WBP_CombatMainWidget_C each time (2026-10-25).
-- The value is true, or the os.clock() of the first failed lookup in a row.
-- One failed lookup used to drop the screen for good: Casey's battle setup
-- of 2026-12-17, made under a loading screen, was forgotten while it stayed
-- on screen, "Prepare for combat" never came and focus held every slot line
-- (tests/test_lua_combat_screen_kept.py). It is dropped after MADE_GRACE s.
local made = {}
local MADE_GRACE = 30
local function made_lookup(p)
    local w = StaticFindObject(p)
    if w and w:IsValid() then
        made[p] = true
        return w
    end
    local since = made[p]
    if since == true then
        made[p] = os.clock()
    elseif os.clock() - since > MADE_GRACE then
        made[p] = nil
    end
    return nil
end
local function main()
    for p in pairs(made) do
        local w = made_lookup(p)
        if w and live(w) and screen.shown(w) then return w end
    end
    return nil
end

-- The combat screens the game has made and still has, shown or not
-- (awaymission.lua: the battle's hero setup inside one).
function M.screens()
    local out = {}
    for p in pairs(made) do
        local w = made_lookup(p)
        if w then out[#out + 1] = w end
    end
    return out
end

-- A combat screen seen in a focus path (focus.lua): one the list never got,
-- or dropped, is known again.
function M.note_screen(path)
    local p = type(path) == "string" and path:match("^(.-WBP_CombatMainWidget_C_%d+)%.")
    if p and made[p] ~= true then made[p] = true end
end

-- The combat screen is up at all, the hero setup included (system.lua keeps
-- travel lines quiet over it; VM, 2026-10-14).
function M.screen_up()
    return main() ~= nil
end

-- In battle: the combat screen is up and the hero setup before it is gone.
-- A panel of the combat widget on screen; the whole check guarded, since
-- a stale widget's IsValid can throw and stopped the battle poll (GPT
-- review, 2026-11-25).
local function panel_up(w, field)
    local ok, up = pcall(function()
        local x = w[field]
        return x ~= nil and x:IsValid() and screen.shown(x) and true or false
    end)
    return ok and up
end

function M.active()
    local w = main()
    if not w then return false end
    if panel_up(w, "HeroLoadout") then return false end
    -- Auto Resolve's window replaces the setup; the battle panels behind it
    -- hold placeholders ("Target: U.S.S. Voyager", "X torpedoes", VM,
    -- 2026-10-16).
    if panel_up(w, "AutoResolveWidget") then return false end
    -- Over once the result is up (the target kept being read after it).
    if panel_up(w, "CombatResultView") then return false end
    return true
end

local function title(s)
    return (require("text").title(s):gsub("U%.s%.s%.", "U.S.S."))
end

local function shields(view)
    local vals = {}
    -- Named as the order wheel names them (Defend Bow, Aft, Port, Starboard).
    local WORD = { Front = "bow", Back = "aft", Left = "port", Right = "starboard" }
    for _, side in ipairs({ "Front", "Back", "Left", "Right" }) do
        local ok, w = pcall(function() return view["Shield_" .. side] end)
        local v = ok and w and w:IsValid() and plain(text_of(w.TXT_SHIELD)) or ""
        -- tr.word: bow | aft | port
        if v ~= "" then vals[#vals + 1] = { side = require("tr").word(WORD[side]), v = v } end
    end
    if #vals == 0 then return nil end
    local same = true
    for _, s in ipairs(vals) do if s.v ~= vals[1].v then same = false end end
    if same then return "shields " .. vals[1].v .. " on every side" end
    local out = {}
    for _, s in ipairs(vals) do out[#out + 1] = s.side .. " " .. s.v end
    return "shields " .. table.concat(out, ", ")
end

-- The widget above w, crossing from a widget tree to the widget that owns it.
local USER_WIDGET = nil
local function up_one(w)
    local parent = w:GetParent()
    if parent and parent:IsValid() then return parent end
    USER_WIDGET = USER_WIDGET or StaticFindObject("/Script/UMG.UserWidget")
    local tree = w:GetOuter()
    local owner = tree and tree:IsValid() and tree:GetOuter()
    if owner and owner:IsValid() and owner:IsA(USER_WIDGET) then return owner end
    return nil
end

-- The subsystem lines shown inside a ship panel (PlayerView or EnemyView).
-- The panel's own widgets, not the ship actors: the enemy panel follows the
-- target, and an allied Maquis ship also had subsystems in the Kazon fight
-- (2026-10-14). The subsystem object is checked valid before it is used:
-- reading one the battle had destroyed (the Val Jean's shield generator)
-- stopped the mod's Lua (2026-10-14).
local function panel_subsystems(view)
    if not (view and view:IsValid()) then return nil end
    local target = path_of(view)
    local out = {}
    for _, x in ipairs(FindAllOf("WBP_SubsystemResponsive_C") or {}) do
        if live(x) then
            pcall(function()
                local node, inside = x, false
                for _ = 1, 40 do
                    node = up_one(node)
                    if not node then break end
                    if path_of(node) == target then inside = true break end
                end
                if not inside then return end
                local s = x.MySubsystem
                if not (s and s:IsValid()) then return end
                local line = M.subsystem_text(x)
                if line then out[#out + 1] = line end
            end)
        end
    end
    return #out > 0 and out or nil
end

-- One subsystem: "Shields 40 of 100", and ", repairing" while the game
-- shows its SubsystemRepairImage (visual state review, 2026-11-25).
function M.subsystem_text(x)
    local name = plain(text_of(x.SubsystemNameText))
    if name == "" then return nil end
    local cur, max = math.floor((x.CurrentHealth or 0) + 0.5), math.floor((x.MaxHealth or 0) + 0.5)
    local line = string.format("%s %d of %d", name, cur, max)
    local ok, fix = pcall(function()
        local i = x.SubsystemRepairImage
        return i ~= nil and i:IsValid() and screen.shown(i) and true or false
    end)
    if ok and fix then line = line .. ", " .. require("tr").word("repairing") end
    return line
end

local function ship_line(view, subs)
    if not (view and view:IsValid()) then return nil end
    local parts = { title(plain(text_of(view.ShipNameText))) }
    local hull = plain(text_of(view.T_HullIntegrity)):gsub("%s*/%s*", " of ")
    if hull ~= "" then parts[#parts + 1] = require("tr").fill("hull {s}", hull) end
    local sh = shields(view)
    if sh then parts[#parts + 1] = sh end
    if subs then parts[#parts + 1] = table.concat(subs, ", ") end
    return table.concat(parts, ", ")
end

function M.objective()
    local w = main()
    if not w then return nil end
    -- The demo's goal is EndingConditionText; a Q Trial battle's is
    -- OptionalConditionText ("Defeat the enemy"), and O said "No objective
    -- shown" (VM, 2026-10-14). All three, in that order, when shown.
    local out = {}
    for _, name in ipairs({ "EndingConditionText", "RequiredConditionText", "OptionalConditionText" }) do
        local ok, t = pcall(function() return w.WBP_CombatObjectives[name] end)
        if ok and t and t:IsValid() and screen.shown(t) then
            local s = plain(text_of(t))
            if s ~= "" then out[#out + 1] = s end
        end
    end
    -- The demo's EndingConditionText was read without a shown check.
    if #out == 0 then
        local ok, t = pcall(function() return w.WBP_CombatObjectives.EndingConditionText end)
        local s = ok and plain(text_of(t)) or ""
        if s ~= "" then out[1] = s end
    end
    return #out > 0 and table.concat(out, ". ") or nil
end

-- tr.fill: the line pass leaves a template this short alone, so "bereit in
-- 1 second" was said in German (firefly82's review, 2026-10-23).
local function seconds(t)
    local n = math.ceil(t)
    return require("tr").fill(n == 1 and "{n} second" or "{n} seconds", n)
end

-- The heroes' abilities on keys 1 to 3 (WBP_ExtAbility: Index, Ability
-- with AbilityName, HeroID, CooldownLeft, ActiveTimeLeft), seen
-- 2026-10-14 as Evasive Maneuver, Rousing Speech, Phaser Double Damage.
-- short (K): key, ability and state only, no hero; I twice was too long to
-- listen through for the keys, and arrows in battle are the game's energy
-- keys, which end a pause (Casey, 2026-10-29).
-- One ability per key: a slot whose hero was swapped in the setup kept the
-- old hero's widget, and K said "3, Cloaking Prototype ... 3, Instant
-- Shield Recharge, ready in 26 seconds", the second never moving (Casey's
-- play, 2026-11-08). The one on screen wins, else the newer widget (object
-- numbers count down). items: { i, shown, num, text }, returned by key.
function M.one_per_key(items)
    local best = {}
    for _, it in ipairs(items) do
        local b = best[it.i]
        if not b then best[it.i] = it
        elseif (it.shown and not b.shown)
            or (it.shown == b.shown and (it.num or 0) < (b.num or 0)) then
            best[it.i] = it
        end
    end
    local out = {}
    for _, it in pairs(best) do out[#out + 1] = it end
    table.sort(out, function(a, b) return a.i < b.i end)
    return out
end

-- K's order (Casey, 2026-11-27: "the order of when they will be
-- available"): ready (rank 0) by key, then cooling down (1) soonest first,
-- then in use (2) shortest left first, then unavailable (3). Each item has
-- i (slot), rank and t (seconds left); ties keep key order.
function M.ready_order(items)
    local out = {}
    for _, it in ipairs(items) do out[#out + 1] = it end
    table.sort(out, function(a, b)
        if a.rank ~= b.rank then return a.rank < b.rank end
        if a.rank ~= 0 and a.t ~= b.t then return a.t < b.t end
        return a.i < b.i
    end)
    return out
end

-- An ability the game draws as unavailable: WBP_ExtAbility's
-- Disabled_Indicator or SubsystemDisabled_Indicator (the ability's
-- Disabled and SubsystemDisabled states, ESTVSpaceCombatExtAbilityState).
-- The timers alone said "ready" for one whose subsystem was down (visual
-- state review, 2026-11-25). nil when neither is shown.
local function unavailable(x)
    local screen = require("screen")
    local function on(name)
        local ok, v = pcall(function()
            local i = x[name]
            return i ~= nil and i:IsValid() and screen.shown(i) and true or false
        end)
        return ok and v
    end
    local tr = require("tr")
    if on("SubsystemDisabled_Indicator") then return tr.word("unavailable") .. ", " .. tr.word("subsystem down") end
    if on("Disabled_Indicator") then return tr.word("unavailable") end
    return nil
end

function M.abilities(short)
    local list = {}
    -- Not checked as shown: screen.shown said no while they were on screen.
    for _, x in ipairs(FindAllOf("WBP_ExtAbility_C") or {}) do
        if live(x) then
            pcall(function()
                local ab = x.Ability
                if not (ab and ab:IsValid()) then return end
                local name = plain(ab.AbilityName:ToString())
                -- The game's own name: the id read "Seven Borg" for Seven
                -- of Nine and "Torres" for B'Elanna (VM, 2026-10-17).
                local hero = require("events").hero_name(ab.HeroID:ToString())
                local state = "ready"
                local rank, t = 0, 0
                if (ab.ActiveTimeLeft or 0) > 0 then
                    state = "active, " .. seconds(ab.ActiveTimeLeft) .. " left"
                    rank, t = 2, ab.ActiveTimeLeft
                elseif (ab.CooldownLeft or 0) > 0 then
                    -- Disabled while cooling down: both, the disabled first
                    -- (GPT review, 2026-11-25: "ready in 12 seconds" alone).
                    local u = unavailable(x)
                    state = (u and (u .. ", ") or "") .. "ready in " .. seconds(ab.CooldownLeft)
                    rank, t = u and 3 or 1, ab.CooldownLeft
                else
                    local u = unavailable(x)
                    if u then state, rank = u, 3 end
                end
                local okv, vis = pcall(function() return require("screen").shown(x) end)
                local num = tonumber(x:GetFullName():match("_(%d+)$")) or 0
                list[#list + 1] = { i = x.Index, num = num, rank = rank, t = t, key = x.Index .. "|" .. name .. "|" .. hero, shown = okv and vis,
                    text = short and string.format("%d, %s, %s", x.Index + 1, name, state)
                        or string.format("%d, %s, %s, %s", x.Index + 1, name, hero, state) }
            end)
        end
    end
    table.sort(list, function(a, b) return a.i < b.i end)
    -- With one hero for three slots, all three ability widgets held Harry
    -- Kim's: "1, Shield Hacking, Harry Kim" three times (Culluh battle,
    -- VM, 2026-10-16). One line per text.
    -- And by slot, ability and hero, not the whole line: two widgets for
    -- slot 3 gave "Holographic Distraction, The Doctor, ready in 2 seconds"
    -- and "... ready in 15 seconds" (bio-ship battle, VM, 2026-10-17). The
    -- one on screen wins.
    do
        local seen, kept = {}, {}
        for _, it in ipairs(list) do
            local k = seen[it.key]
            if not k then
                seen[it.key] = #kept + 1
                kept[#kept + 1] = it
            elseif it.shown and not kept[k].shown then
                kept[k] = it
            end
        end
        list = kept
    end
    list = M.one_per_key(list)
    if short then list = M.ready_order(list) end
    local out = {}
    for _, it in ipairs(list) do out[#out + 1] = it.text end
    if short then return #out > 0 and (table.concat(out, ". ") .. ".") or nil end
    return #out > 0 and ("Abilities: " .. table.concat(out, "; ")) or nil
end

-- K: the abilities with their keys, nothing else.
function M.say_abilities()
    if not M.active() then
        speech.say("Abilities are read in battle.", true)
        return
    end
    local s = M.abilities(true)
    speech.say(s or "No abilities in this battle.", true)
end

-- "Combat is paused! Complete Tutorial Steps to Continue" (or "Toggle
-- Pause"): TextBlock and TextBlock_1 in the combat window's own tree.
-- The message the game's last pause event named (ESTVCombatPauseState),
-- set by the pause hook below; nil until the first one.
local pause_message = nil
local hint_text = "Toggle Pause"   -- the key hint's text; learned in the game's language
-- A value of ESTVCombatPauseState by its name, from the game's enum.
local pause_states = nil
local function pause_state(name)
    if not pause_states then
        pause_states = {}
        pcall(function()
            StaticFindObject("/Script/STVoyager.ESTVCombatPauseState"):ForEachName(function(n, v)
                local s = n:ToString()
                pause_states[s:match("::(.+)$") or s] = v
            end)
        end)
    end
    return pause_states[name]
end

function M.paused_text(w)
    w = w or main()
    if not w then return nil end
    -- The full game names them TextBlock_69 and CombatPauseText, the demo
    -- TextBlock and TextBlock_1 (VM, 2026-10-14: a Q Trial battle paused
    -- without a word). Searching every TextBlock in the game for them took
    -- 26 to 31 ms and 5.3 MB twice a second in battle, the size of hitch
    -- that swallows key taps (firefly82's measurements, 2026-10-23). Only
    -- CombatPauseText is a field; the heading is in the box two levels up
    -- (VerticalBox_163: TextBlock_69, then CombatPauseText's row; VM,
    -- 2026-10-23), so it is read from there.
    local by = {}
    -- "Combat is paused" is English only; in another language the
    -- heading's own name decides (outside review, 2026-10-17).
    local function heading(t, name)
        if not (t and t:IsValid() and t:IsA(StaticFindObject("/Script/UMG.TextBlock")) and screen.shown(t)) then return end
        local s = plain(text_of(t))
        if s ~= "" and (s:lower():find("^combat is paused") or ((name == "TextBlock_69" or name == "TextBlock") and not require("language").english())) then
            by.head = by.head or s
        end
    end
    local okd, d = pcall(function() return w.CombatPauseText end)
    if okd and d and d:IsValid() then
        if screen.shown(d) then
            local s = plain(text_of(d))
            if s ~= "" then by.detail = s end
        end
        pcall(function()
            local box = d:GetParent():GetParent()
            for i = 0, box:GetChildrenCount() - 1 do
                local c = box:GetChildAt(i)
                heading(c, c:GetFName():ToString())
            end
        end)
    else
        -- No field (the demo): the window's own tree, as before.
        local prefix = path_of(w) .. "."
        for _, t in ipairs(FindAllOf("TextBlock") or {}) do
            local tp = t:IsValid() and path_of(t)
            if tp and tp:sub(1, #prefix) == prefix then
                local name = tp:sub(#prefix + 1):match("^WidgetTree_%d+%.([%w_]+)$")
                if name and screen.shown(t) then
                    local s = plain(text_of(t))
                    if s ~= "" and (name == "TextBlock_1" or name == "CombatPauseText") then by.detail = s
                    else heading(t, name) end
                end
            end
        end
    end
    if not by.head then return nil end
    local s = by.head:gsub("!$", "")
    -- The line under the heading is the key hint ("Toggle Pause", German
    -- "Pause umschalten") or a message the game puts there instead ("Finish
    -- all tutorial steps to continue"). Which one, the game's pause event
    -- says: OnCombatPauseChanged's OverwritePauseMessage
    -- (ESTVCombatPauseState). The player's own Space came with None (0)
    -- every time, the hint on screen (battle of 2026-10-24); Tutorial,
    -- Offensive, Defensive and ChooseTarget name a message of their own. It
    -- was decided on the English words, so every other language heard the
    -- key hint on each pause. Not known yet (no pause event so far): said,
    -- as the screen shows it.
    local hint = pause_message ~= nil and (pause_message == pause_state("None") or pause_message == pause_state("TogglePause"))
    -- The field's text on such a pause is the key hint in the game's
    -- language; it is left out wherever it shows again. With Defensive (2)
    -- the game kept "Toggle Pause" in the field and it was said (VM, an
    -- enemy destroyed, 2026-10-24; firefly82's open point 6).
    if hint and by.detail then hint_text = by.detail end
    if by.detail and by.detail == hint_text then hint = true end
    if by.detail and not hint then
        s = s .. ". " .. by.detail
    end
    return s
end

-- The target's place in the enemy list, "2 of 3" (Casey, 2026-11-30: "when
-- tabbing through ships it would be helpful to hear 1 of 1, 1 of 2").
-- rows: { i = screen order, name, selected }. The ship's name decides when
-- it is unique (the targeted mark can lag a tick behind the game's target
-- event); otherwise the targeted mark among those of that name, or the mark
-- alone. nil when there is no list.
function M.position_of(rows, name)
    local list = {}
    for _, r in ipairs(rows) do list[#list + 1] = r end
    if #list == 0 then return nil end
    table.sort(list, function(a, b) return a.i < b.i end)
    local named, marked = {}, nil
    for k, r in ipairs(list) do
        if r.name == name then named[#named + 1] = k end
        if r.selected then marked = k end
    end
    local at = nil
    if #named == 1 then at = named[1]
    elseif #named > 1 then
        for _, k in ipairs(named) do if list[k].selected then at = k end end
    else at = marked end
    if not at then return nil end
    return at .. " of " .. #list
end

-- The rows of the enemy list as shown, for position_of. By name through the
-- widget tree (rooms.parts_of), not the entry's Blueprint fields.
local function target_rows()
    local rows = {}
    for _, e in ipairs(FindAllOf("WBP_TGT_ENTRY_C") or {}) do
        if live(e) and screen.shown(e) then
            pcall(function()
                local p = require("rooms").parts_of(e)
                local n = title(plain(text_of(p.TGT_Name)))
                if n == "" then return end
                local i = 0
                pcall(function() i = e:GetParent():GetChildIndex(e) end)
                rows[#rows + 1] = { i = i, name = n, selected = p.selected_border ~= nil }
            end)
        end
    end
    return rows
end

-- The enemy list beside the target panel (WBP_TGT_ENTRY: TGT_Name, and
-- selected_border on the targeted one), e.g. the Kazon Carrier with Support
-- Vessels Alpha and Beta. Tab moves the target through it.
-- An enemy ship destroyed (Casey's play, 2026-12-08: a Borg Probe went from
-- "hull 10%" to gone without a word and the target moved on; the game's
-- "An enemy ship has been destroyed" banner never showed). The game's
-- enemy list entry runs its Blueprint event setDestroyed and shows a cross;
-- hooked on WBP_TGT_ENTRY_C (ensure_destroyed_hook). Said once per entry,
-- with the ship's name from the entry; the ship stays in the list and its
-- count, named "destroyed", as the cross shows it (Casey, 2026-12-08).
-- The entry is read in the hook itself and only its path and name are kept
-- (GPT and Fable reviews: the widget can go with the last kill's result).
-- Not during Auto Resolve or over the result (M.active() false then).
-- Fled and surrendered the same way (Casey, 2026-12-08: "Kazon Carrier
-- fled" by name): setFled and setSurrender show the same flag with the same
-- tint (cooked Blueprint), so only the event says which; the I list takes
-- its word from it (M.flag_kind).
M.destroyed_paths = {}   -- entry path .. "|" .. kind -> true; say-once only, cleared when a battle ends
M.destroyed_names = {}   -- ship name -> when its destroyed line was said; its hull 0% is left out
M.flag_kind = {}         -- entry path -> "fled" or "surrendered", from the event
-- One allowance per named line, each with its own time (GPT re-review: one
-- shared time let an old kill's allowance outlive its 5 s), per kind, and
-- one answer per toast showing (toast path -> { text, answer }), shared by
-- popups and the banner reader and dropped when the toast leaves the screen.
local destroyed_owed = { destroyed = {}, fled = {}, surrendered = {} }
local destroyed_answer = {}
-- "Enemy shields destroyed, Captain." once per ship (Casey, 2026-12-08: it
-- came four times in one fight). The banner names no ship: the ship is the
-- one in the target panel when it shows (M.enemy_view_id, milestones_poll).
local shields_said = {}   -- enemy combatant id -> when its banner was first said
-- At a battle's end only the answers go: a kill's allowance runs out by
-- itself after 5 s, and the final kill's toast can be read after the result
-- view ended the battle (Fable final re-review).
function M.destroyed_reset()
    destroyed_answer = {}
    shields_said = {}
end
-- popups reads the toast window (…WBP_Toast_Notification_1), the banner
-- reader its WBP_Toast_Receive_C inside: one key for both, the path up to
-- the Toast_Notification widget when it is in the path.
local function toast_key(p)
    if not p then return "?" end
    return p:match("^(.-Toast_Notification[_%w]*)") or p
end
function M.destroyed_toast_gone(p)
    destroyed_answer[toast_key(p)] = nil
end
-- kind: "destroyed" (default), "fled" or "surrendered".
function M.destroyed_event(e, kind)
    kind = kind or "destroyed"
    if not destroyed_owed[kind] then return end
    if not (e and e:IsValid()) then return end
    local oka, up = pcall(M.active)
    if not (oka and up) then return end
    local p = path_of(e)
    if not p or M.destroyed_paths[p .. "|" .. kind] then return end
    local name = ""
    pcall(function() name = title(plain(text_of(require("rooms").parts_of(e).TGT_Name))) end)
    if name == "" then return end
    M.destroyed_paths[p .. "|" .. kind] = true
    if kind == "destroyed" then M.destroyed_names[name] = os.clock() else M.flag_kind[p] = kind end
    -- tr.word: {s} destroyed | {s} fled | {s} surrendered
    local line = require("tr").fill("{s} " .. kind, name)
    print("[VoyagerAccess] combat: " .. kind .. " " .. name .. "\n")
    table.insert(destroyed_owed[kind], os.clock())
    -- Said after the hook returns, with strings only, as the other hooks do
    -- (Fable re-review). Two ships of the same name destroyed together are
    -- two lines: speech drops a queued line the same as the last, or the end
    -- of the last, within 2 to 3 s (GPT reviews); forget_last lets this one
    -- through. Built with tr.fill already, so not translated again.
    ExecuteInGameThread(function()
        pcall(speech.forget_last, line)
        speech.say(line, false, true)
    end)
end
-- The game's own "An enemy ship has been destroyed, Captain." after a named
-- line: left out, one toast per named kill within 5 s (both reviews: two
-- lines for one kill). The toast stays as the fallback when no line was
-- said. Compared with the game's text in the game's language (tr table).
-- p: the toast's path; the same showing gets the same answer on a retried
-- read. Called when a reader first sees the toast, not after its delay.
local TOASTS = {
    destroyed = "An enemy ship has been destroyed, Captain.",
    fled = "An enemy ship has fled combat, Captain.",
    surrendered = "An enemy ship has surrendered, Captain.",
}
-- The kind of the game's own outcome toast s, or nil.
function M.outcome_kind(s)
    local tr = require("tr")
    for kind, text in pairs(TOASTS) do
        if s == tr.word(text) then return kind end
    end
    return nil
end
function M.is_destroyed_toast(s)
    return M.outcome_kind(s) ~= nil
end
function M.is_shields_toast(s)
    return s == require("tr").word("Enemy shields destroyed, Captain.")
end
-- True: leave the toast out. The outcome toasts after a named line, and the
-- shields banner after its first showing for the targeted ship.
-- again: a cached "no" is looked at once more (the toast seen a tick before
-- setDestroyed ran; Fable final re-review).
function M.destroyed_toast(s, p, again)
    -- The shields banner by time, not by showing: a later showing came with
    -- the toast never seen leaving and got the first one's cached answer
    -- (VM, 2026-12-08). Both readers ask within a second of each other, so
    -- asks within 2 s of the ship's first count as that one showing.
    if M.is_shields_toast(s) then
        -- Another text on this toast: an outcome's cached answer is over (GPT
        -- review, 2026-12-09: a second flee after a shields banner on the
        -- reused toast kept the first flee's "leave it out").
        destroyed_answer[toast_key(p)] = nil
        local id = M.enemy_view_id
        if not id then return false end
        local now = os.clock()
        if not shields_said[id] then shields_said[id] = now return false end
        return now - shields_said[id] >= 2
    end
    local key = toast_key(p)
    local a = destroyed_answer[key]
    -- An answer older than 5 s is another showing the close of which was
    -- never seen (the reused toast; GPT review, 2026-12-09).
    if a and a.text == s and os.clock() - (a.t or 0) <= 5 and not (again and not a.answer) then return a.answer end
    local answer = false
    local kind = M.outcome_kind(s)
    if kind then
        local owed = destroyed_owed[kind]
        local now = os.clock()
        while owed[1] and now - owed[1] > 5 do table.remove(owed, 1) end
        if owed[1] then
            table.remove(owed, 1)
            answer = true
        end
    end
    destroyed_answer[key] = { text = s, answer = answer, t = os.clock() }
    return answer
end

function M.enemies()
    local names = {}
    for _, e in ipairs(FindAllOf("WBP_TGT_ENTRY_C") or {}) do
        if live(e) and screen.shown(e) then
            pcall(function()
                -- By name through the tree, as target_rows (Fable review).
                local p = require("rooms").parts_of(e)
                local n = plain(text_of(p.TGT_Name))
                if n == "" then return end
                if p.selected_border then n = n .. ", targeted" end
                -- A ship that gave up keeps its line with a flag beside it;
                -- the flag is always "shown" and only its opacity says so
                -- (1 surrendered or fled, 0 fighting; Jabin's fleet, VM,
                -- 2026-10-28). Which one only the event says (M.flag_kind);
                -- with no event heard, both words.
                -- tr.word: surrendered | fled | surrendered or fled
                local okf, fo = pcall(function() local f = p.Flag or p.FLAG; return f:GetRenderOpacity() end)
                if okf and type(fo) == "number" and fo > 0.5 then
                    n = n .. ", " .. require("tr").word(M.flag_kind[path_of(e) or ""] or "surrendered or fled")
                end
                -- Crossed out: setDestroyed sets the CROSS overlay's opacity
                -- to 1 (0 for fled and surrendered; GPT, from the cooked
                -- Blueprint). Read each time, as the flag, not from the event.
                local okx, xo = pcall(function() return p.CROSS:GetRenderOpacity() end)
                if okx and type(xo) == "number" and xo > 0.5 then n = n .. ", " .. require("tr").word("destroyed") end
                names[#names + 1] = n
            end)
        end
    end
    if #names < 2 then return nil end
    return "Enemies: " .. table.concat(names, "; ")
end

-- The torpedoes left ("4 torpedoes"). With a damaged Torpedo Launch Bay the
-- counter keeps its placeholder "X" ("X torpedoes", Q Trial, VM, 2026-10-16).
local function torpedoes(w)
    local okt, ammo = pcall(function() return plain(text_of(w.FireControlWidget.CT_TorpedoAmmo)) end)
    if not (okt and ammo ~= "") then return nil end
    local n = ammo:match("^%d+$")
    return n and (n .. (n == "1" and " torpedo" or " torpedoes")) or "no torpedoes"
end

-- "1,240 / 2,400" (or German "1.240 / 2.400", or a no-break space) as two
-- numbers: grouping between digits is dropped first, or a hull of 1,000 or
-- more read "hull 12000%" (Fable review, 2026-11-10).
local function hull_numbers(s)
    s = s:gsub("([0-9])\194\160([0-9][0-9][0-9])", "%1%2"):gsub("([0-9])\226\128\175([0-9][0-9][0-9])", "%1%2")
    for _ = 1, 3 do
        s = s:gsub("([0-9])[,%. ']([0-9][0-9][0-9])%f[^0-9]", "%1%2")
    end
    return s:match("([0-9]+)[ \t]*/[ \t]*([0-9]+)")
end

-- A ship's name and hull as a percentage ("Voyager, hull 97%"), for the
-- short I.
local function brief_ship(view)
    if not (view and view:IsValid()) then return nil end
    local name = title(plain(text_of(view.ShipNameText)))
    if name == "" then return nil end
    local hull = plain(text_of(view.T_HullIntegrity))
    local cur, max = hull_numbers(hull)
    if cur and tonumber(max) > 0 then
        hull = math.floor(tonumber(cur) * 100 / tonumber(max) + 0.5) .. "%"
    else
        hull = hull:gsub("%s*/%s*", " of ")
    end
    if hull == "" then return name end
    return name .. ", " .. require("tr").fill("hull {s}", hull)
end

-- I in combat: the short readout, both hulls, the order, torpedoes and a
-- pause; I
-- twice gives status() (Casey, 2026-10-28: the full one was over 100 words,
-- too long in the middle of a fight).
function M.brief()
    local w = main()
    if not w then return nil end
    local parts = {}
    local mine = brief_ship(w.PlayerView)
    if mine then parts[#parts + 1] = mine end
    local theirs = brief_ship(w.EnemyView)
    if theirs then parts[#parts + 1] = "Target: " .. theirs end
    local order = plain(text_of(w.txt_selectedManeuver)):gsub("%s*/+%s*$", ""):gsub("%s*/+%s*", ", ")
    local SIDES = { Right = "starboard", Left = "port", Front = "bow", Back = "aft", Rear = "aft" }
    order = order:gsub(", (%a+)$", function(s) return SIDES[s] and (", " .. require("tr").word(SIDES[s])) or nil end)
    if order ~= "" then parts[#parts + 1] = "Order: " .. title(order) end
    local torps = torpedoes(w)
    if torps then parts[#parts + 1] = torps end
    local paused = M.paused_text(w)
    -- A tutorial's step holding the battle shows no pause text.
    if not paused and M.tutorial_held() then paused = "Combat stays paused until you do the tutorial's step" end
    if paused then parts[#parts + 1] = paused end
    if require("hints").fresh("i_combat") then parts[#parts + 1] = "I again for details" end
    if #parts == 0 then return nil end
    for i, s in ipairs(parts) do parts[i] = s:gsub("%.%s*$", "") end
    return table.concat(parts, ". ") .. "."
end

-- I twice in combat: both ships, the current order, torpedoes and the goal.
function M.status()
    local w = main()
    if not w then return nil end
    local parts = {}
    local mine = ship_line(w.PlayerView, panel_subsystems(w.PlayerView))
    if mine then parts[#parts + 1] = mine end
    local theirs = ship_line(w.EnemyView, panel_subsystems(w.EnemyView))
    if theirs then parts[#parts + 1] = "Target: " .. theirs end
    local enemies = M.enemies()
    if enemies then parts[#parts + 1] = enemies end
    -- A recruited ally fights too: the screen shows its name and a hull bar
    -- under the objective (WBP_AllyHealth), and I left it out (Maquis
    -- Raider, Q Trial, VM, 2026-10-18).
    pcall(function()
        for _, a in ipairs(FindAllOf("WBP_AllyHealth_C") or {}) do
            if a:IsValid() and screen.shown(a) then
                local name = ""
                local ap = path_of(a) .. "."
                for _, cls in ipairs({ "TextBlock", "CommonTextBlock" }) do
                    for _, t in ipairs(FindAllOf(cls) or {}) do
                        local tp = t:IsValid() and path_of(t)
                        if tp and tp:sub(1, #ap) == ap and tp:find("%.ShipNameText$") then name = plain(text_of(t)) end
                    end
                end
                local pct = a.IntegrityBarProgress
                if name ~= "" then
                    parts[#parts + 1] = "Ally: " .. name .. (type(pct) == "number" and (", " .. require("tr").fill("hull {s}", math.floor(pct * 100 + 0.5) .. "%")) or "")
                end
            end
        end
    end)
    local order = plain(text_of(w.txt_selectedManeuver)):gsub("%s*/+%s*$", ""):gsub("%s*/+%s*", ", ")
    -- "ATTACK // Right": the side as bow, aft, port or starboard, as the
    -- shields are read (VM, 2026-10-14).
    local SIDES = { Right = "starboard", Left = "port", Front = "bow", Back = "aft", Rear = "aft" }
    order = order:gsub(", (%a+)$", function(s) return SIDES[s] and (", " .. require("tr").word(SIDES[s])) or nil end)
    if order ~= "" then parts[#parts + 1] = "Order: " .. title(order) end
    local torps = torpedoes(w)
    if torps then parts[#parts + 1] = torps end
    local abilities = M.abilities()
    if abilities then parts[#parts + 1] = abilities end
    local nrg = M.energy_text()
    if nrg then parts[#parts + 1] = nrg end
    local goal = M.objective()
    if goal then parts[#parts + 1] = "Goal: " .. goal end
    local paused = M.paused_text(w)
    -- A tutorial's step holding the battle shows no pause text.
    if not paused and M.tutorial_held() then paused = "Combat stays paused until you do the tutorial's step" end
    if paused then parts[#parts + 1] = paused end
    for i, s in ipairs(parts) do parts[i] = s:gsub("%.%s*$", "") end
    return table.concat(parts, ". ") .. "."
end

-- A repair item says only the system's health ("Repair Weapons, health
-- 20"); the player's panel has its maximum ("Weapons 20 of 25"). The names
-- differ a little ("Repair Engine", "Engines"), so they are matched by start.
-- Whose subsystem a "Subsystem Destroyed: Weapons" toast means: the toast
-- does not say, and it was Voyager's (Q Trial, VM, 2026-10-16). The ship
-- whose panel shows that subsystem at 0, Voyager first; nil if neither.
-- With low set ("Subsystem HP low: Shields", VM, 2026-10-16), the ship
-- whose matching subsystem is lower as a share of its maximum.
function M.destroyed_owner(sys, low)
    local w = main()
    if not w then return nil end
    local best, best_share = nil, math.huge
    for _, view in ipairs({ w.PlayerView, w.EnemyView }) do
        for _, s in ipairs(panel_subsystems(view) or {}) do
            -- Not anchored at the end: ", repairing" may follow (GPT review,
            -- 2026-11-25: a repairing Voyager was skipped, and its low
            -- shields named the enemy).
            local name, cur, max = s:match("^(.-) (%d+) of (%d+)")
            local a, b = name and name:lower() or "", sys:lower()
            if name and (a == b or a:sub(1, #b) == b or b:sub(1, #a) == a) then
                local share = tonumber(cur) / math.max(tonumber(max), 1)
                if not low and cur == "0" then return title(plain(text_of(view.ShipNameText))) end
                if low and share < best_share then best, best_share = title(plain(text_of(view.ShipNameText))), share end
            end
        end
    end
    return best
end

function M.repair_label(label)
    -- Already done (button_label, then the window list's own pass).
    if label:find("health %d+ of %d+") then return nil end
    local sys, hp = label:match("^Repair ([%a ]-), health (%d+)")
    if not sys then return nil end
    local w = main()
    local subs = w and panel_subsystems(w.PlayerView)
    for _, s in ipairs(subs or {}) do
        -- By name only: the panel rounds (Warp Core 116) where the button
        -- says 115, and the maximum was left out (VM, 2026-10-16).
        local name, max = s:match("^(.-) %d+ of (%d+)")
        if name then
            local a, b = name:lower(), sys:lower()
            if a:sub(1, #b) == b or b:sub(1, #a) == a then
                return (label:gsub(", health %d+", ", health " .. hp .. " of " .. max, 1))
            end
        end
    end
    return nil
end

-- The order wheel's buttons that show only a picture.
function M.handles(b, path)
    local cls = b:GetClass():GetFName():ToString()
    if cls == "WBP_RadialButtonCombatOffensive_C" then return true end
    return path:find("WBP_RadialMenu_C_%d+%.WidgetTree_%d+%.BackButton$") ~= nil and M.active()
end

local target_fields_told = false
function M.button_label(b, path)
    if path:find("%.BackButton$") then return require("tr").word("Back") end
    -- The button's own two texts, by their fields: searching every
    -- TextBlock in the game for the ones under this button cost about 30 ms
    -- on each arrow, the size of hitch that swallows key taps (2026-10-21
    -- and 2026-10-23 measurements of the same search). A text that is no
    -- field is looked for in the button's shown tree.
    local by = {}
    local T = StaticFindObject("/Script/UMG.TextBlock")
    local missing = {}
    for _, name in ipairs({ "hoverText", "hp" }) do
        local ok, t = pcall(function() return b[name] end)
        if ok and t and t:IsValid() and T and t:IsA(T) then
            by[name] = plain(text_of(t))
        else
            missing[#missing + 1] = name
        end
    end
    if #missing > 0 then
        if not target_fields_told then
            target_fields_told = true
            print("[VoyagerAccess] combat: target texts not fields: " .. table.concat(missing, ", ") .. "\n")
        end
        pcall(function()
            screen.walk(b, function(w)
                if T and w:IsA(T) then
                    local name = w:GetFName():ToString()
                    if by[name] == nil then by[name] = plain(text_of(w)) end
                    return true
                end
                return false
            end, { no_lists = true, limit = 300 })
        end)
    end
    local label = by.hoverText ~= "" and by.hoverText or "Subsystem"
    -- Which part of the ship it sits in (ESTVSectionLocation): a Hirogen
    -- Speed Scout had three targets all read "Engines, 14 health", and the
    -- list said "3 of 8" for each of them (sector 7, 2026-10-18).
    local okl, loc = pcall(function() return b["Section Location"] end)
    -- The same words as the attack side ("Attack: starboard").
    local SECTIONS = { [0] = "bow", [1] = "starboard", [2] = "aft", [3] = "port", [4] = "middle" }
    if okl and SECTIONS[loc] and not label:find("^Repair ") then label = label .. ", " .. require("tr").word(SECTIONS[loc]) end
    if by.hp and by.hp ~= "" then label = label .. ", " .. by.hp .. " health" end
    -- The shield on that side of the targeted ship (Casey, 2026-11-30): a
    -- system behind a downed shield is found here, without I twice. From
    -- the enemy panel (EnemyView is the target, as target_poll).
    if okl and M.SECTION_SHIELD[loc] and not label:find("^Repair ")
        and b:GetClass():GetFName():ToString() == "WBP_RadialButtonCombatOffensive_C" then
        pcall(function()
            local sw = main().EnemyView["Shield_" .. M.SECTION_SHIELD[loc]]
            if not (sw and sw:IsValid()) then return end
            local n = tonumber((plain(text_of(sw.TXT_SHIELD)):gsub(",", "")))
            local okf, f = pcall(function() return sw.shieldValue end)
            label = label .. M.shield_suffix(n, okf and f or nil)
        end)
    end
    if label:find("^Repair ") then label = label:gsub(", (%d+) health$", ", health %1") end
    local okr, full = pcall(M.repair_label, label)
    if okr and full then label = full end
    return label
end

-- ORDERS is a plain Button with no keyboard path: Enter in battle, with no
-- wheel open, runs the panel's own click event. (Its geometry read back as
-- 0 by 0 through UE4SS, so a mouse click could not be aimed, 2026-10-14.)
function M.open_orders()
    local w = main()
    if not w then return false end
    local ok, err = pcall(function()
        w.WBP_InfoPanel:BndEvt__WBP_InfoPanel_Button_84_K2Node_ComponentBoundEvent_0_OnButtonClickedEvent__DelegateSignature()
    end)
    print("[VoyagerAccess] combat: open Orders " .. (ok and "done" or ("failed: " .. tostring(err))) .. "\n")
    return ok
end

local said_goal = nil

-- Keys 1 to 3 are the game's, so the mod hears nothing of them: say when an
-- ability turns active, and when one is ready again.
local ability_state = {}

local function abilities_poll()
    -- One ability can have two widgets (a hidden one left from the setup):
    -- each poll looks at an ability once, and it is unavailable when any of
    -- its widgets shows so, or the two flipped it ready, unavailable, ready
    -- (GPT review, 2026-11-25; screen.shown is not reliable on these).
    local widgets = {}
    for _, x in ipairs(FindAllOf("WBP_ExtAbility_C") or {}) do
        if live(x) then widgets[#widgets + 1] = x end
    end
    -- One widget stands for each ability: a shown one over a hidden one, so
    -- the key said is the slot on screen (GPT review, 2026-11-25: a hidden
    -- slot 1 widget listed first gave "1, ... ready" for slot 2).
    local blocked, done, rep, order = {}, {}, {}, {}
    for _, x in ipairs(widgets) do
        pcall(function()
            local ab = x.Ability
            if ab and ab:IsValid() then
                local k = path_of(ab)
                local u = unavailable(x)
                if u then blocked[k] = u end
                local okv, vis = pcall(function() return screen.shown(x) end)
                local shown = okv and vis and true or false
                if not rep[k] then
                    rep[k] = { x = x, shown = shown }
                    order[#order + 1] = k
                elseif shown and not rep[k].shown then
                    rep[k] = { x = x, shown = shown }
                end
            end
        end)
    end
    widgets = {}
    for _, k in ipairs(order) do widgets[#widgets + 1] = rep[k].x end
    for _, x in ipairs(widgets) do
        do
            pcall(function()
                local ab = x.Ability
                if not (ab and ab:IsValid()) then return end
                local key = path_of(ab)
                if done[key] then return end
                done[key] = true
                local state = "ready"
                if (ab.ActiveTimeLeft or 0) > 0 then state = "active"
                elseif (ab.CooldownLeft or 0) > 0 then state = "cooldown"
                else state = blocked[key] or state end
                local was = ability_state[key]
                ability_state[key] = state
                -- An instant ability goes straight from ready to its
                -- cooldown and said nothing (System Recharge, VM,
                -- 2026-10-16): that is "used".
                local said = state
                if was == "ready" and state == "cooldown" then said = require("tr").word("used") end
                -- Turning unavailable is not said on its own: if the game
                -- marks every ability so during a pause or tutorial it would
                -- be three lines at once (Fable review, 2026-11-25). K says
                -- it, and the line back to "ready" is said.
                local went_unavailable = state ~= "ready" and state ~= "active" and state ~= "cooldown"
                if was and was ~= state and said ~= "cooldown" and not went_unavailable then
                    -- With its key first, as the ability bar shows it
                    -- (Casey, 2026-10-29).
                    local text = string.format("%d, %s %s", x.Index + 1, plain(ab.AbilityName:ToString()), said)
                    print("[VoyagerAccess] combat: " .. text .. "\n")
                    speech.say(text, false)
                end
            end)
        end
    end
end

-- How far the target is, against Voyager's full phaser range: "3900 away,
-- phasers weakened past 2000" (Casey's battle, 2026-12-17: "Out of Range"
-- over and over, Hazari Ship Beta 3,882 away and nothing said how far; a
-- sighted player sees it). full is GetPhaserKeyDistances'
-- MaxOwnEffectiveDistance (2,000 in that battle). Past it the phasers
-- weaken and still hit; where they stop is not claimed. Rounded to 100 (50
-- below that), so a reread a moment later says the same.
-- Near full the distance is rounded to 10 instead, so the number never
-- contradicts the words ("2000 away, phasers weakened past 2000" at 2,025;
-- GPT review). no_full: after the game's "Out of Range", which may be about
-- a torpedo or an ability, "phasers full strength" is left out (Opus
-- review: it would contradict the toast).
function M.range_words(dist, full, no_full)
    if type(dist) ~= "number" then return nil end
    local r = dist < 100 and math.max(50, math.floor(dist / 50 + 0.5) * 50) or math.floor(dist / 100 + 0.5) * 100
    local known = type(full) == "number" and full > 0
    local f = known and math.floor(full + 0.5) or nil
    if known and (dist > full) ~= (r > f) then
        r = math.floor(dist / 10 + 0.5) * 10
        if dist > full and r <= f then r = f + 10 end
        if dist <= full and r > f then r = f end
    end
    local text = r .. " away"
    if not known then return text end
    if dist <= full then return no_full and text or (text .. ", phasers full strength") end
    return text .. ", phasers weakened past " .. f
end

-- The player's ship and its target, both from the same battle screen's
-- panels (PlayerView and EnemyView), and the words for the distance between
-- them; nil when any is missing. Not the first player-type actor anywhere
-- in memory, which can be a previous battle's (GPT review, 2026-12-17).
function M.target_range(no_full)
    local w = main()
    if not w then return nil end
    local target = w.EnemyView.MyCombatant
    if not (target and target:IsValid()) then return nil end
    local me = w.PlayerView.MyCombatant
    if not (me and me:IsValid() and me.CombatantType == 1) then return nil end
    local a, b = me:K2_GetActorLocation(), target:K2_GetActorLocation()
    local dist = math.sqrt((a.X - b.X) ^ 2 + (a.Y - b.Y) ^ 2)
    local full = nil
    pcall(function()
        local o1, o2 = {}, {}
        if me:GetPhaserKeyDistances(o1, o2) then full = o1.MaxOwnEffectiveDistance end
    end)
    return M.range_words(dist, full, no_full)
end

-- The game's "Out of Range" toast (General.locres, key
-- 9A739640460AB66D484E27A4051ED2CE, in the game's language): the target's
-- name and distance after it. Any other toast: nil.
-- Looked up each time, not kept: the language can change mid-game.
-- The target and its distance now, for a refusal read a moment later
-- (popups.error_toast_shown; GPT round 3).
function M.range_snapshot()
    if not M.active() then return nil end
    local name = ""
    pcall(function() name = title(plain(text_of(main().EnemyView.ShipNameText))) end)
    return { name = name, words = M.target_range(true) }
end

-- snap: the target and distance kept when the game showed the toast.
function M.out_of_range_note(text, snap)
    if not M.active() then return nil end
    local want = "Out of Range"
    pcall(function()
        local lib = StaticFindObject("/Script/Engine.Default__KismetTextLibrary")
        local out = {}
        if lib:FindTextInLocalizationTable("", "9A739640460AB66D484E27A4051ED2CE", out, "") then
            local s = out.OutText:ToString()
            if s ~= "" then want = s end
        end
    end)
    local trimmed = (tostring(text or ""):gsub("^[%s%.]+", ""):gsub("[%s%.]+$", ""))
    if trimmed ~= want then return nil end
    local s = snap or M.range_snapshot() or {}
    local name, words = s.name or "", s.words
    if not words then return nil end
    return name ~= "" and (name .. ", " .. words) or words
end

-- Tab (the game's) changes the target: say the new one with its hull.
-- Whether a target line is said: not the same ship and line again within
-- 4 s of the game's own event (force) unless Tab came since (tab).
function M.target_repeat(force, same_key, same_text, age, tab)
    if force and same_key and same_text and age < 4 and not tab then return false end
    return true
end
local said_target = nil
local target_text, target_at = nil, -100   -- the last target line and when
local start_target = false   -- the battle's first target still to be said

local function target_poll(w, force, queued)
    local ok, key, name, hull = pcall(function()
        local v = w.EnemyView
        local c = v.MyCombatant
        local k = c and c:IsValid() and c:GetFName():ToString() or plain(text_of(v.ShipNameText))
        local h = plain(text_of(v.T_HullIntegrity)):gsub("%s*/%s*", " of ")
        return k, title(plain(text_of(v.ShipNameText))), h
    end)
    if not ok or not key or name == "" then return end
    -- force: the game's own OnSwitchedToEnemy (Tab), said even when the
    -- target stays the same; one enemy left, two Tabs were silent
    -- (firefly82's review, 2026-10-23).
    if (said_target and key ~= said_target) or force then
        -- "hull {s}" filled here: inside the whole line the line pass left
        -- "hull" English in every language (GPT review, 2026-12-17).
        local text = "Target: " .. name .. (hull ~= "" and (", " .. require("tr").fill("hull {s}", hull)) or "")
        -- The repeat check compares the line without its place: the list's
        -- mark can lag, and the game's own second event then differed only
        -- by "1 of 2" (Fable review, 2026-11-30).
        local base = text
        -- How far, after the hull (M.target_range); out of base, so a
        -- distance that moves does not make the game's repeat new.
        local okr, range = pcall(M.target_range)
        if okr and range then text = text .. ", " .. range end
        local okp, pos = pcall(function() return M.position_of(target_rows(), name) end)
        if okp and pos then text = text .. ", " .. pos end
        -- The game sent OnSwitchedToEnemy twice as a battle began, 1.4 s
        -- apart, and the same line was said twice (Casey's play,
        -- 2026-11-29), and again 2.4 s apart in the next battle. The same
        -- line within 4 s is not said again; a new hull or target is.
        -- The same ship as well: two Kazon Raiders at full hull have the
        -- same line, and a Tab between them was silent (GPT and Fable
        -- reviews, 2026-11-29). Only the game's event repeats this way.
        -- And no input since the last line: a Tab (the game's key, which
        -- the helper still reports) on the one enemy left is said again
        -- (firefly82, 2026-10-23; Fable review, 2026-11-29).
        -- Tab only (keys.tab_at, from the helper since 0.4.12): any key let
        -- the game's own repeat after an order or a pause through, "Target:
        -- Kazon Fighter Zeta, hull 11 of 23" twice in a second (Casey's
        -- play, 2026-11-30).
        local tab = (require("keys").tab_at or -100) > target_at
        if not M.target_repeat(force, key == said_target, base == target_text, os.clock() - target_at, tab) then
            said_target = key
            -- The game can act on Tab before the helper's line reaches the
            -- mod (GPT review, 2026-11-30): looked at again a moment later,
            -- and said if a Tab came since the last line after all.
            local last_at = target_at
            ExecuteInGameThreadWithDelay(250, function()
                pcall(function()
                    if target_at ~= last_at then return end
                    if (require("keys").tab_at or -100) > last_at then
                        target_text, target_at = base, os.clock()
                        print("[VoyagerAccess] combat: " .. text .. " (Tab after the event)\n")
                        speech.say(text, true)
                    end
                end)
            end)
            return true
        end
        target_text, target_at = base, os.clock()
        print("[VoyagerAccess] combat: " .. text .. "\n")
        speech.say(text, not queued)
        said_target = key
        return true
    end
    said_target = key
end

-- Shift (the game's) fires a torpedo without a word (36 went to 35, VM,
-- 2026-10-16): say it from the count.
local said_ammo = nil

local function torpedo_poll(w)
    local ok, n = pcall(function()
        return tonumber((plain(text_of(w.FireControlWidget.CT_TorpedoAmmo)):match("%d+")))
    end)
    if not ok or not n then return end
    if said_ammo and n < said_ammo then
        local text = "Torpedo fired, " .. n .. " left"
        print("[VoyagerAccess] combat: " .. text .. "\n")
        speech.say(text, false)
        pcall(function() M.torpedo_launched() end)
    end
    said_ammo = n
end

-- The game's banners in battle are notification toasts (WBP_Toast_Receive_C
-- in the HUD's toast display): "What are your orders, Captain?", "An enemy
-- ship has surrendered, Captain.", "... has been destroyed", "... has fled
-- combat", "Enemy shields destroyed, Captain." and story ones such as "You
-- cannot prevail against a cube, Captain!". The game reuses one toast
-- widget and only the first showing fires the events popups.lua hooks, so
-- only "What are your orders" was said (trace, Jabin's fleet, VM,
-- 2026-10-28). Read here instead, in the game's words, when a toast's text
-- changes; not what popups already said, and not "Enemy shields destroyed",
-- whose shield line (milestones_poll) says the ship and the side: that
-- banner within 2.5 s of such a line is left out (only that one). A toast's record is dropped
-- when it leaves the screen, so the same banner again is said again.
local toast_said = {}   -- toast path -> its text when last looked at
local shield_said_at = -100
local function alert_poll(w)
    local pop = require("popups")
    for _, t in ipairs(FindAllOf("WBP_Toast_Receive_C") or {}) do
        local p = t:IsValid() and path_of(t)
        if p and p:find("^/Engine/Transient%.") and not screen.shown(t) then
            toast_said[p] = nil
            M.destroyed_toast_gone(p)
        elseif p and p:find("^/Engine/Transient%.") then
            local okt, raw = pcall(pop.text_under, p)
            local s = okt and plain(raw or "") or ""
            -- popups' own words, and the game's words before popups added
            -- whose subsystem it was: "Subsystem Destroyed: Engine" was said
            -- again after "... Voyager's Engine" (VM, 2026-11-28). Checked
            -- again when it would be said, in case popups read it meanwhile.
            local function said_by_popups()
                return s == pop.last_read(p) or s == pop.last_raw(p)
            end
            if s ~= "" and s ~= toast_said[p] and not said_by_popups() then
                -- A named destroyed line's toast: decided now, when it is
                -- seen, with the answer popups gets for the same showing.
                local named = M.destroyed_toast(s, p)
                -- The shield line may come just after its toast (another
                -- tick's hit): decided a moment later.
                ExecuteInGameThreadWithDelay(700, function()
                    pcall(function()
                        if said_by_popups() then
                            print("[VoyagerAccess] combat: banner left out (said by popups): " .. s .. "\n")
                            return
                        end
                        -- A later showing of the reused toast, which popups
                        -- does not hear (Fable review, 2026-11-28).
                        local sysb = s:match("Subsystem Destroyed:%s*([%a ]-)%.?$")
                        if sysb and M.own_knockout_said(sysb) then
                            print("[VoyagerAccess] combat: banner left to the systems watch: " .. s .. "\n")
                            return
                        end
                        if not named and M.is_destroyed_toast(s) then named = M.destroyed_toast(s, p, true) end
                        if named then
                            print("[VoyagerAccess] combat: banner left out (named line, or shields said for this ship): " .. s .. "\n")
                            return
                        end
                        -- Only the shields banner: a surrender came 1 s after
                        -- a shield line and was left out, so nothing said it
                        -- (VM, Jabin's fleet, 2026-12-08). The destroyed toast
                        -- with no named line is the only word of the kill.
                        if os.clock() - shield_said_at < 2.5
                            and s == require("tr").word("Enemy shields destroyed, Captain.") then
                            print("[VoyagerAccess] combat: banner left out (shield line): " .. s .. "\n")
                            return
                        end
                        print("[VoyagerAccess] combat: banner " .. s .. "\n")
                        speech.say(s, false)
                    end)
                end)
            end
            toast_said[p] = s
        end
    end
end

-- An enemy torpedo on its way: the screen shows "torpedo incoming" with
-- its distance (Torp_Incoming, set by the widget's incomingTorpedo).
-- Said once each time it appears, in the widget's own words.
local torpedo_coming = false

-- The game's own incoming torpedo panel (IncomingTorpedoWidget, a
-- USTVTorpedoWidget): the subsystem it targets and its time to impact, as
-- a sighted player sees them; nil when the panel is not on screen
-- (unheard readers check, 2026-11-25). Said once, when the torpedo appears.
function M.torpedo_details(w)
    local out = {}
    pcall(function()
        local t = w.IncomingTorpedoWidget
        if not (t and t:IsValid() and screen.shown(t)) then return end
        for _, name in ipairs({ "TorpedoTargetText", "TorpedoImpactDurationText" }) do
            local x = t[name]
            if x and x:IsValid() and screen.shown(x) then
                local s = plain(text_of(x))
                if s ~= "" then out[#out + 1] = s end
            end
        end
    end)
    if #out == 0 then return nil end
    return table.concat(out, ", ")
end

-- The game's own event for a torpedo launch names the subsystem it targets
-- (STVTorpedoWidget:BeginNewTracking(FText TargetedSubsystemName, bool
-- bLaunchedByPlayer)); the live panel has no TorpedoTargetText, so the
-- screen read above found no target (VM, 2026-11-28). Said for an enemy's
-- torpedo only (Shift's own is "Torpedo fired"). Added unheard on Casey's
-- word (2026-12-05): no enemy had fired one at him, and the VM's Kazon
-- never fired. incoming_poll stays the fallback. The same target within
-- 3 s is said once; a volley at another system is said too (GPT and Fable
-- reviews, 2026-12-05).
local torp_said = {}   -- target name -> os.clock() it was said
local torp_any_at = nil   -- the last torpedo line of either kind
local function torp_recent(name)
    local t = torp_said[name]
    return t ~= nil and os.clock() - t < 3
end
function M.torpedo_tracking(name, by_player)
    if by_player ~= false then return end
    local oka, up = pcall(M.active)
    if not (oka and up) then return end
    name = plain(name or "")
    if torp_recent(name) then return end
    local now = os.clock()
    torp_said[name], torp_any_at = now, now
    local words = name ~= "" and require("tr").fill("Torpedo incoming, {s}", name) or "Torpedo incoming"
    print("[VoyagerAccess] combat: " .. words .. " (launch event)\n")
    speech.say(words, false)
end
-- The hook's parameters, read in the callback. Only a flag read as false
-- is an enemy's: an unreadable one could be Shift's own torpedo.
function M.torpedo_event(name_p, player_p)
    local n, p = "", nil
    pcall(function() n = name_p:get():ToString() end)
    pcall(function() p = player_p:get() end)
    if p ~= false then return end
    ExecuteInGameThread(function() pcall(M.torpedo_tracking, n, false) end)
end

local function incoming_poll(w)
    local ok, on = pcall(function() return w.incomingTorpedo == true and screen.shown(w.Torp_Incoming) end)
    on = ok and on or false
    if on and not torpedo_coming then
        -- The screen's words are read now; they are said 600 ms later,
        -- unless the launch event has named the target meanwhile: the
        -- named line wins (GPT review, 2026-12-05).
        local words = ""
        local T = StaticFindObject("/Script/UMG.TextBlock")
        pcall(function()
            screen.walk(w.Torp_Incoming, function(x)
                if not (T and x:IsA(T)) then return false end
                if words == "" and x:GetFName():ToString() ~= "distance" then
                    local t = plain(text_of(x))
                    if t ~= "" and not t:find("%d") then words = t end
                end
                return true
            end, { no_lists = true, limit = 40 })
        end)
        if words == "" then words = "Torpedo incoming" end
        local more = M.torpedo_details(w)
        if more then words = words .. ", " .. more end
        local at = os.clock()
        ExecuteInGameThreadWithDelay(600, function()
            if torp_any_at and torp_any_at >= at - 3 then return end
            -- Not after the battle ended meanwhile (Fable re-review).
            local oka, up = pcall(M.active)
            if not (oka and up) then return end
            torp_any_at = os.clock()
            print("[VoyagerAccess] combat: " .. words .. "\n")
            speech.say(words, false)
        end)
    end
    torpedo_coming = on
end

-- Space (the game's) pauses and resumes without a word; tutorial steps
-- pause it too.
local said_pause = false
local resume_since = nil
-- The last pause event's bPaused (OnCombatPauseChanged(bool bPaused, ...)),
-- nil before the first. Closing a tutorial ran the battle again while the
-- pause text still showed for the one event that came, so "Combat
-- resumed" was never said (Casey's battles, 2026-10-29): the game's word
-- that the battle runs outranks the text.
local event_paused = nil
local held_since, held_said = nil, false   -- a tutorial's pause after it closed
-- The battle ran since the tutorial's pause began: a later pause is not the
-- tutorial's (a pause 0.2 s after a resume was said as the tutorial's step;
-- GPT review, 2026-11-29).
local tutorial_ran = false

-- The battle held by a tutorial's step (no pause text shows), not while the
-- tutorial itself is still up (Fable review).
function M.tutorial_held()
    if said_pause ~= "tutorial" or event_paused ~= true or tutorial_ran then return false end
    local ok, up = pcall(function() return require("popups").tutorial_open() end)
    return not (ok and up)
end

local function pause_poll(w)
    local p = M.paused_text(w)
    if event_paused == false then p = nil end
    -- A tutorial's pause (said_pause "tutorial", set by the pause event)
    -- shows no pause text: still paused while the game says so.
    -- Some tutorials keep the battle paused after they close, until their
    -- step is done ("Combat Repairs": order a repair). Nothing said so:
    -- Casey gave other orders for eight minutes with the battle still
    -- (2026-11-29). Said once the tutorial and the order wheel have been
    -- gone 1.5 s, and again after each wheel that left it held.
    if not p and said_pause == "tutorial" and event_paused == true then
        resume_since = nil
        -- Quiet as before once the battle ran since (not the tutorial's).
        if tutorial_ran then return end
        local popups = require("popups")
        local up = false
        pcall(function() up = popups.tutorial_open() or popups.open_of({ WBP_RadialMenu_C = true }) end)
        if up then
            held_since, held_said = nil, false
        elseif not held_said then
            held_since = held_since or os.clock()
            -- The combat loop looks again every half second.
            if os.clock() - held_since >= 1.5 then
                held_said = true
                print("[VoyagerAccess] combat: held for a tutorial step\n")
                speech.say("Combat stays paused until you do the tutorial's step.", false)
            end
        end
        return
    end
    held_since, held_said = nil, false
    -- The pause text hides while the order wheel is open, and the wheel
    -- keeps the battle stopped: Enter on a paused battle said "Combat
    -- resumed" with the wheel up and nothing moving (VM, 2026-10-21). Said
    -- once the wheel has closed and the battle really runs.
    -- The ring from popups' record of open windows, not a search.
    if not p and said_pause and require("popups").open_of({ WBP_RadialMenu_C = true }) then resume_since = nil return end
    -- The wheel opening ends the pause about 0.2 s before popups has the
    -- wheel, and the pause event comes at once: Enter or E on a paused
    -- battle said "Combat resumed" again, then nothing when the battle
    -- really resumed (VM, 2026-10-28). Said once no pause and no wheel have
    -- lasted 0.4 s.
    if not p and said_pause then
        if not resume_since then
            resume_since = os.clock()
            ExecuteInGameThreadWithDelay(450, function()
                pcall(function() if M.active() then pause_poll(main()) end end)
            end)
            return
        end
        if os.clock() - resume_since < 0.4 then return end
    end
    resume_since = nil
    if p and p ~= said_pause then
        print("[VoyagerAccess] combat: " .. p .. "\n")
        speech.say(p, false)
    elseif not p and said_pause then
        speech.say("Combat resumed", false)
        -- The battle really ran: a later pause is not the tutorial's. Not
        -- on the pause event's "false" alone: an order chosen in the wheel
        -- sends one, and a wrong order during the hold would have ended it
        -- (Fable re-review, 2026-11-29).
        tutorial_ran = true
    end
    said_pause = p or false
end

-- The battle setup (HeroLoadout): Start Combat (HeroLoadout.ProceedButton)
-- has CommonUI's "Start" input action, so Enter anywhere on the setup
-- pressed Start Combat, whichever button had focus. Enter on Auto Resolve,
-- Surrender or a hero slot started the fight, and with the mod's click as
-- well it jammed half in setup and half in battle (VM, 2026-10-15; the
-- button's TriggeringInputAction row is "Start", and taking the combat input
-- map away did not stop it). While focus is on another setup button the
-- action is taken off Start Combat, so Enter does only what that button
-- does; on Start Combat, and when the setup closes, it is put back, so
-- starting a battle stays the game's own Enter. focus.lua calls sync on
-- every focus change (the game acts on Enter before the mod hears it).
local taken = nil   -- { path, dt, row } while the action is off the button

local function start_button()
    local w = main()
    local ok, b = pcall(function() return w.HeroLoadout.ProceedButton end)
    return ok and b and b:IsValid() and b or nil
end

function M.result_up()
    local w = main()
    if not w then return false end
    local ok, R = pcall(function() return w.CombatResultView end)
    return ok and R and R:IsValid() and screen.shown(R) or false
end

function M.setup_up()
    local w = main()
    if not w then return false end
    if panel_up(w, "HeroLoadout") then return true end
    -- Auto Resolve's window belongs to the setup (VM, 2026-10-15).
    return panel_up(w, "AutoResolveWidget")
end

local function put_back(why)
    local g = taken
    taken = nil
    local b = g and StaticFindObject(g.path)
    if b and b:IsValid() then
        local ok = pcall(function() b:SetTriggeringInputAction({ DataTable = g.dt, RowName = FName(g.row) }) end)
        print("[VoyagerAccess] combat: " .. why .. ", " .. g.row .. (ok and " put back" or " NOT put back") .. "\n")
    end
end

function M.setup_sync()
    local up = main() and M.setup_up()
    local path = require("focus").current_path() or ""
    local on_start = path:find("HeroLoadout%.WidgetTree_%d+%.ProceedButton$") ~= nil
    if up and not on_start and not taken then
        local b = start_button()
        if not b then return end
        local ok, row = pcall(function() return b.TriggeringInputAction.RowName:ToString() end)
        if not ok or row == "None" then return end
        local okd, dt = pcall(function() return b.TriggeringInputAction.DataTable end)
        if pcall(function() b:SetTriggeringInputAction({ DataTable = nil, RowName = FName("None") }) end) then
            taken = { path = b:GetFullName():match("^%S+%s+(.+)$"), dt = okd and dt or nil, row = row }
            print("[VoyagerAccess] combat: setup, Enter no longer starts the battle (" .. row .. " taken off)\n")
        end
    elseif taken and (not up or on_start) then
        put_back(up and "focus on Start Combat" or "setup closed")
    end
end

-- Energy (2026-10-16, Casey's machine): the game's Left and Right pick
-- Weapons, Engine or Shields and Up and Down move energy to it, all silent.
-- Each system's column is a WBP_CombatAbilityEnergyWidget whose Blueprint
-- events fire on every change: SetSelected(bool) on Left and Right, and
-- OnEnergyChangedEvent(new, max, unmodified max, buffed) on Up and Down
-- (heard "Engine 2.0/2.0" with Engine selected). The panel's own native
-- handlers (OnEnergyLevelChanged and the rest) are bound in C++ and never
-- reach a hook. Drawn cells are rebuilt on each change, so they are not
-- counted. Spare energy is the panel's TextAvailable.
-- UE4SS removes a mod's hooks when it reloads ("Unregistering hook" in the
-- log), so module state is enough.
local energy = { level = {}, max = {}, order = {}, selected = nil, said = 0 }
local hooked = false
local energy_hooked_changed = false   -- OnEnergyChangedEvent registered
local energy_quiet_until = 0
local was_active = false

local function spare()
    for _, x in ipairs(FindAllOf("WBP_EnergyManagement_Rework_C") or {}) do
        if live(x) then
            local n = tonumber((text_of(x.TextAvailable):match("%d+")))
            if n then return n end
        end
    end
    return nil
end

local function energy_line(name)
    local lv, mx = energy.level[name], energy.max[name]
    if not lv then return name end
    local s = string.format("%s %d", name, math.floor(lv + 0.5))
    if mx then s = s .. string.format(" of %d", math.floor(mx + 0.5)) end
    return s
end

local function energy_say(name)
    if os.time() < energy_quiet_until or not name then return end
    local s = energy_line(name)
    local n = spare()
    if n then s = s .. string.format(", %d spare", n) end
    energy.said = os.clock()
    print("[VoyagerAccess] combat energy: " .. s .. "\n")
    speech.say(s, true)
end

-- For L: every system's energy.
function M.energy_text()
    local parts = {}
    for _, name in ipairs(energy.order) do
        if energy.level[name] then parts[#parts + 1] = energy_line(name) end
    end
    if #parts == 0 then return nil end
    local s = "Energy: " .. table.concat(parts, ", ")
    local n = spare()
    if n then s = s .. string.format(", %d spare", n) end
    return s
end

-- Up or Down in battle: when the level did not change (already at the most
-- or at none), say the selected system anyway, so the key is not silent.
function M.energy_key()
    if not M.active() or not energy.selected then return end
    -- The order wheel takes the arrows (it spoke "Weapons 0 of 0" on every
    -- Down through the wheel, 2026-10-16). From popups' record, not a search.
    if require("popups").open_of({ WBP_RadialMenu_C = true }) then return end
    -- Any other list in front (a tutorial, the pause menu) has the arrows.
    local okv, v = pcall(function() return require("focus").virtual_active() end)
    if okv and v then return end
    local at = os.clock()
    ExecuteInGameThreadWithDelay(300, function()
        pcall(function()
            if energy.said < at then energy_say(energy.selected) end
        end)
    end)
end

-- The Blueprint is loaded only with the first battle: registering at mod
-- start failed ("no UFunction", 2026-10-16), so poll() calls this until it
-- works.
local function energy_hooks()
    if hooked then return end
    local P = "/Game/CombatPrototype/Blueprints/UI/ActionCombat/WBP_CombatAbilityEnergyWidget.WBP_CombatAbilityEnergyWidget_C:"
    local function name_of(s)
        local ok, n = pcall(function() return s:get().Ability:GetAbilityName():ToString() end)
        if not ok or not n or n == "" then return nil end
        for _, x in ipairs(energy.order) do if x == n then return n end end
        energy.order[#energy.order + 1] = n
        return n
    end
    -- One attempt per battle screen: a half-registered pair retried every
    -- poll would pile up hooks (review, 2026-10-16).
    hooked = true
    local ok, err = pcall(function()
        -- Each hook is registered once only: when the first succeeded and the
        -- second failed with "no UFunction", the retry must not register the
        -- first again (2026-11-25 review).
        if not energy_hooked_changed then
        RegisterHook(P .. "OnEnergyChangedEvent", function(s, new, max)
            local name = name_of(s)
            if not name then return end
            local old = energy.level[name]
            energy.level[name] = new:get()
            energy.max[name] = max:get()
            -- Fired twice per change with the same value.
            if old and math.floor(old + 0.5) ~= math.floor(energy.level[name] + 0.5) then
                ExecuteInGameThreadWithDelay(60, function() pcall(energy_say, name) end)
            end
        end)
        energy_hooked_changed = true
        end
        RegisterHook(P .. "SetSelected", function(s, b)
            if not b:get() then return end
            local name = name_of(s)
            if not name or name == energy.selected then return end
            energy.selected = name
            ExecuteInGameThreadWithDelay(60, function() pcall(energy_say, name) end)
        end)
    end)
    if ok then
        print("[VoyagerAccess] combat: energy hooks registered\n")
    elseif tostring(err):find("no UFunction", 1, true) then
        -- The class is not loaded yet: nothing was registered, try again.
        hooked = false
    else
        print("[VoyagerAccess] combat: energy hooks failed: " .. tostring(err) .. "\n")
    end
end

-- Milestones a sighted player sees on the bars without asking: a ship's hull
-- falling past 75, 50, 25 and 10 percent, and the enemy's shield on one side
-- reaching zero (the game already says "Voyager Shield Down" for its own).
-- Casey, 2026-10-22: in battle the full picture came only with I. Read from
-- the panels' own texts; nothing the screen does not show. Each panel is
-- tracked by the ship it names, so a new target starts quiet.
local HULL_STEPS = { 75, 50, 25, 10 }
local tracked = {}   -- "PlayerView"/"EnemyView" -> { name, step, shields }
local function hull_step(pct)
    local step = 0
    for i, t in ipairs(HULL_STEPS) do if pct <= t then step = i end end
    return step
end
-- A side's shield falling to half (Casey, 2026-11-28: "just 50%", both
-- ships): from above 50 percent to 50 or below, but not to zero, which the
-- shield-down lines say. Said again only after it recharged above half.
function M.shield_half(was, now)
    if type(was) ~= "number" or type(now) ~= "number" then return false end
    return was > 50 and now <= 50 and now > 0
end
-- A shield widget's percent (WBP_SHIELDS_LR and _UD). Its shieldValue is
-- already the fraction full: read live in Casey's battle, 2026-11-28, bow
-- 0.49 with the side's text 27 of a full 55, MaxShield 1200 on another
-- scale (dividing by it said nothing at all). nil when not a fraction.
function M.shield_pct_of(v)
    if type(v) ~= "number" or v < 0 or v > 1.0001 then return nil end
    return math.floor(v * 100 + 0.5)
end
-- The attack wheel's shield words for one side (button_label): the side's
-- number at 0 is "shield down", as the shield-down line; otherwise the
-- widget's fraction as a percent; nothing when neither can be read.
-- ESTVSectionLocation to the panel's shield widget; middle has none.
M.SECTION_SHIELD = { [0] = "Front", [1] = "Right", [2] = "Back", [3] = "Left" }
function M.shield_suffix(n, frac)
    if n == 0 or (type(frac) == "number" and frac <= 0) then return ", shield down" end
    local p = M.shield_pct_of(frac)
    if type(n) == "number" and p then return ", shield " .. p .. "%" end
    return ""
end
-- Defend Bow, Starboard, Aft, Port: Voyager's own shield on that side
-- (Casey, 2026-12-01: the attack wheel said shields, the Defensive Actions
-- page did not). view is the player's panel; nil when not in battle.
function M.defense_suffix(b, view)
    local out = ""
    pcall(function()
        if b:GetClass():GetFName():ToString() ~= "WBP_RadialButtonCombatDefense_C" then return end
        local side = M.SECTION_SHIELD[b["Section Location"]]
        local sw = side and view and view["Shield_" .. side]
        if not (sw and sw:IsValid()) then return end
        local n = tonumber((plain(text_of(sw.TXT_SHIELD)):gsub(",", "")))
        local okf, f = pcall(function() return sw.shieldValue end)
        out = M.shield_suffix(n, okf and f or nil)
    end)
    return out
end
function M.player_view()
    local ok, v = pcall(function() return main().PlayerView end)
    return ok and v or nil
end
local function shield_frac(sw)
    local ok, v = pcall(function() return sw.shieldValue end)
    if ok and M.shield_pct_of(v) then return v end
    return nil
end
-- One side's watch (st, kept per side): true once when the fraction falls
-- to half or below, not to zero. On the fraction itself, not a rounded
-- percent (GPT review: 50.4% rounded to 50 fired early and the real
-- crossing was silent); re-armed only above 60%, so a side hovering near half
-- is said once (Fable review, 2026-11-28). An unreadable tick keeps the state.
function M.shield_watch(st, frac)
    if type(frac) ~= "number" then return false end
    if st.armed == nil then st.armed = frac > 0.5 return false end
    if frac > 0.6 then st.armed = true end
    if frac <= 0 then st.armed = false return false end
    if st.armed and frac <= 0.5 then st.armed = false return true end
    return false
end

local function milestones_poll(w)
    if not w then return end
    local WORD = { Front = "bow", Back = "aft", Left = "port", Right = "starboard" }
    for _, key in ipairs({ "PlayerView", "EnemyView" }) do
        pcall(function()
            local view = w[key]
            if not (view and view:IsValid() and screen.shown(view)) then return end
            local name = title(plain(text_of(view.ShipNameText)))
            -- By combatant, as target_poll: two "Kazon Raider"s would share
            -- one record, and a Tab between them said a fall that had not
            -- just happened (Fable review, 2026-10-22).
            local okc, who = pcall(function()
                local c = view.MyCombatant
                return c and c:IsValid() and c:GetFName():ToString() or nil
            end)
            local id = (okc and who) or name
            if key == "EnemyView" then M.enemy_view_id = id end
            local cur, max = hull_numbers(plain(text_of(view.T_HullIntegrity)))
            cur, max = tonumber(cur), tonumber(max)
            if name == "" or not (cur and max and max > 0) then return end
            local pct = math.floor(cur * 100 / max + 0.5)
            local shields, spct = {}, {}
            for side in pairs(WORD) do
                local okw, sw = pcall(function() return view["Shield_" .. side] end)
                shields[side] = okw and sw and sw:IsValid() and tonumber((plain(text_of(sw.TXT_SHIELD)):gsub(",", ""))) or nil
                spct[side] = okw and sw and sw:IsValid() and shield_frac(sw) or nil
            end
            local t = tracked[key]
            if not t or t.id ~= id then
                local watch = {}
                for side, f in pairs(spct) do watch[side] = {} M.shield_watch(watch[side], f) end
                tracked[key] = { id = id, name = name, step = hull_step(pct), shields = shields, spct = spct, watch = watch }
                return
            end
            t.watch = t.watch or {}
            t.spct = t.spct or {}
            for side, now in pairs(spct) do
                -- Every fall in the log (not said): the half line stayed
                -- silent in Casey's battle, 2026-11-28, with the front
                -- shield going down, and how the values move is not known.
                local was = t.spct[side]
                if was and now < was then
                    print(string.format("[VoyagerAccess] combat: shield %s %s %.3f to %.3f\n", name, WORD[side], was, now))
                end
                t.watch[side] = t.watch[side] or {}
                if M.shield_watch(t.watch[side], now) then
                    local p = math.floor(now * 100 + 0.5)
                    print("[VoyagerAccess] combat: milestone " .. name .. " " .. WORD[side] .. " shield " .. p .. "%\n")
                    -- tr.word: bow | aft | port | starboard
                    speech.say(name .. ", " .. require("tr").fill("{s} shield {s}", require("tr").word(WORD[side]), p .. "%"), false)
                end
                -- A side unread this tick keeps its last value.
                t.spct[side] = now
            end
            local step = hull_step(pct)
            -- "Kazon Support Vessel Beta destroyed" then "..., hull 0%" (VM,
            -- Jabin's fleet, 2026-12-08): the destroyed line said it already.
            local gone = key == "EnemyView" and pct == 0 and M.destroyed_names[name]
                and os.clock() - M.destroyed_names[name] < 10
            if step > t.step and gone then
                print("[VoyagerAccess] combat: hull 0% left to the destroyed line: " .. name .. "\n")
                -- One kill drops one 0%: a second ship of that name still
                -- says it (GPT review, 2026-12-09).
                M.destroyed_names[name] = nil
            elseif step > t.step then
                print("[VoyagerAccess] combat: milestone " .. name .. " hull " .. pct .. "%\n")
                speech.say(name .. ", " .. require("tr").fill("hull {s}", pct .. "%"), false)
            end
            t.step = step
            if key == "EnemyView" then
                for side, v in pairs(shields) do
                    local was = t.shields[side]
                    if was and was > 0 and v == 0 then
                        shield_said_at = os.clock()
                        -- tr.word: bow | aft | port | starboard
                        speech.say(name .. ", " .. require("tr").fill("shield down: {s}", require("tr").word(WORD[side])), false)
                    end
                end
            end
            t.shields = shields
        end)
    end
end

-- Systems as their bars change (Casey, 2026-11-27, he chose these two):
-- the enemy system the player targeted (half health, knocked out, working
-- again) and Voyager's own (knocked out, working again). From the ships'
-- USTVBodySubsystem objects: HitPointsCurrent, HitPointsMax, Status
-- (ESTVSubsystemStatus, Enabled 3), Name, SectionLocation; the target from
-- the player's GetCurrentTarget().Subsystem.
-- prev and cur: { hp, max, status, out }; half: say half health too.
-- Returns "out", "back", "half" or nil.
local ENABLED = 3
function M.system_event(prev, cur, half)
    if not prev then return nil end
    -- Once per outage: a repair under way hit back to 0 is the same one.
    if prev.hp > 0 and cur.hp <= 0 and not prev.out then return "out" end
    if prev.out and cur.hp > 0 and cur.status == ENABLED then return "back" end
    if half and cur.max > 0 and prev.hp > cur.max / 2 and cur.hp <= cur.max / 2 and cur.hp > 0 then return "half" end
    return nil
end

-- combatant name .. "|" .. unique id -> { hp, max, status, out }: by ship
-- too, in case two ships of one class share an id (Fable review).
local systems = {}
local target_key = nil   -- the targeted enemy system last looked at
-- As the order wheel names sections (ESTVSectionLocation), middle too.
local SIDE = { [0] = "bow", [1] = "starboard", [2] = "aft", [3] = "port", [4] = "middle" }
local function system_name(ship, s)
    local n = plain(s.Name:ToString())
    local okl, loc = pcall(function() return s.SectionLocation end)
    if okl and SIDE[loc] then n = n .. ", " .. require("tr").word(SIDE[loc]) end
    return ship ~= "" and (ship .. ", " .. n) or n
end
local DESTROYED = 1   -- ESTVCombatantStatus ECS_Destroyed
local function destroyed(c)
    local ok, st = pcall(function() return c:GetCurrentStatus() end)
    return ok and st == DESTROYED
end
local function system_key(c, s)
    return c:GetFName():ToString() .. "|" .. tostring(s:GetOwnUniqueID())
end
-- fresh: take this look as the new baseline, saying nothing (a target just
-- chosen: damage done while another system was targeted is not news).
-- Voyager's own knock-outs the watch said: system name in lower case,
-- without the side ("engines") -> true while that system is still out. The
-- game's "Subsystem Destroyed" toast for the same system is then left out
-- (M.own_knockout_said). Not for 3 s only: the game holds its toasts while
-- the battle is paused and queues one behind another, and the toast came
-- 15 s after the line and was said (VM, 2026-11-28).
local own_out = {}
local own_ship = nil   -- Voyager's name as the watch said it
local function look_system(ship, c, s, half, fresh, own)
    local hp, max = s.HitPointsCurrent, s.HitPointsMax
    -- A read that failed is no sample: it made a knock-out of nothing.
    if type(hp) ~= "number" or type(max) ~= "number" then return end
    local id = system_key(c, s)
    local cur = { hp = hp, max = max, status = s.Status }
    local prev = (not fresh) and systems[id] or nil
    if fresh and systems[id] then cur.out = systems[id].out end
    local ev = M.system_event(prev, cur, half)
    cur.out = (prev and prev.out) or cur.out or false
    if ev == "out" then cur.out = true elseif ev == "back" then cur.out = false end
    if cur.hp <= 0 then cur.out = true end
    systems[id] = cur
    if not ev then return end
    local name = system_name(ship, s)
    print("[VoyagerAccess] combat: system " .. ev .. ": " .. name .. "\n")
    local T = { out = "{s} disabled", back = "{s} working again", half = "{s}, half health" }
    speech.say(require("tr").fill(T[ev], name), false)
    -- Not with no name: "" would match every toast (Fable review). On
    -- "back" the record stays 20 s: a toast held through a pause can show
    -- after a quick repair (Fable review, 2026-11-28). A real new knock-out
    -- is said by the watch itself, so the tail hides nothing new.
    if own and (ev == "out" or ev == "back") then
        local key = plain(s.Name:ToString()):lower()
        if key ~= "" then own_out[key] = (ev == "out") or os.clock() end
        if ship ~= "" then own_ship = ship end
    end
end
local function systems_poll(w)
    if not w then return end
    local pv = w.PlayerView
    local pc = pv and pv:IsValid() and pv.MyCombatant
    if not (pc and pc:IsValid()) then return end
    local me = title(plain(text_of(pv.ShipNameText)))
    -- A destroyed ship's systems all go to 0 at once: not a list of
    -- "disabled" over the result (GPT and Fable reviews, 2026-11-27).
    if not destroyed(pc) then
        pcall(function()
            pc.Subsystems:ForEach(function(_, e)
                local s = e:get()
                if s and s:IsValid() then pcall(look_system, me, pc, s, false, false, true) end
            end)
        end)
    end
    local seen_target = false
    pcall(function()
        local t = pc:GetCurrentTarget()
        local s, c = t.Subsystem, t.Combatant
        if not (s and s:IsValid() and c and c:IsValid()) then return end
        if destroyed(c) then return end
        seen_target = true
        local ship = ""
        pcall(function()
            local ev = w.EnemyView
            local vc = ev and ev:IsValid() and ev.MyCombatant
            if vc and vc:IsValid() and vc:GetFName():ToString() == c:GetFName():ToString() then
                ship = title(plain(text_of(ev.ShipNameText)))
            end
        end)
        local key = system_key(c, s)
        local fresh = key ~= target_key
        target_key = key
        look_system(ship, c, s, true, fresh)
    end)
    if not seen_target then target_key = nil end
end

-- The game's "Subsystem Destroyed: Engine" toast or banner: true when the
-- watch has said Voyager's own matching system knocked out and it is still
-- out ("Voyager, Engines, aft disabled", which names the side), so the toast is
-- left out (Casey, 2026-11-28: one line, the more informative one). The
-- watch looks first, so a knock-out the toast came ahead of is said by it
-- now. Only a line actually said counts: a system already out, one with no
-- baseline, or an enemy's leaves the toast to be said (Fable review).
-- owner: whose toast it is, when popups found out (another ship's is never
-- left out; Fable review, 2026-11-28).
function M.own_knockout_said(sys, owner)
    pcall(function() if M.active() then systems_poll(main()) end end)
    local b = (sys or ""):lower()
    if b == "" then return false end
    if owner and own_ship and owner ~= own_ship then return false end
    for a, v in pairs(own_out) do
        local counts = v == true or (type(v) == "number" and os.clock() - v <= 20)
        if counts and (a == b or a:sub(1, #b) == b or b:sub(1, #a) == a) then return true end
    end
    return false
end

-- The combat window's own pause event (OnCombatPauseChanged on the
-- Blueprint class, at once on every Space; firefly82's probe, 2026-10-23):
-- the pause is said then, not on the loop's next run up to half a second
-- later. Hooked on the live window's class when it first shows.
local pause_hooked = false
-- The pause hook is tried again each poll until it is in, as before; the
-- target, hit and status hooks once per session whatever they return: with
-- the pause event gone (a patch renaming it) they were registered again on
-- every 500 ms poll and piled up, so one Tab said the target once per poll
-- gone by (Fable review, 2026-11-10).
local hooks_tried = false
local function ensure_pause_hook()
    if pause_hooked and hooks_tried then return end
    local w = main()
    if not w then return end
    local cpath = w:GetClass():GetFullName():match("^%S+%s+(.+)$")
    if not cpath then return end
    if not pause_hooked then pause_hooked = pcall(RegisterHook, cpath .. ":OnCombatPauseChanged", function(_, paused, msg)
        -- Which message the screen shows under the heading (paused_text).
        local okm, m = pcall(function() return msg:get() end)
        if okm and type(m) == "number" then pause_message = m end
        local okp, b = pcall(function() return paused:get() end)
        -- Not "x and b or nil": that turns the false that matters into nil.
        if okp and type(b) == "boolean" then event_paused = b else event_paused = nil end
        -- A tutorial's pause shows no pause text, so nothing was said and
        -- its end was silent too: Enter closed "Tutorial: Torpedoes" and
        -- the battle ran on unheard (Casey's play, 2026-11-07). A pause that
        -- began with a tutorial up is marked as said, so pause_poll says
        -- "Combat resumed" its usual way: after the order wheel and 0.4 s of
        -- no pause (GPT review, 2026-11-08). Known from the tutorial on
        -- screen, not from when the mod closed it (Fable review).
        if event_paused == true and not said_pause then
            local okt, up = pcall(function() return require("popups").tutorial_open() end)
            if okt and up then said_pause = "tutorial"; tutorial_ran = false end
        end
        -- A pre callback: the pause text is shown on the next tick.
        ExecuteInGameThread(function()
            print("[VoyagerAccess] combat: pause event, paused " .. tostring(event_paused) .. ", message " .. tostring(pause_message) .. "\n")
            pcall(function() if M.active() then pause_poll(main()) end end)
        end)
    end) end
    if hooks_tried then return end
    hooks_tried = true
    print("[VoyagerAccess] combat: pause hook " .. (pause_hooked and "installed" or "not installed") .. "\n")
    -- The game's target change (Tab, or a new target after one is gone).
    local ok_t = pcall(RegisterHook, cpath .. ":OnSwitchedToEnemy", function()
        ExecuteInGameThread(function()
            pcall(function() if M.active() then target_poll(main(), true) end end)
        end)
    end)
    print("[VoyagerAccess] combat: target hook " .. (ok_t and "installed" or "not installed") .. "\n")
    -- Hits: the hull text is up to date when these come, so a milestone is
    -- said at the hit itself; the loop looked twice a second and skipped 50%
    -- between "72%" and "23%" (firefly82's review, 2026-10-23). The loop
    -- still runs as a backstop; milestones are said once each.
    local n_hit = 0
    for _, ev in ipairs({ "PlayerDamaged", "EnemyDamaged", "AllyDamaged" }) do
        if pcall(RegisterHook, cpath .. ":" .. ev, function()
            ExecuteInGameThread(function()
                print("[VoyagerAccess] combat: " .. ev .. "\n")
                pcall(function() if M.active() then milestones_poll(main()) end end)
                pcall(function() if M.active() then systems_poll(main()) end end)
            end)
        end) then n_hit = n_hit + 1 end
    end
    print("[VoyagerAccess] combat: hit hooks " .. n_hit .. " of 3\n")
    -- A ship destroyed, fleeing or surrendering: its banner is set then
    -- (alert_poll; the loop is the backstop).
    local ok_s = pcall(RegisterHook, cpath .. ":OnCombatantStatusChangeBP", function()
        ExecuteInGameThreadWithDelay(200, function()
            pcall(function() if M.active() then alert_poll(main()) end end)
        end)
    end)
    print("[VoyagerAccess] combat: status hook " .. (ok_s and "installed" or "not installed") .. "\n")
end

-- A torpedo launched: its target in the game's words (M.torpedo_event).
-- BeginNewTracking is a Blueprint event run on WBP_Torpedo_C, which never
-- calls the native parent, so it is hooked on that class, as the pause
-- event is (GPT and Fable reviews, 2026-12-05). Tried each poll until in.
local torp_hooked = false
local torp_tries = 0   -- five at most: a failing one every poll filled the log (Fable re-review)
local function ensure_torpedo_hook()
    if torp_hooked or torp_tries >= 5 then return end
    local oka, up = pcall(M.active)
    if not (oka and up) then return end
    local cpath = nil
    pcall(function()
        for _, x in ipairs(FindAllOf("WBP_Torpedo_C") or {}) do
            if x:IsValid() then
                cpath = x:GetClass():GetFullName():match("^%S+%s+(.+)$")
                break
            end
        end
    end)
    if not cpath then return end
    torp_tries = torp_tries + 1
    torp_hooked = pcall(RegisterHook, cpath .. ":BeginNewTracking", function(_, name, player)
        M.torpedo_event(name, player)
        pcall(function() M.torpedo_launched() end)
    end)
    print("[VoyagerAccess] combat: torpedo hook " .. (torp_hooked and "installed" or "not installed") .. " on " .. cpath .. "\n")
end

-- What a torpedo did when its flight ended (Casey, 2026-12-17: "a thud,
-- does that mean the torp missed, absorbed by shields?"). The game ends each
-- torpedo with PresentationOnEndOfFlight(bHitTarget, SectionHit,
-- DirectionToTarget), a Blueprint event on the torpedo's class
-- (BP_GenericTorpedo_C seen in his battle). Only torpedoes Voyager fired or
-- that were aimed at Voyager are said. A hit says the side, and "shields"
-- or "hull" only from the game's own impact decision,
-- PlayTorpedoAudioImpact(HitTarget, IsShieldActive) on the same torpedo,
-- the call that picks the impact sound he heard (GPT and Opus reviews: the
-- shield gauge read at the end of the flight may already show the hit, or
-- show another ship). Without it only the side is said. The middle (4) has
-- no side. A volley ends together: results within TORP_GATHER_MS are one
-- line per kind, with a count.
-- results: { own, hit, section (ESTVSectionLocation or nil), shield (true, false or nil) }
local TORP_SECTION = { [0] = "bow", [1] = "starboard", [2] = "aft", [3] = "port" }
function M.torpedo_lines(results)
    local tr = require("tr")
    local order, groups = {}, {}
    for _, r in ipairs(results or {}) do
        local place = nil
        if r.hit then
            local side = TORP_SECTION[r.section]
            -- tr.word: bow | starboard | aft | port
            local tside = side and tr.word(side)
            if r.shield == true then
                place = tside and tr.fill("{s} shields", tside) or tr.word("shields")
            elseif r.shield == false then
                place = tside and tr.fill("{s} hull", tside) or tr.word("hull")
            elseif tside then
                -- No impact call for it: the side only; the middle alone
                -- says nothing more than "hit" (GPT re-review: "hull" was
                -- a guess there).
                place = tside
            end
        end
        local key = tostring(r.own) .. "|" .. tostring(r.hit) .. "|" .. tostring(place)
        if not groups[key] then
            groups[key] = { own = r.own, hit = r.hit, place = place, n = 0 }
            order[#order + 1] = key
        end
        groups[key].n = groups[key].n + 1
    end
    if #order == 0 then return nil end
    local out = {}
    for _, key in ipairs(order) do
        local g = groups[key]
        local line
        -- The whole template filled here, so each language's own comma
        -- is kept (Japanese "、"; the line pass matched the bare
        -- "Torpedo hit" first).
        local fill = require("tr").fill
        if g.own then
            if g.hit and g.place then
                line = g.n == 1 and fill("Torpedo hit, {s}", g.place) or fill("{n} torpedoes hit, {s}", g.n, g.place)
            elseif g.hit then
                line = g.n == 1 and "Torpedo hit" or (g.n .. " torpedoes hit")
            else
                line = g.n == 1 and "Torpedo missed" or (g.n .. " torpedoes missed")
            end
        else
            if g.hit and g.place then
                line = g.n == 1 and fill("Enemy torpedo hit, {s}", g.place) or fill("{n} enemy torpedoes hit, {s}", g.n, g.place)
            elseif g.hit then
                line = g.n == 1 and "Enemy torpedo hit" or (g.n .. " enemy torpedoes hit")
            else
                line = g.n == 1 and "Enemy torpedo missed" or (g.n .. " enemy torpedoes missed")
            end
        end
        out[#out + 1] = line
    end
    return table.concat(out, ". ")
end

-- One torpedo's result as gathered, by its path: the end event and the
-- impact sound call each fill in their part, in whichever order the game
-- runs them. Each flight waits up to TORP_GATHER_MS for its partner from
-- its own end; the flights that are done when a flush runs are said
-- together, one line per kind. The game pools torpedo actors, so a path
-- is not one flight: an impact call is kept TORP_SOUND_LIFE seconds from
-- its own arrival and taken once, and a late one for a flight already
-- said is dropped (GPT re-review, 2026-12-17).
local TORP_GATHER_MS = 400
local TORP_SOUND_LIFE = 1.0
local torp_results = {}   -- results not yet said: { r = result, t = end time, paired }
local torp_by_path = {}   -- torpedo path -> its entry in torp_results
local torp_sound = {}     -- torpedo path -> { hit, shield, t } when the call came first
local torp_done = {}      -- torpedo path -> time its result was said
-- A flight waits its full 400 ms (GPT round 5: 2 ms of slack let another
-- flight's flush take it before its impact); a flush that comes a hair
-- early only reschedules to the flight's own deadline, 10 ms later.
local TORP_EPS = 1e-6
local torp_flush_due = false
local torp_schedule
-- The impact call's verdict on a result: the shield word only when the
-- call says the torpedo hit too.
local function torp_pair(r, hit, shield)
    if r.hit and hit == true then r.shield = shield end
end
local function torp_flush()
    torp_flush_due = false
    local now = os.clock()
    local ready, waiting = {}, {}
    for _, e in ipairs(torp_results) do
        -- Its own wait, not another flight's flush (GPT round 3: an impact
        -- 398 ms after its end was dropped by a flush 10 ms early).
        if e.paired or not e.r.hit or now - e.t >= TORP_GATHER_MS / 1000 - TORP_EPS then
            ready[#ready + 1] = e.r
            if torp_by_path[e.path] == e then
                torp_by_path[e.path] = nil
                torp_done[e.path] = now
            end
        else
            waiting[#waiting + 1] = e
        end
    end
    torp_results = waiting
    for p, s in pairs(torp_sound) do
        if now - s.t > TORP_SOUND_LIFE then torp_sound[p] = nil end
    end
    for p, t in pairs(torp_done) do
        if now - t > TORP_SOUND_LIFE then torp_done[p] = nil end
    end
    if #waiting > 0 then
        -- The next flush at the earliest waiting flight's own deadline, not
        -- a full 400 ms later (GPT round 4).
        local first = waiting[1].t
        for _, e in ipairs(waiting) do if e.t < first then first = e.t end end
        torp_schedule(math.max(10, math.floor((first + TORP_GATHER_MS / 1000 - now) * 1000 + 0.5)))
    end
    local line = M.torpedo_lines(ready)
    if not line then return end
    print("[VoyagerAccess] combat: " .. line .. "\n")
    -- Two volleys with the same result a moment apart are two lines (GPT
    -- review: the second "Torpedo missed" was dropped as a repeat).
    pcall(speech.forget_last, line)
    speech.say(line, false)
end
torp_schedule = function(ms)
    if torp_flush_due then return end
    torp_flush_due = true
    ExecuteInGameThreadWithDelay(ms or TORP_GATHER_MS, function()
        local ok = pcall(torp_flush)
        if not ok then torp_flush_due = false end
    end)
end
local torp_decode_logged = false
-- The pure decoding, for the tests: the end event's raw values to a result,
-- or nil when they are not what the header says (a renamed or changed
-- event says nothing rather than a confident wrong line).
function M.torpedo_result(own, at_me, hit, section, shield)
    if not (own or at_me) then return nil end
    if type(hit) ~= "boolean" then return nil end
    if type(section) ~= "number" or section < 0 or section > 4 then section = nil end
    if type(shield) ~= "boolean" then shield = nil end
    if not hit then shield = nil end
    return { own = own and true or false, hit = hit, section = section, shield = shield }
end
function M.torpedo_end(torp_p, hit_p, section_p)
    local ok, r, path = pcall(function()
        local t = torp_p:get()
        local p = t:GetFullName()
        local owner = t.OwningCombatant:Get()
        local target = t.Target.Combatant
        local own = owner and owner:IsValid() and owner.CombatantType == 1
        local at_me = target and target:IsValid() and target.CombatantType == 1
        local hit, section = hit_p:get(), section_p:get()
        local res = M.torpedo_result(own, at_me, hit, section, nil)
        if (own or at_me) and not res and not torp_decode_logged then
            torp_decode_logged = true
            print("[VoyagerAccess] combat: torpedo end not understood: hit " .. tostring(hit) .. " section " .. tostring(section) .. "\n")
        end
        return res, p
    end)
    if not (ok and r) then return end
    local now = os.clock()
    local e = { r = r, t = now, path = path, paired = false }
    local s = torp_sound[path]
    torp_sound[path] = nil
    if s and now - s.t <= TORP_SOUND_LIFE then
        torp_pair(r, s.hit, s.shield)
        e.paired = true
    end
    torp_results[#torp_results + 1] = e
    torp_by_path[path] = e
    torp_done[path] = nil
    torp_schedule()
end
-- PlayTorpedoAudioImpact(HitTarget, IsShieldActive): whether the shield
-- took it.
function M.torpedo_sound(torp_p, hit_p, shield_p)
    pcall(function()
        local p = torp_p:get():GetFullName()
        local hit, shield = hit_p:get(), shield_p:get()
        if type(shield) ~= "boolean" then return end
        local now = os.clock()
        local e = torp_by_path[p]
        if e and not e.paired and now - e.t <= TORP_GATHER_MS / 1000 + TORP_EPS then
            torp_pair(e.r, hit, shield)
            e.paired = true
        elseif e or (torp_done[p] and now - torp_done[p] <= TORP_SOUND_LIFE) then
            return
        else
            torp_sound[p] = { hit = hit, shield = shield, t = now }
        end
    end)
end
-- PresentationOnLaunch: the pooled actor flies again. The flight still
-- waiting on it keeps its own wait but takes no impact from now on, and
-- an impact kept from before belongs to no one (GPT round 3: flight A,
-- with no impact of its own, took the next flight's shield impact).
function M.torpedo_launch(torp_p)
    pcall(function()
        local p = torp_p:get():GetFullName()
        torp_by_path[p] = nil
        torp_sound[p] = nil
        torp_done[p] = nil
    end)
end

-- Hooked on every torpedo class seen in flight, once per class and event
-- (a second RegisterHook on the same Blueprint function adds a second
-- callback; see ensure_destroyed_hook); three failures per class and event.
-- The scan of every torpedo runs at most every 3 s, and at once when a
-- torpedo is fired or comes in (Opus review: FindAllOf on every 500 ms
-- poll is steady game-thread work in a battle).
local torp_end_hooked = {}   -- class path .. ":" .. event -> true
local torp_end_fails = {}    -- the same key -> failed tries
local torp_scan_at = -100
local TORP_EVENTS = {
    { "PresentationOnEndOfFlight", function(self, a, b) M.torpedo_end(self, a, b) end },
    { "PlayTorpedoAudioImpact", function(self, a, b) M.torpedo_sound(self, a, b) end },
    { "PresentationOnLaunch", function(self) M.torpedo_launch(self) end },
}
local function ensure_torpedo_end_hooks(now)
    if not now and os.clock() - torp_scan_at < 3 then return end
    torp_scan_at = os.clock()
    local oka, up = pcall(M.active)
    if not (oka and up) then return end
    local seen = {}
    for _, t in ipairs(FindAllOf("STVTorpedo") or {}) do
        local okc, cpath = pcall(function() return t:GetClass():GetFullName():match("^%S+%s+(.+)$") end)
        if okc and cpath and not seen[cpath] then
            seen[cpath] = true
            for _, ev in ipairs(TORP_EVENTS) do
                local key = cpath .. ":" .. ev[1]
                if not torp_end_hooked[key] and (torp_end_fails[key] or 0) < 3 then
                    local okh = pcall(RegisterHook, key, ev[2])
                    if okh then torp_end_hooked[key] = true else torp_end_fails[key] = (torp_end_fails[key] or 0) + 1 end
                    print("[VoyagerAccess] combat: torpedo hook " .. (okh and "installed" or "not installed") .. " on " .. key .. "\n")
                end
            end
        end
    end
end
M.ensure_torpedo_end_hooks = function(now) pcall(ensure_torpedo_end_hooks, now) end
-- A torpedo just fired or came in: its class is looked at now and again
-- shortly after (the actor may be made a moment later).
function M.torpedo_launched()
    -- On the next tick, not inside the game's hook that told it (Opus
    -- re-review: FindAllOf and RegisterHook from inside a hook's callback).
    ExecuteInGameThread(function() pcall(ensure_torpedo_end_hooks, true) end)
    ExecuteInGameThreadWithDelay(250, function() pcall(ensure_torpedo_end_hooks, true) end)
end

-- setDestroyed on the enemy list's entries (M.destroyed_event): a Blueprint
-- event, hooked on its class as the torpedo's is, once per class path. The
-- bundled UE4SS matches a Blueprint hook by the function's and its outer's
-- names, so a reloaded class keeps it, and registering again would add a
-- second callback (GPT re-review, from UE4SS's LuaMod.cpp; this replaced a
-- re-hook on a new class address). Tried in a battle until in, five failed
-- tries a session at most.
local destroyed_hooked = {}   -- class path .. ":" .. event -> true
local destroyed_checked = false
local destroyed_tries = 0
local function ensure_destroyed_hook()
    if destroyed_checked or destroyed_tries >= 5 then return end
    local oka, up = pcall(M.active)
    if not (oka and up) then return end
    local cpath = nil
    pcall(function()
        for _, x in ipairs(FindAllOf("WBP_TGT_ENTRY_C") or {}) do
            if x:IsValid() then
                cpath = x:GetClass():GetFullName():match("^%S+%s+(.+)$")
                break
            end
        end
    end)
    if not cpath then return end
    destroyed_checked = true
    local all = true
    for fn, kind in pairs({ setDestroyed = "destroyed", setFled = "fled", setSurrender = "surrendered" }) do
        local hk = cpath .. ":" .. fn
        if not destroyed_hooked[hk] then
            local ok = pcall(RegisterHook, hk, function(ctx)
                -- Read now, on the game thread, while the entry is surely there.
                local e = nil
                local okc = pcall(function() e = ctx:get() end)
                if not (okc and e) then
                    print("[VoyagerAccess] combat: " .. fn .. " ran, entry not readable\n")
                    return
                end
                pcall(M.destroyed_event, e, kind)
            end)
            if ok then destroyed_hooked[hk] = true else all = false end
            print("[VoyagerAccess] combat: " .. fn .. " hook " .. (ok and "installed" or "not installed") .. " on " .. cpath .. "\n")
        end
    end
    -- A failed try is tried again in the same battle.
    if not all then destroyed_tries = destroyed_tries + 1 destroyed_checked = false end
end

local setup_sync_logged = false
local function poll()
    -- An error here must not skip every battle reader after it.
    local ok_ss, err_ss = pcall(M.setup_sync)
    if not ok_ss and not setup_sync_logged then
        setup_sync_logged = true
        print("[VoyagerAccess] combat: setup_sync failed: " .. tostring(err_ss) .. "\n")
    end
    pcall(ensure_pause_hook)
    pcall(ensure_torpedo_hook)
    pcall(ensure_torpedo_end_hooks)
    pcall(ensure_destroyed_hook)
    -- When the setup was last up: focus.lua does not open Orders on the
    -- Enter that started the battle.
    -- Guarded too: setup_sync calls setup_up, and a throw there escaped
    -- through this second read (GPT review, 2026-11-25).
    local ok_up, up = pcall(M.setup_up)
    if ok_up and up then M.setup_last = os.time() end
    if not hooked and M.screen_up() then energy_hooks() end
    if not M.active() then
        said_goal = nil said_target = nil start_target = false said_pause = false ability_state = {} said_ammo = nil event_paused = nil
        tutorial_ran, held_since, held_said = false, nil, false
        tracked = {} toast_said = {} torpedo_coming = false resume_since = nil
        M.destroyed_paths = {} M.destroyed_names = {} M.flag_kind = {} M.enemy_view_id = nil destroyed_checked = false
        M.destroyed_reset()
        -- The battle's first levels are set as it starts: not spoken.
        energy_quiet_until = os.time() + 3
        if was_active then
            energy.level, energy.max, energy.order, energy.selected = {}, {}, {}, nil
            systems = {}
            own_out, own_ship = {}, nil
            target_key = nil
        end
        was_active = false
        return
    end
    was_active = true
    abilities_poll()
    target_poll(main())
    pause_poll(main())
    torpedo_poll(main())
    milestones_poll(main())
    pcall(systems_poll, main())
    alert_poll(main())
    incoming_poll(main())
    local goal = M.objective()
    if goal and goal ~= said_goal then
        local first = said_goal == nil
        said_goal = goal
        print("[VoyagerAccess] combat goal: " .. goal .. "\n")
        speech.say("Combat goal: " .. goal, false)
        -- The ship targeted as the battle starts, after the goal (Casey,
        -- 2026-11-30: "it would help to know what ship is being targeted
        -- first"): the game's target event comes only on a change. Kept
        -- until the target can be read (GPT review: the enemy's name could
        -- still be empty when the goal shows).
        if first then start_target = true end
    end
    if start_target and target_poll(main(), true, true) then start_target = false end
end

-- The setup's "You still have unassigned slots. Continue?"
-- (HeroLoadout.FewerHeroesConfirmWidget, AcceptButton and CloseButton) was
-- read, but focus stayed on Auto Resolve and Start Combat, so it could not
-- be answered (no hero free for Idrin's battle, VM, 2026-10-17). While it is
-- up, focus goes to its Continue once.
-- The same warning in the away team setup (WBP_AwayMissionLoadout): Down
-- from Return left it for "start mission" behind it, which then did
-- nothing, and the arrows never reached the warning again (Save Seven of
-- Nine, VM, 2026-10-18). So for any shown warning, whenever focus is
-- outside it, focus is parked: its buttons never take real focus, so the
-- mod reads them as a list, and that list starts only while no other
-- button has focus. focus.lua's restore_focus also leaves it alone then.
local warning_open = false
local warning_path = nil
function M.fewer_heroes_open() return warning_open end
-- The shown warning's own path (focus.lua lists its two buttons alone).
function M.fewer_heroes_path() return warning_open and warning_path or nil end
local function fewer_heroes_focus()
    warning_open = false
    warning_path = nil
    -- Not the warning a slot's Enter raised, which focus.lua is closing.
    if os.clock() < (require("focus").quiet_start_warning_until or 0) then return end
    local scr = require("screen")
    -- The warning is a named field of each setup (the battle setup's
    -- HeroLoadout, and WBP_AwayMissionLoadout itself), with CloseButton and
    -- AcceptButton. Searching every CommonButtonBase for it cost 2 to 5 ms
    -- and up to 414 KB of garbage twice a second on every screen
    -- (firefly82's measurements, 2026-10-23).
    local function field(o, name)
        local ok, v = pcall(function() return o[name] end)
        return (ok and v and v:IsValid()) and v or nil
    end
    local back, accept, cp = nil, nil, nil
    local holders = {}
    local cw = main()
    if cw then holders[#holders + 1] = field(cw, "HeroLoadout") end
    for _, a in ipairs(FindAllOf("WBP_AwayMissionLoadout_C") or {}) do
        if live(a) and scr.shown(a) then holders[#holders + 1] = a end
    end
    for _, h in ipairs(holders) do
        local warn = field(h, "FewerHeroesConfirmWidget")
        if not cp and warn and scr.shown(warn) then
            local b, a = field(warn, "CloseButton"), field(warn, "AcceptButton")
            if b and a and scr.shown(b) and scr.shown(a) then back, accept, cp = b, a, path_of(warn) end
        end
    end
    if not (back and accept) then return end
    warning_open = true
    warning_path = cp
    -- Its message, if nothing has read it yet (the away setup's warning
    -- is never one of popups' open windows; popups.read_now).
    pcall(function() require("popups").read_now(cp) end)
    local cur = require("focus").current_path()
    if cur and cur:sub(1, #cp + 1) ~= cp .. "." then
        require("focus").park_focus()
        print("[VoyagerAccess] focus parked for the unassigned slots warning\n")
    end
end

function M.install()
    require("keys").on("k", M.say_abilities)
    require("popups").on_widget("WBP_CombatMainWidget_C", function(p)
        made[p] = true
        print("[VoyagerAccess] combat: screen made " .. tostring(p:match("([%w_]+)$")) .. "\n")
    end)
    -- One search at install, for a screen made before the mod's hooks (a
    -- mod started mid-battle never heard it made; GPT review, 2026-10-25).
    pcall(function()
        for _, w in ipairs(FindAllOf("WBP_CombatMainWidget_C") or {}) do
            if w:IsValid() then made[path_of(w)] = true end
        end
    end)
    LoopInGameThreadWithDelay(500, function()
        local ok, err = pcall(poll)
        if not ok then print("[VoyagerAccess] combat error: " .. tostring(err) .. "\n") end
        pcall(fewer_heroes_focus)
        -- The combat setup's text (awaymission.lua; it was read from the
        -- away mission's 300 ms loop, which is gone). OPEN POINT: this loop
        -- itself waits for the combat census (Audit-Restschleifen.md).
        pcall(function() require("awaymission").combat_prep_poll() end)
    end)
end

return M
