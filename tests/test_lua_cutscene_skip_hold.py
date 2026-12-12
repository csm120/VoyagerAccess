"""Shift+Enter skips a cutscene that ignored the direct skip calls.

Casey's play, 2026-12-11 (sector 11, after Harry Kim's "A Borg Sphere is
approaching"): the mod said "Skipping" twice and the cutscene played on for
about 30 s. The skip called the pawn's OnSkipActionStarted and
OnSkipActionTriggered directly; the pawn also has OnSkipActionOngoing, a
held input. Now, when the cutscene is still playing 1 s later, the pawn's
own SkipCutsceneAction is held through the game's input for 1.5 s, as Set
course's hold is. Runs the real dialogue.lua under lupa.
"""
import unittest

from tests.test_lua_cutscene_start import STUBS, SCRIPTS, lupa

DRIVE = r"""
cutscene = true
injected, loops, cancelled = 0, {}, 0
skip_action = { IsValid = function() return true end }
pawn = { IsValid = function() return true end,
         GetFullName = function() return "STVCutscenePawn /Game/Maps/X.X:PersistentLevel.Pawn_1" end,
         SkipCutsceneAction = skip_action,
         OnSkipActionStarted = function() end, OnSkipActionTriggered = function() end }
sub.InjectInputVectorForAction = function(_, a) if a == skip_action then injected = injected + 1 end end
local base = FindAllOf
function FindAllOf(cls) if cls == "STVCutscenePawn" then return { pawn } end return base(cls) end
function LoopInGameThreadWithDelay(ms, fn) loops[#loops + 1] = fn return #loops end
function CancelDelayedAction() cancelled = cancelled + 1 end
function tick(n) for _ = 1, n do for _, f in ipairs(loops) do f() end end end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class CutsceneSkipHoldTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('dialogue'))")
        self.lua.execute("require('dialogue').active = function() return nil end")
        self.g = self.lua.globals()

    def wait(self, looks=10):
        # The first second: one look every 100 ms; a look that stops ends it.
        for _ in range(looks):
            self.g.step()

    def test_skip_said(self):
        # Guards the stubs: the direct skip ran.
        self.M.skip()
        self.assertEqual(list(self.g.said.values()), ["Skipping"])

    def test_cutscene_still_playing_holds_the_skip_input(self):
        self.M.skip()
        self.wait()                     # 1 s later: still playing
        self.g.tick(5)
        self.assertGreater(self.g.injected, 0)

    def test_cutscene_ended_no_hold(self):
        # Negative twin: the direct calls skipped it; nothing is held.
        self.M.skip()
        self.g.cutscene = False
        self.wait()
        self.g.tick(5)
        self.assertEqual(self.g.injected, 0)

    def test_hold_stops_when_the_cutscene_ends(self):
        self.M.skip()
        self.wait()
        self.g.tick(2)
        n = self.g.injected
        self.g.cutscene = False
        self.g.tick(3)
        self.assertEqual(self.g.injected, n)

    # GPT and Fable reviews, 2026-12-12.
    def test_next_cutscene_is_not_skipped(self):
        # The skip worked; another cutscene began within the second.
        self.M.skip()
        self.wait(3)
        self.g.cutscene = False
        self.wait(1)
        self.g.cutscene = True
        self.wait(10)
        self.g.tick(5)
        self.assertEqual(self.g.injected, 0)

    # GPT re-review, 2026-12-12: the pawn replaced between two looks with
    # the cutscene input still on; the next cutscene's skip was held.
    def new_pawn(self):
        self.lua.execute("""
            new_action = { IsValid = function() return true end }
            pawn = { IsValid = function() return true end,
                     GetFullName = function() return "STVCutscenePawn /Game/Maps/X.X:PersistentLevel.Pawn_2" end,
                     SkipCutsceneAction = new_action }
            new_injected = 0
            local old = sub.InjectInputVectorForAction
            sub.InjectInputVectorForAction = function(s, a, ...)
                if a == new_action then new_injected = new_injected + 1 end
                return old(s, a, ...)
            end
        """)

    def test_new_pawn_within_the_second_is_not_skipped(self):
        self.M.skip()
        self.wait(3)
        self.new_pawn()
        self.wait(10)
        self.g.tick(5)
        self.assertEqual((self.g.injected, self.g.new_injected), (0, 0))

    def test_new_pawn_during_the_hold_stops_it(self):
        self.M.skip()
        self.wait()
        self.g.tick(2)
        n = self.g.injected
        self.new_pawn()
        self.g.tick(3)
        self.assertEqual((self.g.injected, self.g.new_injected), (n, 0))

    def test_new_sequence_on_the_same_pawn_is_not_skipped(self):
        self.lua.execute("seq = { IsValid = function() return true end, GetFullName = function() return 'Seq_1' end }"
                         "; pawn.SequenceActor = seq")
        self.M.skip()
        self.wait(3)
        self.lua.execute("pawn.SequenceActor = { IsValid = function() return true end, GetFullName = function() return 'Seq_2' end }")
        self.wait(10)
        self.g.tick(5)
        self.assertEqual(self.g.injected, 0)

    def test_same_sequence_still_held(self):
        # Negative twin: the sequence read, unchanged: held as before.
        self.lua.execute("pawn.SequenceActor = { IsValid = function() return true end, GetFullName = function() return 'Seq_1' end }")
        self.M.skip()
        self.wait()
        self.g.tick(3)
        self.assertEqual(self.g.injected, 3)

    def test_conversation_stops_the_hold(self):
        self.M.skip()
        self.wait()
        self.g.tick(2)
        n = self.g.injected
        self.assertGreater(n, 0)
        self.lua.execute("require('dialogue').active = function() return {} end")
        self.g.tick(3)
        self.assertEqual(self.g.injected, n)

    def test_objects_found_again_each_tick(self):
        # The pawn's action replaced mid-hold: the new one is held.
        self.M.skip()
        self.wait()
        self.g.tick(1)
        self.lua.execute("""
            new_action = { IsValid = function() return true end }
            pawn.SkipCutsceneAction = new_action
            new_injected = 0
            local old = sub.InjectInputVectorForAction
            sub.InjectInputVectorForAction = function(s, a, ...)
                if a == new_action then new_injected = new_injected + 1 end
                return old(s, a, ...)
            end
        """)
        self.g.tick(3)
        self.assertEqual(self.g.new_injected, 3)


if __name__ == "__main__":
    unittest.main()
