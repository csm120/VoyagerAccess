"""story.lua: the story overlay's lines read from the overlay itself.

Casey's play, 2026-12-14: none of the ending's Admiral's Log lines ("We've
lost the Mars Defense Perimeter...") were said. They are typed onto
WBP_SequentialStoryOverlay_C by the game's C++, so the PlayLine hook never
fired (in the VM it did not fire for Q's Q Trials opening either), and
story.lua did not speak overlay lines at all, because Q's openings are voiced.
The endings have no voice (only music). Runs the real story.lua under lupa
with the game stubbed: the overlay, its typewriter and the playing scene.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
said = {}
remembered = {}
delayed = {}
package.preload["speech"] = function()
    return setmetatable({ say = function(t, i) said[#said + 1] = { t, i } end },
        { __index = function() return function() end end })
end
package.preload["dialogue"] = function()
    return { remember = function(t) remembered[#remembered + 1] = t end }
end
package.preload["text"] = function() return { prep = function(s) return s end } end
package.preload["screen"] = function() return { shown = function() return true end } end
package.preload["popups"] = function() return { on_widget = function() end } end
package.preload["crumb"] = function() return setmetatable({}, { __index = function() return function() end end }) end
line = ""
up = true
alive = true
local function text(s) return { ToString = function() return s end } end
tw = { IsValid = function() return alive end,
       GetFullName = function() return "WBP_TypeWriterRichTextBlock_C /Engine/Transient.X.WBP_SequentialStoryOverlay_C_1.WidgetTree.TypeWriterText" end }
setmetatable(tw, { __index = function(_, k) if k == "TargetText" then return text(line) end end })
overlay = { IsValid = function() return alive end, IsInViewport = function() return up end,
            GetFullName = function() return "WBP_SequentialStoryOverlay_C /Engine/Transient.X.WBP_SequentialStoryOverlay_C_1" end }
package.preload["rooms"] = function()
    return { parts_of = function(o) if o == overlay then return { TypeWriterText = tw } end return {} end }
end
scene = "/Game/STVoyager/LibSequences/Sequences/Sce_Endgame/Seq_Endgame_Ending03.Seq_Endgame_Ending03"
playing = true
local actor = { IsValid = function() return true end,
    GetSequence = function() return { GetFullName = function() return "LevelSequence " .. scene end } end,
    SequencePlayer = { IsValid = function() return true end, IsPlaying = function() return playing end } }
function FindAllOf(cls) if cls == "LevelSequenceActor" then return { actor } end return {} end
function StaticFindObject(p)
    if p == "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_1" then return overlay end
    if p == "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_1.WidgetTree.TypeWriterText" then return tw end
    return nil
end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = fn end
function step()
    local d = delayed
    delayed = {}
    for _, fn in ipairs(d) do fn() end
    return #d
end
"""

OVERLAY = "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_1"
INTRO = "/Game/STVoyager/LibSequences/Sequences/Sce_Equinox_Intro/Seq_Voyager_Intro01.Seq_Voyager_Intro01"


