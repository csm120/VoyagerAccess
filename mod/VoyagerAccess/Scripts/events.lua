-- Point-of-interest events: the window with a title, a description and a
-- list of options (WBP_POIMultipleChoice, options WBP_POISelectableOption).
--
-- An option's button shows its wording (a rich text the button reader did
-- not see), a reward amount next to a resource ICON, and a chance bar drawn
-- in colors. Read 2026-10-10:
--   * the reward's icon is a material named after the resource
--     ("MI_UI_Deuterium_WhiteNoBG");
--   * each option is an STVPOIEventOption whose GetOptionResults maps an
--     outcome (ESTVResultType: 0 Excellent, 1 Good, 2 Average, 3 Bad,
--     4 Terrible) to a result with a Weight; "Destroy the vessel" had Good
--     70 and Bad 30. Chances are the weights over their total. Room bonuses
--     change them; the adjusted weights come from the hover sweep below.
--   * a requirement the ship does not meet is marked <ColorNegative> in the
--     wording ("[Torpedo Launch Bay <ColorNegative>Lvl 1</>]").

local M = {}
local speech = require("speech")
local crumb = require("crumb")

local function path_of(o)
    return o:GetFullName():match("^%S+%s+(.+)$")
end

-- The option's own risk label (ESTVRiskType).
local RISKS = { [0] = "No risk", [1] = "Low risk", [2] = "Medium risk", [3] = "High risk", [4] = "Extreme risk" }

local OUTCOMES = { [0] = "excellent", [1] = "good", [2] = "average", [3] = "bad", [4] = "terrible" }

local function plain(s)
    s = require("text").prep(s)  -- icons beside numbers, list line breaks (text.lua)
    s = s:gsub("&amp;", "&"):gsub("&lt;", "<"):gsub("&gt;", ">"):gsub("&quot;", "\""):gsub("&#39;", "'")
    return (s:gsub("<[^>]*>", ""):gsub("[ \t\r\n\f\v]+", " "):gsub("^ ", ""):gsub(" $", ""))
end

local function text_of(w)
    if not (w and w:IsValid()) then return "" end
    local ok, s = pcall(function() return w:GetText():ToString() end)
    return ok and s or ""
end

-- The button's own STVPOIEventOption (WBP_POISelectableOption.CurrentOption).
-- Matching wording across every STVPOIEventOption asked options being torn
-- down for their description: the game crashed or the mod stopped on a Q
-- Trial's Repair Station, three times in four (VM, 2026-10-14).
-- Wording without its bracketed requirement: the option's own text has an
-- empty "[]" where the button shows "[Torpedo Launch Bay Lvl 1]".
local function bare(s)
    return plain((s:gsub("%[[^%[%]]*%]", "")))
end

local has_current = nil   -- does the option button's class have CurrentOption
local function option_for(b, wording)
    if has_current == nil then
        -- CurrentOption is declared by the native parent
        -- (STVPOIEventSelectableOptionButton), not the Blueprint class, so
        -- the parents are searched too. Looking at the Blueprint class alone
        -- always sent the full game to the demo's wording scan below, whose
        -- GetOptionDescription crashed the game at a Q Trial's Trading
        -- Station (3 of 3, VM, 2026-10-15).
        local found = false
        local walked = pcall(function()
            local c, depth = b:GetClass(), 0
            while c and c:IsValid() and depth < 4 and not found do
                c:ForEachProperty(function(p)
                    if p:GetFName():ToString() == "CurrentOption" then found = true end
                end)
                c, depth = c:GetSuperStruct(), depth + 1
            end
        end)
        -- Kept only from a whole walk: one that threw (the button torn down
        -- as it was looked at) sent every later option in the session to
        -- the scan below, which crashed the game 3 of 3 (Fable review,
        -- 2026-11-10). This option is left unread; the next look tries again.
        if not walked and not found then return nil end
        has_current = found
    end
    if has_current then
        local ok, o = pcall(function() return b.CurrentOption end)
        if ok and o and o:IsValid() then return o end
        return nil
    end
    -- The demo's button has no CurrentOption (checked 2026-10-14), so there
    -- the option is still matched by wording, as through the whole demo.
    -- The full game always has the field and never scans.
    local want = bare(wording)
    for _, x in ipairs(FindAllOf("STVPOIEventOption") or {}) do
        if x:IsValid() and not x:GetFullName():find("Default__", 1, true) then
            local okd, d = pcall(function() return x:GetOptionDescription():ToString() end)
            if okd and bare(d) == want then return x end
        end
    end
    return nil
end

