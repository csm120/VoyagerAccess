-- Story overlays (WBP_SequentialStoryOverlay_C): narration typed out a line
-- at a time over a scene, with no dialogue window and no cutscene input. A
-- new full-game campaign opens with one ("So, a few days back, this Captain
-- Janeway breezes into my cozy penal colony..."), and it was silent while
-- the mod announced the System Map behind it (2026-10-14, VM).
--
-- Each line is taken whole as the overlay's typewriter is given it, for R
-- to repeat; spoken only when the scene is not a voiced opening (M.voiced).
--
-- From the typewriter's own PlayLine(InLine, ...) (STVTypewriterRichTextBlock,
-- native, hooked once), not from a 150 ms scan of every typewriter widget:
-- the mod's loops held the game long enough to swallow keys (firefly82,
-- 2026-10-21). OPEN POINT, settled 2026-12-14: the hook never sees the
-- overlay's lines (called from C++); M.watch below reads them. The hook
-- stays for the away mission result it does see.
local M = {}

local HOOK = "/Script/STVoyager.STVTypewriterRichTextBlock:PlayLine"
local last_line = nil
local hooked = false
local overlay_path = nil   -- the overlay whose typewriter last played a line

-- True while that overlay is on screen (help.lua, quest.lua). In the
-- viewport, as the watch judges it: screen.shown is true for an overlay the
-- game made but never added, which held back objectives (GPT, 2026-12-14).
-- Any overlay up counts, not only the last one seen (GPT re-review: one
-- gone made this false while another was still up).
local watched = {}
function M.active()
    local paths = {}
    if overlay_path then paths[1] = overlay_path end
    for p in pairs(watched) do paths[#paths + 1] = p end
    for _, p in ipairs(paths) do
        local ok, shown = pcall(function()
            local w = StaticFindObject(p)
            return w ~= nil and w:IsValid() and w:IsInViewport()
        end)
        if ok and shown == true then return true end
    end
    return false
end

local function clean(s)
    s = require("text").prep(s)  -- icons beside numbers (text.lua)
    s = s:gsub("<[^>]*/>", ""):gsub("<[^>]*>", "")
    return (s:gsub("[ \t\r\n\f\v]+", " "):match("^[ \t\r\n\f\v]*(.-)[ \t\r\n\f\v]*$"))
end

-- The overlay's own text, read while it is up (Casey's play, 2026-12-14):
-- none of the ending's Admiral's Log lines were said. The game types them
-- from C++ (STVSequentialStoryEvent, TextLinePrint), so the PlayLine hook
-- above never fired; in the VM it did not fire for Q's Q Trials opening
-- either. The overlay (STVStorySequenceOverlay) keeps the line in its
-- TypeWriterText's TargetText, found by name through the widget tree
-- (rooms.parts_of), not as overlay.TypeWriterText: a Blueprint widget's
-- field read crashed the game when its class was reloaded (2026-11-30).
-- One look every 250 ms while the overlay is up, one a second while it is
-- hidden, ended when the game destroys it.
--
-- Voiced or not, by the scene playing: Q's openings and the Year of Hell's
-- opening play "Intro" scenes and are voiced (Casey, 2026-10-14: remembered
-- for R, not spoken); the five endings play Seq_Endgame scenes and have
-- only music (no voice file in the game), so their lines are spoken,
-- queued after one another.
function M.voiced()
    local ok, v = pcall(function()
        -- FindAllOf skips subclasses: the cutscene pawn's SequenceActor is
        -- an STVLevelSequenceActor (Fable, 2026-12-14).
        local actors = {}
        for _, cls in ipairs({ "LevelSequenceActor", "STVLevelSequenceActor" }) do
            for _, a in ipairs(FindAllOf(cls) or {}) do actors[#actors + 1] = a end
        end
        for _, a in ipairs(actors) do
            if a:IsValid() then
                local okn, n = pcall(function() return a:GetSequence():GetFullName() end)
                if okn and type(n) == "string" and n:lower():find("intro", 1, true) then
                    local okp, on = pcall(function() return a.SequencePlayer:IsPlaying() end)
                    -- A player that cannot be read is not one heard playing
                    -- (it silenced an ending in GPT's test, 2026-12-14).
                    if okp and on == true then return true end
                end
            end
        end
        return false
    end)
    return ok and v == true
end

-- st: one watch's own memory (Fable re-review: watches running together
-- shared it, and two overlays up at once said both lines every look).
local function take(raw, st)
    if raw == st.raw then return end  -- unchanged: no clean-up each look
    st.raw = raw
    local s = clean(raw)
    if s == "" or s == st.line then return end
    st.line = s
    local voiced = M.voiced()
    print("[VoyagerAccess] story: " .. s .. (voiced and " (voiced)" or "") .. "\n")
    require("dialogue").remember(s)
    if not voiced then require("speech").say(s, false) end
end

-- One watch per overlay object, each ended when its object is gone: a new
-- overlay made while another is up (a level change) no longer ends the
-- first one's watch (GPT, 2026-12-14). overlay_path is the one last seen up.
function M.watch(path)
    if watched[path] then return end
    watched[path] = true
    local st = {}
    local typewriter_path = nil
    local function typewriter(o)
        local tw = typewriter_path and StaticFindObject(typewriter_path)
        if tw and tw:IsValid() then return tw end
        tw = require("rooms").parts_of(o).TypeWriterText
        typewriter_path = nil
        if tw then
            pcall(function() typewriter_path = tw:GetFullName():match("^%S+%s+(.+)$") end)
        end
        return tw
    end
    local function look()
        local o = StaticFindObject(path)
        if not (o and o:IsValid()) then
            watched[path] = nil
            print("[VoyagerAccess] story: overlay gone\n")
            return
        end
        local okv, up = pcall(function() return o:IsInViewport() end)
        up = okv and up == true
        if up then
            overlay_path = path
            -- TargetText is the typewriter's native field, read the same
            -- way in conversations for months (dialogue.lua).
            pcall(function()
                local tw = typewriter(o)
                if tw then take(tw.TargetText:ToString(), st) end
            end)
        else
            -- A later story may open on a line already heard.
            st.line, st.raw = nil, nil
        end
        -- 250 ms hidden too: a line put up just after a slower hidden look
        -- and changed within it was lost (GPT, 2026-12-14). A look is one
        -- IsInViewport call while hidden.
        ExecuteInGameThreadWithDelay(250, look)
    end
    print("[VoyagerAccess] story: watching the overlay\n")
    look()
end

function M.install()
    pcall(function()
        require("popups").on_widget("WBP_SequentialStoryOverlay_C", function(p) M.watch(p) end)
    end)
    -- On the game thread, as every look is (main.lua's install is not).
    pcall(ExecuteInGameThread, function()
        for _, o in ipairs(FindAllOf("WBP_SequentialStoryOverlay_C") or {}) do
            local okp, p = pcall(function() return o:IsValid() and o:GetFullName():match("^%S+%s+(.+)$") end)
            if okp and p and p:find("^/Engine/Transient%.") then pcall(M.watch, p) end
        end
    end)
    if hooked then return end
    hooked = pcall(RegisterHook, HOOK, function(ctx, line)
        local okp, p = pcall(function() return ctx:get():GetFullName() end)
        if not okp or not p then return end
        -- A challenge result's story being typed (away missions): the
        -- mission reader looks at its window (awaymission.lua).
        if p:find("WBP_AwayMission_ChallengeResult", 1, true) then
            ExecuteInGameThread(function() pcall(function() require("awaymission").request_poll() end) end)
            return
        end
        if not p:find("WBP_SequentialStoryOverlay_C", 1, true) then return end
        overlay_path = p:match("^%S+%s+(.-WBP_SequentialStoryOverlay_C_%d+)")
        local okl, s = pcall(function() return line:get():ToString() end)
        s = okl and type(s) == "string" and clean(s) or ""
        if s ~= "" and s ~= last_line then
            last_line = s
            print("[VoyagerAccess] story: " .. s .. "\n")
            -- Not spoken: the overlay's lines are voiced (Q's opening,
            -- Casey, 2026-10-14: "we hear the dialog so we don't need
            -- the audio to be spoken via NVDA"). R still repeats one.
            require("dialogue").remember(s)
        end
    end)
    print("[VoyagerAccess] story: line hook " .. (hooked and "installed" or "not installed") .. "\n")
end

return M