@unittest.skipIf(lupa is None, "lupa not installed")
class StoryOverlayTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('story'))")

    def said(self):
        return [(t[1], t[2]) for t in self.lua.eval("said").values()]

    def remembered(self):
        return list(self.lua.eval("remembered").values())

    def show(self, line, steps=2):
        self.lua.globals().line = line
        for _ in range(steps):
            self.lua.execute("step()")

    def test_ending_lines_are_said_once_each_and_queued(self):
        self.M.watch(OVERLAY)
        self.show("Admiral's Log, Kathryn Janeway. 2385.")
        self.show("We've lost the Mars Defense Perimeter.")
        self.show("We've lost the Mars Defense Perimeter.")
        self.assertEqual(self.said(), [
            ("Admiral's Log, Kathryn Janeway. 2385.", False),
            ("We've lost the Mars Defense Perimeter.", False),
        ])
        self.assertEqual(self.remembered(), [
            "Admiral's Log, Kathryn Janeway. 2385.",
            "We've lost the Mars Defense Perimeter.",
        ])

    def test_markup_and_empty_lines(self):
        self.M.watch(OVERLAY)
        self.show("")
        self.show("A child forced to adapt, Icheb lost his warmth to <italic>Voyager</>'s harsh reality.")
        self.assertEqual(self.said(), [("A child forced to adapt, Icheb lost his warmth to Voyager's harsh reality.", False)])

    def test_voiced_intro_is_remembered_not_said(self):
        self.lua.globals().scene = INTRO
        self.M.watch(OVERLAY)
        self.show("The grand, heroic odyssey everyone has heard of.")
        self.assertEqual(self.said(), [])
        self.assertEqual(self.remembered(), ["The grand, heroic odyssey everyone has heard of."])

    def test_intro_scene_not_playing_does_not_silence(self):
        # Negative twin of the voiced test: an intro scene left in the level
        # but not playing is not a voiced narration.
        self.lua.globals().scene = INTRO
        self.lua.globals().playing = False
        self.M.watch(OVERLAY)
        self.show("It's been years since Voyager flew through that Transwarp Hub.")
        self.assertEqual(self.said(), [("It's been years since Voyager flew through that Transwarp Hub.", False)])

    def test_watch_ends_when_the_overlay_is_gone(self):
        self.M.watch(OVERLAY)
        self.show("End Log.")
        self.lua.execute("alive = false")
        n = 0
        while self.lua.eval("step()") > 0 and n < 20:
            n += 1
        self.assertLess(n, 20)
        self.assertEqual(self.lua.eval("#delayed"), 0)

    def test_same_line_said_again_after_the_overlay_was_hidden(self):
        self.M.watch(OVERLAY)
        self.show("End Log.")
        self.lua.execute("up = false")
        self.show("End Log.")
        self.lua.execute("up = true")
        self.show("End Log.")
        self.assertEqual(self.said(), [("End Log.", False), ("End Log.", False)])

    def test_a_second_watch_of_the_same_overlay_does_not_double(self):
        self.M.watch(OVERLAY)
        self.M.watch(OVERLAY)
        self.show("End Log.")
        self.assertEqual(self.said(), [("End Log.", False)])
        self.assertLessEqual(self.lua.eval("#delayed"), 1)

    def test_a_second_hidden_overlay_does_not_silence_the_first(self):
        # GPT review, 2026-12-14: a new overlay made while one is up ended
        # the first one's watch, and its next line was lost.
        self.lua.execute("""
            overlay2 = { IsValid = function() return true end, IsInViewport = function() return false end }
            local old = StaticFindObject
            function StaticFindObject(p)
                if p == "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2" then return overlay2 end
                return old(p)
            end
        """)
        self.M.watch(OVERLAY)
        self.show("Admiral's Log, Kathryn Janeway.")
        self.M.watch("/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2")
        self.show("The year is 2385.")
        self.assertEqual(self.said(), [("Admiral's Log, Kathryn Janeway.", False), ("The year is 2385.", False)])

    def test_an_intro_on_the_games_own_sequence_actor_is_voiced(self):
        # Fable review: FindAllOf skips subclasses, and the cutscene pawn's
        # actor is an STVLevelSequenceActor.
        self.lua.globals().scene = INTRO
        self.lua.execute("""
            local a = FindAllOf("LevelSequenceActor")[1]
            function FindAllOf(cls) if cls == "STVLevelSequenceActor" then return { a } end return {} end
        """)
        self.M.watch(OVERLAY)
        self.show("The grand, heroic odyssey everyone has heard of.")
        self.assertEqual(self.said(), [])

    def test_two_overlays_up_at_once_do_not_repeat(self):
        # Fable re-review: watches running together shared last_line, so two
        # overlays both up with different lines said both every look.
        self.lua.execute("""
            local tw2 = { IsValid = function() return true end,
                GetFullName = function() return "X /Engine/Transient.X.WBP_SequentialStoryOverlay_C_2.WidgetTree.TypeWriterText" end,
                TargetText = { ToString = function() return "Second overlay line." end } }
            overlay2 = { IsValid = function() return true end, IsInViewport = function() return true end }
            local old = StaticFindObject
            function StaticFindObject(p)
                if p == "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2" then return overlay2 end
                if p == "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2.WidgetTree.TypeWriterText" then return tw2 end
                return old(p)
            end
            local rooms = require("rooms")
            local old_parts = rooms.parts_of
            rooms.parts_of = function(o) if o == overlay2 then return { TypeWriterText = tw2 } end return old_parts(o) end
        """)
        self.M.watch(OVERLAY)
        self.M.watch("/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2")
        self.show("First overlay line.", steps=4)
        self.assertEqual(sorted(s for s, _ in self.said()), ["First overlay line.", "Second overlay line."])

    def test_active_while_any_watched_overlay_is_up(self):
        # GPT re-review: a second overlay gone made active() false while the
        # first was still up.
        self.lua.execute("""
            alive2 = true
            overlay2 = { IsValid = function() return alive2 end, IsInViewport = function() return alive2 end }
            local old = StaticFindObject
            function StaticFindObject(p)
                if p == "/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2" then return overlay2 end
                return old(p)
            end
        """)
        self.M.watch(OVERLAY)
        self.M.watch("/Engine/Transient.X.WBP_SequentialStoryOverlay_C_2")
        self.lua.execute("alive2 = false")
        self.assertTrue(self.M.active())

    def test_an_intro_scene_whose_player_fails_is_not_voiced(self):
        self.lua.globals().scene = INTRO
        self.lua.execute("actor_player_fails = true")
        self.lua.execute("""
            for _, a in ipairs(FindAllOf("LevelSequenceActor")) do
                a.SequencePlayer = setmetatable({}, { __index = function() error("no player") end })
            end
        """)
        self.M.watch(OVERLAY)
        self.show("End Log.")
        self.assertEqual(self.said(), [("End Log.", False)])

    def test_active_only_while_in_the_viewport(self):
        self.M.watch(OVERLAY)
        self.show("End Log.")
        self.assertTrue(self.M.active())
        self.lua.execute("up = false")
        self.assertFalse(self.M.active())

    def test_install_scan_runs_on_the_game_thread(self):
        self.lua.execute("""
            queued = 0
            function ExecuteInGameThread(fn) queued = queued + 1 end
            local old = FindAllOf
            function FindAllOf(c) if c == "WBP_SequentialStoryOverlay_C" then return { overlay } end return old(c) end
        """)
        self.M.install()
        self.assertEqual(self.said(), [])
        self.assertEqual(self.lua.eval("#delayed"), 0)
        self.assertGreaterEqual(self.lua.eval("queued"), 1)

    def test_a_line_shown_while_hidden_is_not_waited_on_for_a_second(self):
        # Hidden looks come as often as shown ones, so a line put up and
        # changed within a second is not lost.
        self.lua.execute("""
            delays = {}
            function ExecuteInGameThreadWithDelay(ms, fn) delays[#delays + 1] = ms delayed[#delayed + 1] = fn end
            up = false
        """)
        self.M.watch(OVERLAY)
        self.lua.execute("step()")
        self.assertEqual(max(self.lua.eval("delays").values()), 250)


if __name__ == "__main__":    unittest.main()