-- The chances the game really uses. Rooms add weight to outcomes (a Main
-- Deflector made Good 40 into 44; a Torpedo Launch Bay could add a Good
-- that had no base weight at all), and the BonusWeight entries' own fields
-- were all zero, so the base weights said "60% excellent, 40% bad" and the
-- result was "good" (Kazon wreck, VM, 2026-10-15). The game hands the
-- adjusted weights to the window's OnPreSelectButton(Map, TotalWeight) only
-- when the mouse hovers an option (keyboard focus does not), so the mod
-- hooks that function and, when an event opens, sweeps the mouse down the
-- option list once; whichever option IsHovered gets the weights.
local captured = {}   -- key_of(button) -> { {outcome, weight}, ... }
-- option key -> { name } or { none = true }: the hero Enter sends on that
-- option, set by Left and Right, or by the option's first reading to the
-- hero it named (so a game move before the first key does not shift the
-- step; GPT review, 2026-12-14). It does not expire: the option line names
-- it, so Enter must send it however long the player took (GPT and Fable
-- review, 2026-12-14: a 120 s limit sent No hero after "Hero: Maxwell
-- Burke"). A refused hero or an arrow on a row with fewer than two
-- portraits (or no free hero) stores { none = true } after "No hero" is
-- said, so a row that comes back sends No hero, not the old pick (GPT
-- reviews 5 to 7, 2026-12-14). Cleared with each new event reading.
local picked = {}
local hooked = false
-- The button and its wording: a button object reused for another option
-- must not keep the old numbers.
local function key_of(b)
    return path_of(b) .. "|" .. text_of(b.ChoiceButton_Text)
end
local HOOK = "/Game/STVoyager/Events/UI/WBP_POIMultipleChoice.WBP_POIMultipleChoice_C:OnPreSelectButton"
local function ensure_hook()
    if hooked then return end
    if not StaticFindObject(HOOK) then return end   -- the widget class loads with the first event
    local ok = pcall(RegisterHook, HOOK, function(_, map)
        pcall(function()
            local list = {}
            map:get().Map:ForEach(function(k, v)
                list[#list + 1] = { outcome = k:get(), weight = v:get() }
            end)
            for _, b in ipairs(FindAllOf("WBP_POISelectableOption_C") or {}) do
                if b:IsValid() and b:IsHovered() then captured[key_of(b)] = list end
            end
        end)
    end)
    hooked = ok
end

-- The game's own move of an option's hero selection (native
-- NavigateHeroes, which sets CurrentSelectedHero): the hero is read when it
-- has happened, not after a fixed 150 ms (firefly82's review, 2026-10-20).
-- Since 0.4.28 the hook speaks only on an option with fewer than two hero
-- choices; elsewhere the mod's own step speaks (say_hero, M.hero_step),
-- since Patch 2.3's game does not move its selection. A native function,
-- so it is hooked when the mod starts.
local NAV_HOOK = "/Script/STVoyager.STVPOIEventSelectableOptionButton:NavigateHeroes"
local nav_hooked = false
local nav_at = -100   -- os.clock() of the game's last NavigateHeroes
local say_hero   -- below
local function ensure_nav_hook()
    if nav_hooked or not StaticFindObject(NAV_HOOK) then return end
    nav_hooked = pcall(RegisterHook, NAV_HOOK, function(ctx)
        nav_at = os.clock()
        local okp, p = pcall(function() return path_of(ctx:get()) end)
        if not okp then return end
        -- A pre callback: CurrentSelectedHero is read on the next tick.
        ExecuteInGameThread(function() pcall(say_hero, p) end)
    end)
    print("[VoyagerAccess] events: hero hook " .. (nav_hooked and "installed" or "not installed") .. "\n")
end

function M.install() pcall(ensure_nav_hook) end

-- Options shown and not locked that have no captured weights yet.
local function uncaptured()
    local n = 0
    for _, b in ipairs(FindAllOf("WBP_POISelectableOption_C") or {}) do
        if b:IsValid() and path_of(b):find("^/Engine/Transient%.") and require("screen").shown(b)
            and not captured[key_of(b)] then
            local ok, en = pcall(function() return b:GetIsEnabled() end)
            if not (ok and en == false) then n = n + 1 end
        end
    end
    return n
end

-- An option's outcomes as a Lua list of { outcome = number, result =
-- USTVResourceEventOptionResult }, copied out of the option's own field
-- (OptionResults) before any game function is called: a precaution, so no
-- game call runs while a returned map is being looped over (2026-11-30;
-- tests/test_lua_returned_arrays.py). If the field cannot be read, the
-- error reaches the caller (each is in a pcall), and the option's chances
-- come from the hover fallback; no returned map is looped over (GPT
-- review: its entries point into the game's map, 2026-11-30).
local function results_of(o)
    local out = {}
    o.OptionResults:ForEach(function(k, v) out[#out + 1] = { outcome = k:get(), result = v:get() } end)
    return out
end

-- The weights the game uses, asked directly: each result's
-- GetWeight(option button, outcome) gave exactly what the hover sweep
-- collects (firefly82's probe: 38/27/25/15 and 77/30, where the base
-- weights were 35/25/25/15 and 70/30; 2026-10-23). No pointer moves, no
-- seconds of silent options, no focus to put back.
local function weights_from_game()
    for _, b in ipairs(FindAllOf("WBP_POISelectableOption_C") or {}) do
        local okw, err = pcall(function()
            if not (b:IsValid() and path_of(b):find("^/Engine/Transient%.") and require("screen").shown(b)) then return end
            local key = key_of(b)
            if captured[key] then return end
            local o = option_for(b, text_of(b.ChoiceButton_Text))
            if not (o and o:IsValid()) then error("no option for " .. text_of(b.ChoiceButton_Text):sub(1, 40)) end
            local list = {}
            for _, e in ipairs(results_of(o)) do
                local t = e.outcome
                local w = e.result:GetWeight(b, t)
                if type(w) ~= "number" then error("no weight") end
                list[#list + 1] = { outcome = t, weight = w }
            end
            -- An option with no outcomes ("Leave") is answered too, with
            -- none: left out, it sent every event to the sweep (VM).
            captured[key] = list
        end)
        if not okw then print("[VoyagerAccess] events: GetWeight failed: " .. tostring(err) .. "\n") end
    end
end

-- Sweeps the mouse down the right-hand panel where the options are, then
-- calls done(). Does nothing but call done() when every option has its
-- weights already: since 2026-10-23 they come from GetWeight first, and
-- the sweep is only the fallback for an option it could not answer.
local sweeping = false
function M.sweeping_now() return sweeping end
function M.sweep(done)
    -- Fresh for each reading: a station met again after a room was built
    -- would keep the old odds under the same button and wording.
    if not sweeping then captured, picked = {}, {} end
    pcall(ensure_nav_hook)
    if not sweeping then
        pcall(weights_from_game)
        if uncaptured() == 0 then
            print("[VoyagerAccess] events: chances from GetWeight, no sweep\n")
            if done then done() end
            return
        end
    end
    local ok = pcall(ensure_hook)
    if not (ok and hooked) or uncaptured() == 0 or sweeping then
        if done then done() end
        return
    end
    -- Any failure ends the sweep and still says the option: a sweep left
    -- marked as running would skip every later one (review, 2026-10-15).
    local finished = false
    -- The option that had focus when the sweep began. The game moves focus
    -- to the option under the mouse, so the sweep left it on the last one:
    -- the player heard "Safely search ..., 1 of 2" and Enter picked "Leave
    -- for now" (Abandoned Mining Station, VM, 2026-10-16). The mouse goes
    -- back over the first one it was seen on, and focus back to it.
    local orig_key, orig_y = nil, nil
    pcall(function()
        local cur = require("focus").current_path()
        for _, b in ipairs(FindAllOf("WBP_POISelectableOption_C") or {}) do
            local p = b:IsValid() and path_of(b)
            if p and cur and (cur == p or cur:sub(1, #p + 1) == p .. ".") then orig_key = key_of(b) end
        end
    end)
    local okv0, rr, ww, hh = false, nil, nil, nil
    local function finish()
        if finished then return end
        finished = true
        print("[VoyagerAccess] events: chances read from the game, " .. uncaptured() .. " option(s) without\n")
        local function after()
            sweeping = false
            pcall(function()
                for _, b in ipairs(FindAllOf("WBP_POISelectableOption_C") or {}) do
                    if b:IsValid() and orig_key and key_of(b) == orig_key then b:SetFocus() end
                end
            end)
            if done then pcall(done) end
        end
        -- The mouse goes to the window's left side, away from the options:
        -- resting over the first option, it pulled focus back there about
        -- 0.7 s after every Down (TheRev's "keystroke delay in the choices
        -- screens", forum; VM, 2026-10-20). Focus is set directly.
        if okv0 then
            pcall(speech.ring_mouse, (0.1 * ww - ww / 2) / rr, 0)
            ExecuteInGameThreadWithDelay(300, function() pcall(after) end)
        else
            after()
        end
    end
    local okv, w, h = pcall(function()
        local pc = FindFirstOf("PlayerController")
        local size = StaticFindObject("/Script/UMG.Default__WidgetLayoutLibrary"):GetViewportSize(pc)
        return size.X, size.Y
    end)
    if not (okv and w and h and h > 0) then return finish() end
    -- A key during the sweep ends it where the player is: the sweep took
    -- about 5 s, the options were silent meanwhile, and at its end focus
    -- went back to the first option, so Down then Enter chose option 1
    -- (TheRev's "keystroke delay in the choices screens", forum, reproduced
    -- in the VM, 2026-10-20). Options not reached keep the mod's own
    -- chances. Focus stays where the game put it and focus.lua says it (the
    -- options are not under the event window's path, so its hold during the
    -- sweep does not apply). Focusing "the player's option" again from here
    -- took the one focus.lua had before it saw the Down, and undid the key
    -- (VM, 2026-10-20).
    local keys = require("keys")
    local key_start = keys.key_count
    local function stop_for_key()
        if finished then return end
        finished = true
        sweeping = false
        pcall(speech.ring_mouse, (0.1 * ww - ww / 2) / rr, 0)
        print("[VoyagerAccess] events: sweep stopped by a key, " .. uncaptured() .. " option(s) without\n")
    end
    sweeping = true
    local r = 350 / 1080 * h   -- the helper's ring radius
    okv0, rr, ww, hh = true, r, w, h
    local x = 0.83 * w
    local ys = {}
    for y = 0.40 * h, 0.96 * h, 0.025 * h do ys[#ys + 1] = y end
    local i = 0
    local function step()
        if keys.key_count ~= key_start then return stop_for_key() end
        if orig_key and not orig_y and i > 0 and captured[orig_key] then orig_y = ys[i] end
        i = i + 1
        if i > #ys or uncaptured() == 0 then return finish() end
        speech.ring_mouse((x - w / 2) / r, (ys[i] - h / 2) / r)
        ExecuteInGameThreadWithDelay(80, function()
            if not pcall(step) then finish() end
        end)
    end
    if not pcall(step) then finish() end
end

-- Weights as whole percents in fives that add up to 100 (largest
-- remainder); a weight above 0 never comes out as 0.
function M.round_fives(weights)
    local total = 0
    for _, w in ipairs(weights) do total = total + w end
    local pct, used = {}, 0
    for i, w in ipairs(weights) do
        local exact = w * 20 / total
        pct[i] = { n = math.max(math.floor(exact), 1), rest = exact - math.floor(exact) }
        used = used + pct[i].n
    end
    local order = {}
    for i = 1, #pct do order[i] = pct[i] end
    table.sort(order, function(a, b) return a.rest > b.rest end)
    local k = 1
    while used < 20 and #order > 0 do
        order[k].n = order[k].n + 1
        used = used + 1
        k = k % #order + 1
    end
    while used > 20 do
        local big = nil
        for _, p in ipairs(pct) do if p.n > 1 and (not big or p.n > big.n) then big = p end end
        if not big then break end
        big.n = big.n - 1
        used = used - 1
    end
    local out = {}
    for i, p in ipairs(pct) do out[i] = p.n * 5 end
    return out
end

-- "70% chance of a good outcome, 30% chance of a bad outcome",
-- or nil. b is the option's button, for the game's own weights.
-- With hero (skill and best, the option's highest usable skill), the bar
-- the game shows while the mouse rests on that hero's portrait. The game
-- works it out with GetHeroSkillAdjustedWeight, and its hover weights
-- matched that for all seven portraits of a Q Trials option, No hero being
-- skill 0 (Kazon Raider Hideout, VM, 2026-10-19). The bar for the option
-- itself is the best hero's, so whatever it adds beyond that (rooms) is
-- added to every hero's.
local function hero_list(o, b, skill, best)
    local got = captured[key_of(b)]
    local from_game = {}
    if got then for _, e in ipairs(got) do from_game[e.outcome] = e.weight end end
    local list, total = {}, 0
    for _, e in ipairs(results_of(o)) do
        local t, r = e.outcome, e.result
        local w = r:GetHeroSkillAdjustedWeight(b, t, skill)
        if got then w = w + (from_game[t] or 0) - r:GetHeroSkillAdjustedWeight(b, t, best) end
        w = math.max(math.floor(w + 0.5), 0)
        if w > 0 then
            list[#list + 1] = { outcome = t, weight = w }
            total = total + w
        end
    end
    return list, total
end

local function chances(o, b, hero)
    local list, total = {}, 0
    local got = b and captured[key_of(b)]
    local ok = pcall(function()
        if hero then
            list, total = hero_list(o, b, hero.skill, hero.best)
            return
        end
        if got then
            for _, e in ipairs(got) do
                if e.weight and e.weight > 0 then
                    list[#list + 1] = { outcome = e.outcome, weight = e.weight }
                    total = total + e.weight
                end
            end
            return
        end
        for _, e in ipairs(results_of(o)) do
            local outcome = e.outcome
            local weight = e.result.Weight
            if weight and weight > 0 then
                list[#list + 1] = { outcome = outcome, weight = weight }
                total = total + weight
            end
        end
    end)
    if not ok or total == 0 then return nil end
    table.sort(list, function(a, b) return a.outcome < b.outcome end)
    -- "70% chance of a good outcome, 30% chance of a bad outcome" (Casey,
    -- 2026-10-11: players misread "good 70%, average 30%" as statistics).
    -- An option with one outcome says nothing: its bar is one solid block,
    -- and "always good" confused more than it told (Casey, 2026-10-11).
    -- Sighted players see only the maximum reward and the colored bar, so
    -- no per-outcome amounts are read (Casey chose parity, 2026-10-11).
    if #list == 1 then return nil end
    local out = {}
    -- No summary word ("Good:", "Mixed:", "Bad:") in front any more: the
    -- game's bar has no word on it, so it was the mod adding something a
    -- sighted player does not get; the percentages say it (firefly82's
    -- review; Casey, 2026-10-23).
    -- Rounded to fives, as the coloured bar gives them at a glance; exact
    -- figures like "26%" and "74%" read as more precise than anything a
    -- sighted player sees (Casey, 2026-10-19). The parts still add up to 100
    -- (largest remainder) and an outcome that can happen never reads 0%.
    local weights = {}
    for i, e in ipairs(list) do weights[i] = e.weight end
    local pct = M.round_fives(weights)
    for i, e in ipairs(list) do
        local word = OUTCOMES[e.outcome] or "another"
        local article = word == "another" and "" or (word:match("^[aeiou]") and "an " or "a ")
        -- tr.word: good | bad
        out[#out + 1] = string.format("%d%% chance of %s%s outcome", pct[i], article, require("tr").word(word))
    end
    return table.concat(out, ", ")
end

-- Rooms that improve an option. Each result's BonusWeight entries
-- (FSTVBonusInRandomOutcome: RoomType, BonusPercent, or a tech or shuttle
-- requirement) raise that outcome when the ship has the room. How the game
-- applies BonusPercent is not known yet (2026-10-11), so the chances stay
-- the base values and the option says what would improve it.
local ROOM_ENUM = nil
local function room_names(o)
    ROOM_ENUM = ROOM_ENUM or StaticFindObject("/Script/STVoyager.ESTVRoomType")
    local names, seen = {}, {}
    pcall(function()
        for _, res in ipairs(results_of(o)) do
            local outcome = res.outcome
            if outcome <= 1 then   -- bonuses toward excellent or good
                res.result.BonusWeight:ForEach(function(_, e)
                    local t = e:get().RoomType
                    if t and t > 0 and not seen[t] then
                        seen[t] = true
                        -- The game's own room name (ship.lua, RoomTypeToText),
                        -- as everywhere else: the enum gave "Engineering
                        -- Offices", English in any language (VM, French,
                        -- 2026-10-17).
                        local okn, name = pcall(function() return require("ship").type_name(t) end)
                        if not (okn and name and name ~= "") then
                            name = (ROOM_ENUM:GetNameByValue(t):ToString():gsub("^ESTVRoomType::", ""):gsub("(%l)(%u)", "%1 %2"))
                        end
                        names[#names + 1] = name
                    end
                end)
            end
        end
    end)
    return names
end

-- "Up to 396 Deuterium" for each reward shown on the button.
local function rewards(b)
    local out = {}
    pcall(function()
        b.MaxRewards:ForEach(function(_, e)
            local r = e:get()
            local amount = plain(text_of(r.RewardAmount_Text)):gsub("^%+", "")
            -- Checked at each step: an unchecked brush read crashed the game
            -- (access violation, pcall cannot catch it) on the Repair
            -- Station's options in a Q Trial (VM, 2026-10-14).
            local icon = nil
            pcall(function()
                local img = r.Reward_Image
                if not (img and img:IsValid()) then return end
                local ro = img.Brush.ResourceObject
                if ro and ro:IsValid() then icon = ro:GetFName():ToString() end
            end)
            -- "SciencePoints" read as one word; text.icon_name says "science
            -- points", "experience", "crew" (reward scan, 2026-10-16).
            local res = icon and require("text").icon_name(icon) or "resources"
            -- "#999" is the widget's design-time text, left on an option with
            -- no reward: "Leave for now. Up to #999 deuterium" (Relay
            -- Station, VM, 2026-10-17).
            if amount:find("%d") and not amount:find("#", 1, true) then out[#out + 1] = "up to " .. amount .. " " .. res end
        end)
    end)
    return table.concat(out, ", ")
end

-- "[Torpedo Launch Bay <ColorNegative>Lvl 1</>]" is a requirement not met;
-- returns it as text, or nil.
local function unmet(b)
    local needs = text_of(b.ChoiceButton_Text):match("%[([^%[%]]-<ColorNegative>.-)%]")
    return needs and (plain(needs):gsub("Lvl", "level")) or nil
end

-- Heroes for an option (Q Trials points of interest, and wherever else an
-- option has WBP_POIAssignableHero buttons). A sighted player hovers an
-- option to open its row of portraits and clicks one, which carries the
-- option out with that hero (VM, 2026-10-14: a click sent B'Elanna). The
-- first button is "no hero". Left and Right choose one here; Enter on the
-- option then clicks the chosen hero's button.
local HERO_NAMES = { Char_Tom_Paris = "Tom Paris", Char_Neelix = "Neelix", Char_Carey = "Joe Carey",
    Char_Marla_Gilmore = "Marla Gilmore", Char_Torres = "B'Elanna", Char_Janeway = "Kathryn Janeway",
    Char_Kim = "Harry Kim", Char_Harry_Kim = "Harry Kim", Char_Doctor = "The Doctor", Char_The_Doctor = "The Doctor",
    Char_Tuvok = "Tuvok", Char_Chakotay = "Chakotay", Char_Kes = "Kes" }
local ATTR = nil
-- key_of(option) -> true once Left or Right moved its hero selection. Not
-- the path alone: the next option of an event reuses the button, and kept
-- the last one's choice (VM, 2026-10-19).
local chosen = {}

-- The game's own name for a hero id. HERO_NAMES has the campaign's starting
-- crew only, and the game has dozens more (Seven, Kashyk, Ransom, Burke;
-- data scan, 2026-10-16), which were read as their raw ids.
local function hero_name(id)
    local name = nil
    pcall(function()
        local hm = FindFirstOf("STVHeroManager")
        local out = {}
        if hm and hm:IsValid() and hm:TryGetHeroDisplayNameFromId(FName(id), out) then
            name = out.OutHeroName:ToString()
        end
    end)
    if name and name ~= "" then return name end
    return HERO_NAMES[id] or (id:gsub("^Char_", ""):gsub("_", " "))
end
M.hero_name = hero_name

local function attribute_of(o)
    ATTR = ATTR or StaticFindObject("/Script/STVoyager.ESTVHeroAttribute")
    local name = nil
    pcall(function() name = ATTR:GetNameByValue(o.AssociatedAttribute):ToString():gsub("^ESTVHeroAttribute::", "") end)
    local okg, game = pcall(function() return require("text").hero_attribute_name(o.AssociatedAttribute) end)
    return (okg and game) or name
end

local function heroes_of(b)
    local out = {}
    pcall(function()
        local used = b.NumUsedButtons or 0
        b.HeroButtons:ForEach(function(i, e)
            if #out >= used then return end
            local h = e:get()
            if not (h and h:IsValid()) then return end
            local none = h.isNoHero == true
            local id = ""
            pcall(function() id = h.CurrentHeroId:ToString() end)
            out[#out + 1] = { button = h, none = none,
                name = none and "No hero" or hero_name(id),
                value = text_of(h.AbilityValue_TXT):gsub("^0+(%d)", "%1"),
                tired = h.isFatigued == true, usable = h.bHeroSelectable ~= false }
        end)
    end)
    return out
end

local function hero_text(h, skill)
    if h.none then return "No hero" end
    local s = h.name .. ", " .. (skill or "skill") .. " " .. h.value
    if h.tired then s = s .. ", fatigued" end
    if not h.usable then s = s .. ", not available" end
    return s
end

-- For chances(): the skill of hero i on option b, and the best usable
-- skill there (whose bar the option itself shows).
local function hero_skills(list, i)
    local best = 0
    for _, h in ipairs(list) do
        local v = tonumber(h.value)
        if not h.none and h.usable and v and v > best then best = v end
    end
    return { skill = list[i].none and 0 or (tonumber(list[i].value) or 0), best = best }
end

-- The game's own selection on the option: its CurrentSelectedHero (0-based
-- into its portraits, 0 being No hero; -1 when dropped), which Enter on the
-- option sends. Before Patch 2.3 the game moved it with Left and Right and
-- started on the best hero; in 2.3 it stays on No hero and the mod's pick
-- (resolved, M.enter) is sent by pressing the portrait
-- (HandleButtonClicked, 2026-10-21). Index into heroes_of(b), or nil.
local function selected(b, list)
    local ok, s = pcall(function() return b.CurrentSelectedHero end)
    if ok and type(s) == "number" and list[s + 1] then return s + 1 end
    return nil
end

-- The index in list of the pick pk (see picked), or nil.
local function picked_index(list, pk)
    if not pk then return nil end
    for i, h in ipairs(list) do
        if (pk.none and h.none) or (not pk.none and not h.none and h.name == pk.name) then return i end
    end
    return nil
end

-- The hero Enter will send on option b: the pick, else the game's
-- selection, else (selection dropped, -1) No hero, as the screen shows.
-- One answer for the option line, its chances and Enter. Index into list.
local function resolved(b, list)
    local i = picked_index(list, picked[key_of(b)]) or selected(b, list)
    if i or #list < 2 then return i end
    for j, h in ipairs(list) do if h.none then return j end end
    return nil
end

-- Before any key too: the game's bar showed the best hero's chances while
-- its selection, and so Enter, was No hero (Patch 2.3; VM, 2026-12-14). The
-- chances follow what Enter will send, a dropped selection included (GPT
-- review, 2026-12-14: -1 gave the best hero's chances under "No hero").
local function chosen_hero(b)
    local list = heroes_of(b)
    local i = resolved(b, list)
    if not i then return nil end
    return hero_skills(list, i)
end

-- The game's own move of an option's hero (NavigateHeroes, hooked above),
-- said only where the mod does not step the heroes itself: an option with
-- fewer than two hero choices. Where there are choices, the key's own step
-- (M.hero_step) speaks, since Patch 2.3's game does not move its
-- selection. Only for the option that has focus, so a selection the game
-- sets up by itself while building the event is not read over the option's
-- own reading.
say_hero = function(path)
    local b = StaticFindObject(path)
    if not (b and b:IsValid() and b:GetClass():GetFName():ToString() == "WBP_POISelectableOption_C") then return end
    local cur = require("focus").current_path()
    if not (cur and (cur == path or cur:sub(1, #path + 1) == path .. ".")) then return end
    -- Left and Right said the mod's own pick (hero_step); the game's move
    -- of its selection, when it makes one, is not said over it.
    if picked[key_of(b)] then return end
    local now = heroes_of(b)
    -- An option with heroes to choose: the key's own step (hero_step)
    -- speaks. The game's move came first and said its unchanged No hero,
    -- cut off at once by the hero the key chose (VM and Casey's play,
    -- 2026-12-14).
    if #now >= 2 then return end
    chosen[key_of(b)] = true
    local i = selected(b, now)
    -- No portrait selected (-1): the game dropped a fatigued hero by
    -- itself and Left and Right then moved nothing; the key was
    -- silent (Q Trial, VM, 2026-10-20). The screen shows no hero.
    if not i then
        -- With free heroes, Left and Right read them (hero_step); "No hero"
        -- came first every time (Looted Wreckage, VM, 2026-10-21).
        for _, h in ipairs(now) do
            if not h.none and h.usable and not h.tired then return end
        end
        return speech.say("No hero", true)
    end
    local o = option_for(b, text_of(b.ChoiceButton_Text))
    local text = hero_text(now[i], o and attribute_of(o))
    local c = o and chances(o, b, hero_skills(now, i))
    if c then text = text .. ". " .. c end
    speech.say(text .. ". " .. i .. " of " .. #now, true)
end

-- Left and Right on an option with heroes: the mod steps its own pick
-- through No hero and the heroes free to go and says each with its chances,
-- the bar a sighted player sees with the mouse on that portrait (20% good
-- with No hero, 30% with Chakotay; VM, 2026-10-19). Enter sends the pick
-- (M.enter). True when it handled the key.
function M.hero_step(path, dir)
    local b = path and StaticFindObject(path)
    if not (b and b:IsValid() and b:GetClass():GetFName():ToString() == "WBP_POISelectableOption_C") then return false end
    local list = heroes_of(b)
    if #list < 2 then
        -- After a short-row refusal the No hero pick kept say_hero quiet,
        -- so the arrows said nothing (GPT sixth review, 2026-12-14).
        -- Any pick on a short row becomes No hero, said: a hero pick kept
        -- silently was sent once the row came back (GPT seventh review).
        local k = key_of(b)
        if not picked[k] then return false end
        picked[k] = { none = true }
        speech.say("No hero", true)
        return true
    end
    chosen[key_of(b)] = true
    -- The game dropped its selection (-1, after taking away a fatigued
    -- hero) and Left and Right then move nothing, while a sighted player can
    -- still click a free hero's portrait, which sends the team with that hero
    -- (Edible Flora, Q Trial, VM, 2026-10-21: Tom Paris and the Doctor
    -- fatigued, Kes free, only "No hero" was heard). Here Left and Right go
    -- through the heroes who can go, and Enter presses that portrait.
    -- Always, not only when the selection is dropped: in Patch 2.3 the
    -- game's selection stayed on No hero with free heroes and Left and Right
    -- moved nothing, so every event went without a hero and its XP
    -- (Casey's Q Trial, Class E Planet, 2026-12-14).
    do
        local free = {}
        for i, h in ipairs(list) do
            if not h.none and h.usable and not h.tired then free[#free + 1] = i end
        end
        local k = key_of(b)
        -- No one free: No hero, recorded as the pick so Enter sends what
        -- was said (GPT third review, 2026-12-14).
        if #free == 0 then
            picked[k] = { none = true }
            speech.say("No hero", true)
            return true
        end
        -- No hero comes first, as in the game's own row: without it, one
        -- Right was a hero for good, and Left stopped at the first hero
        -- (Abandoned Vessel, Q Trials, VM, 2026-10-21).
        local at = 0
        local was = picked[k]
        if not was then
            -- Start from the game's own selection, a hero it chose itself.
            local g = selected(b, list)
            if g and not list[g].none then was = { name = list[g].name } end
        end
        for n, i in ipairs(free) do
            if was and not was.none and list[i].name == was.name then at = n end
        end
        at = at + dir
        if at < 0 then at = 0 elseif at > #free then at = #free end
        local o = option_for(b, text_of(b.ChoiceButton_Text))
        -- Each choice's chances, as the game's own selection says them
        -- (say_hero): only the name and skill were said here.
        local function with_chances(text, i)
            local c = i and o and chances(o, b, hero_skills(list, i))
            return c and (text .. ". " .. c) or text
        end
        if at == 0 then
            picked[k] = { none = true }
            local none_i = nil
            for i, h in ipairs(list) do if h.none then none_i = i end end
            speech.say(with_chances("No hero", none_i) .. ". 1 of " .. (#free + 1), true)
            return true
        end
        -- By name: an index could name another hero in a later event (GPT
        -- review, 2026-10-21); picks are cleared with each event reading.
        picked[k] = { name = list[free[at]].name }
        speech.say(with_chances(hero_text(list[free[at]], o and attribute_of(o)), free[at]) .. ". " .. (at + 1) .. " of " .. (#free + 1), true)
        return true
    end
end

-- Enter on an option: the hero the option named goes. When that is the
-- game's own selection the game's click sends it; otherwise its portrait is
-- pressed. A hero who cannot go (fatigued, unavailable, or the press failed)
-- is said instead, with who goes now. True when it handled the key.
function M.enter(b, path)
    local list = heroes_of(b)
    local k = key_of(b)
    -- The pick named on the option is sent, or Enter is kept and the
    -- player told: falling through to the option's own click sent the
    -- game's selection after "Hero: X" was said (GPT and Fable review,
    -- 2026-12-14). The pick is dropped, so the option then names what the
    -- game would send.
    local function refuse(name)
        picked[k] = nil
        print("[VoyagerAccess] events: could not send " .. name .. "\n")
        speech.say(require("tr").fill("{s} is not available for this", name == "No hero" and require("tr").word("No hero") or name), true)
        -- Then who goes now, kept as the pick: a second Enter sent the
        -- game's selection with nothing said (Fable re-review, 2026-12-14).
        -- Fewer than two portraits: no choice left to make, so No hero is
        -- said and the next Enter is the game's while the row stays short
        -- (GPT and Fable fourth review, 2026-12-14: a kept hero pick refused
        -- every Enter for good).
        -- Kept as a No hero pick: the row back with a hero selected sent
        -- that hero unsaid (GPT fifth review).
        if #list < 2 then
            picked[k] = { none = true }
            speech.say("No hero", false)
            return true
        end
        local g = resolved(b, list)
        local h = g and list[g]
        local same = h and ((h.none and name == "No hero") or (not h.none and h.name == name))
        if h and not same then
            picked[k] = h.none and { none = true } or { name = h.name }
            speech.say(h.none and "No hero" or ("Hero: " .. h.name), false)
        else
            -- No one else to name: the refused choice stays the pick, so
            -- the next Enter refuses again rather than sending an unsaid
            -- selection (GPT third review, 2026-12-14).
            picked[k] = name == "No hero" and { none = true } or { name = name }
        end
        return true
    end
    -- Fewer than two portraits now: a hero pick cannot be sent (GPT
    -- re-review, 2026-12-14: the game's click went unsaid).
    if #list < 2 then
        local pk = picked[k]
        if pk and not pk.none then return refuse(pk.name) end
        return false
    end
    local i = selected(b, list)
    -- The pick (Left and Right, or the hero the option named) differing
    -- from the game's selection: pressing its portrait sends the team with
    -- that hero, as a click does.
    local pk = picked[k]
    local pi = picked_index(list, pk)
    -- The pick is the game's own selection already: Enter is the game's.
    if pi and pi == i then pk = nil end
    -- No hero picked over a hero the game chose: its No hero portrait.
    if pk and pk.none then
        if not pi then return refuse("No hero") end
        print("[VoyagerAccess] events: sending no hero by the portrait\n")
        if pcall(function() list[pi].button:HandleButtonClicked() end) then
            picked[k] = nil
            return true
        end
        return refuse("No hero")
    end
    if pk then
        local h = pi and list[pi]
        if not (h and h.usable and not h.tired) then return refuse(pk.name) end
        print("[VoyagerAccess] events: sending " .. h.name .. " by the portrait\n")
        if pcall(function() h.button:HandleButtonClicked() end) then
            picked[k] = nil
            return true
        end
        return refuse(h.name)
    end
    picked[k] = nil
    local h = i and list[i]
    -- Fatigued too: the game's own hero fatigued but still marked
    -- selectable went through the game's click unsaid (GPT re-review).
    if h and not h.none and (not h.usable or h.tired) then return refuse(h.name) end
    print("[VoyagerAccess] events: sending " .. (h and h.name or "?") .. "\n")
    return false
end

-- An option that cannot be picked: a requirement not met, or disabled (a
-- trade the ship cannot afford takes no focus and was never read, while the
-- count said "1 of 4" and Down went to 4; Trading Station, VM, 2026-10-14).
local function is_locked(row)
    if unmet(row) then return true end
    local ok, en = pcall(function() return row:GetIsEnabled() end)
    return ok and en == false
end

-- "1 of 2" among the options that can be picked. Locked options take no
-- focus, so counting them made Casey hear "1 of 3", then "3 of 3"
-- (2026-10-11); R reads them instead (dialogue.repeat_line).
local function position(b)
    local list = b:GetParent()
    if not (list and list:IsValid()) then return nil end
    local screen = require("screen")
    local mine = b:GetFullName()
    local n, index, locked = 0, nil, 0
    for i = 0, list:GetChildrenCount() - 1 do
        local row = list:GetChildAt(i)
        if row and row:IsValid() and row:GetClass():GetFName():ToString() == "WBP_POISelectableOption_C"
            and screen.shown(row) then
            if is_locked(row) then
                locked = locked + 1
            else
                n = n + 1
                if row:GetFullName() == mine then index = n end
            end
        end
    end
    if not index then return nil end
    -- "1 of 2, 1 locked": sighted players see locked options the whole time
    -- the window is open; R reads them (Casey, 2026-10-11
    -- and 2026-11-29).
    return index .. " of " .. n .. (locked > 0 and (", " .. locked .. " locked" .. require("hints").text("locked_r", ". R reads locked options")) or "")
end

-- The spoken label for an option button. A locked option starts "Locked:".
function M.option_label(b)
    local crumb = require("crumb")
    crumb.at("events: wording")
    local wording = text_of(b.ChoiceButton_Text)
    crumb.at("events: unmet")
    local needs = unmet(b)
    local text = plain(wording:gsub("%s*%[[^%[%]]*%]%s*", " "))
    -- "...for resource exposure: [Torpedo Launch Bay Lvl 1]" left a colon
    -- before the full stop: "exposure:." (Icy Planetoid, VM, 2026-10-15).
    text = (text:gsub("%s*:%s*$", ""))
    -- A trade: "Trade Food 150 for DEUTERIUM +150 deuterium" (Trading
    -- Station, Q Trials, VM, 2026-10-15) reads "Trade Food 150 for 150
    -- deuterium".
    text = (text:gsub(" for %u[%u%s%-]* %+([%d,]+) (%a[%a%s%-]*)$", " for %1 %2"))
    local parts = { is_locked(b) and ("Locked: " .. text) or text }
    if needs then parts[#parts + 1] = "Needs " .. needs end
    -- Bracketed notes other than room levels were dropped with the
    -- brackets: "[Shuttles: 2]", "[Science - Hero will be permanently
    -- lost]", "[3 CYCLES]", "[Original exits remain]" (scan of the game's
    -- text, 2026-10-15). Unmet ones are already said as "Needs".
    for inner in wording:gmatch("%[([^%[%]]*)%]") do
        if not inner:find("ColorNegative", 1, true) then
            local note = plain(inner)
            if note ~= "" and not note:find("Lvl%s*%d") then parts[#parts + 1] = note end
        end
    end
    -- A cost the ship cannot pay is shown in the negative color ("Pay
    -- <ColorNegative>Tritanium 50</> to repair HULL"); it read like any
    -- other cost (Repair Station, VM, 2026-10-14).
    if not needs then
        local short = wording:gsub("%[[^%[%]]*%]", ""):match("<ColorNegative>([^<]-)</>")
        local res = short and plain(short):gsub("%s*[%d,]+$", "")
        if res and res ~= "" then parts[#parts + 1] = "Not enough " .. res end
    end
    crumb.at("events: rewards")
    local r = rewards(b)
    if r ~= "" then parts[#parts + 1] = r:sub(1, 1):upper() .. r:sub(2) end
    crumb.at("events: option_for")
    local o = option_for(b, wording)
    if o then
        crumb.at("events: risk")
        local ok, risk = pcall(function() return o.Risk end)
        local ok2, leaving = pcall(function() return o.bLeaving end)
        if ok and RISKS[risk] and not (ok2 and leaving) then parts[#parts + 1] = RISKS[risk] end
    end
    crumb.at("events: chances")
    local c = o and chances(o, b, chosen_hero(b))
    if c then parts[#parts + 1] = c:sub(1, 1):upper() .. c:sub(2) end
    crumb.at("events: room_names")
    local better = o and room_names(o) or {}
    if #better > 0 then parts[#parts + 1] = "Better with " .. table.concat(better, " " .. require("tr").word("or") .. " ") end
    -- Position among the event's options, so one option is not heard as
    -- running into the next ("Leave the storage alone..." is not "Leave for
    -- now"; Casey, 2026-10-11).
    -- Heroes: the skill the option tests, and the way to choose one.
    -- Not on a locked option: "Locked: ... Left and Right choose a hero"
    -- offered a choice that cannot be made (Demon Planet, VM, 2026-10-15).
    local heroes = is_locked(b) and {} or heroes_of(b)
    if #heroes > 1 then
        local skill = o and attribute_of(o)
        -- The hero Enter will send (resolved), kept as the option's pick
        -- the first time it is said: the first Left or Right steps from
        -- it, and Enter sends it even if the game moves its selection in
        -- between (GPT review, 2026-12-14).
        local k = key_of(b)
        -- A pick no longer in the row gives way to what is said now: it was
        -- kept and sent when its portrait came back (GPT re-review,
        -- 2026-12-14).
        if picked[k] and not picked_index(heroes, picked[k]) then picked[k] = nil end
        local g = resolved(b, heroes)
        if g and not picked[k] then
            picked[k] = heroes[g].none and { none = true } or { name = heroes[g].name }
        end
        local h = (g and not heroes[g].none) and ("Hero: " .. heroes[g].name) or "No hero"
        if not chosen[key_of(b)] then h = h .. require("hints").text("hero_lr", ". Left and Right choose another") end
        parts[#parts + 1] = (skill and (require("tr").fill("{s} task", skill) .. ". ") or "") .. h
    end
    crumb.at("events: position")
    local pos = position(b)
    if pos then parts[#parts + 1] = pos end
    for i, s in ipairs(parts) do parts[i] = s:gsub("%.$", "") end
    return table.concat(parts, ". ") .. "."
end

-- The locked options on screen, read by R (dialogue.repeat_line).
function M.locked_summary()
    local screen = require("screen")
    local out = {}
    for _, w in ipairs(FindAllOf("WBP_POISelectableOption_C") or {}) do
        local p = w:IsValid() and w:GetFullName():match("^%S+%s+(.+)$")
        if p and p:find("^/Engine/Transient%.") and screen.shown(w) and is_locked(w) then
            out[#out + 1] = M.option_label(w)
        end
    end
    return table.concat(out, " ")
end

return M
