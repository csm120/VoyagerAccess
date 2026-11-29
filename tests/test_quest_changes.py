"""quest.lua's M.changes decides what an objective update says. A goal that
went away was always called "Done": switching the Holodeck off brought back
"You need an active HOLO DECK" and dropped the training goal, which was said
as "Done: Wait until the crew completes..." (Dark Frontier, VM, 2026-10-18).

Runs the real Lua through lupa (py -3.11 -m pip install --user lupa); skipped
when lupa is not installed."""
import unittest
from pathlib import Path

try:
    import lupa
except ImportError:
    lupa = None

QUEST = Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts" / "quest.lua"

A = "You need an active HOLO DECK to proceed."
B = "Wait until the crew completes their simulation training."


@unittest.skipIf(lupa is None, "lupa not installed")
class ChangesTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime()
        self.lua.execute('''
package.preload["speech"] = function() return { say = function() end } end
package.preload["screen"] = function() return {} end
package.preload["popups"] = function() return {} end
package.preload["crumb"] = function() return { at = function() end } end
ExecuteInGameThreadWithDelay = function() end
''')
        self.q = self.lua.execute(QUEST.read_text(encoding="utf-8"))
        self.mk = self.lua.eval("function(name, g) return { { name = name, goals = { g } } } end")

    def test_finished_goal_is_done(self):
        said = self.q.changes(self.mk("Dark Frontier", A), self.mk("Dark Frontier, 20 cycles left", B))
        self.assertTrue(said.startswith("Done: You need an active HOLO DECK"), said)

    def test_goal_that_comes_back_puts_the_other_on_hold(self):
        on = self.mk("Dark Frontier", A)
        training = self.mk("Dark Frontier, 20 cycles left", B)
        self.q.changes(on, training)
        said = self.q.changes(training, on)
        self.assertNotIn("Done:", said)
        self.assertIn("On hold: Wait until the crew completes", said)


    def test_answered_call_is_not_said_as_done(self):
        # Casey, 2026-11-28: after the call ended, "Done: Accept COMMS
        # request" sounded like the request was still waiting. The new
        # objective is said alone, in every language the game ships
        # (ST_Questline_SharedStrings FormatQuestTrackerAnswerCall).
        nxt = "Develop a formula for the Sporocystian Toxin in the SCIENCE LABORATORY."
        for call in ("Accept COMMS request.", "COMMS-Anfrage annehmen",
                     "Odbierz połączenie przychodzące.", "接听通讯请求。"):
            said = self.q.changes(self.mk("Cold Fire", call), self.mk("Cold Fire", nxt))
            self.assertEqual(said, "Objective: Cold Fire: " + nxt, call)

    def test_any_wording_of_the_call_goal_after_a_call(self):
        # Casey's play, 2026-11-28: "Accept the COMMS request to start Kes and
        # Tanis's conversation." is one of about 30 wordings, unmatched by
        # text in most languages. Right after a call's conversation ends
        # (quest.after_call), the goal that went is not said as Done.
        kes = "Accept the COMMS request to start Kes and Tanis's conversation."
        nxt = "Follow Tanis to the Array."
        self.lua.execute("package.loaded['quest_test_call'] = true")
        self.q.after_call = self.lua.eval("function() return true end")
        said = self.q.changes(self.mk("Cold Fire", kes), self.mk("Cold Fire", nxt))
        self.assertEqual(said, "Objective: Cold Fire: " + nxt)

    def test_same_goal_without_a_call_is_done(self):
        # Negative twin: no call just ended, so it is said as usual.
        kes = "Accept the COMMS request to start Kes and Tanis's conversation."
        self.q.after_call = self.lua.eval("function() return false end")
        said = self.q.changes(self.mk("Cold Fire", kes), self.mk("Cold Fire", "Follow Tanis to the Array."))
        self.assertTrue(said.startswith("Done: Accept the COMMS request"), said)

    # Reviews (Fable, GPT), 2026-11-28.
    def test_call_with_a_second_goal_done_keeps_that_one(self):
        # A call goal and a hull goal in separate missions end in one update:
        # only the call's goal is left out.
        self.q.after_call = self.lua.eval("function() return true end")
        old = self.lua.eval("""function(a, b) return {
            { name = 'Cold Fire', goals = { a } }, { name = 'Hull Integrity Low', goals = { b } } } end""")(
            "Accept the COMMS request to start Kes and Tanis's conversation.", "Repair HULL to above 50%.")
        new = self.lua.eval("""function(c, d) return {
            { name = 'Cold Fire', goals = { c } }, { name = 'Hull Integrity Low', goals = { d } } } end""")(
            "Follow Tanis.", "Report to Main Engineering.")
        said = self.q.changes(old, new)
        self.assertIn("Done: Repair HULL to above 50%", said)
        self.assertNotIn("Kes and Tanis", said)

    def test_only_the_call_goal_gone_is_silent_not_a_full_reread(self):
        # With nothing else changed, the change is "" (say nothing), not nil,
        # which the caller takes as "read the whole tracker again".
        self.q.after_call = self.lua.eval("function() return true end")
        old = self.lua.eval("function(a, b) return { { name = 'Cold Fire', goals = { a, b } } } end")(
            "Accept COMMS request.", "Follow Tanis.")
        new = self.mk("Cold Fire", "Follow Tanis.")
        self.assertEqual(self.q.changes(old, new), "")

    def test_old_call_does_not_silence_a_later_conversation(self):
        # A call whose conversation ended with no goal change: minutes later
        # another conversation's goal is said as usual.
        self.lua.execute("""
            package.loaded['dialogue'] = { seen_at = 0 }
            local c = os.clock
            CLOCK = 100
            os.clock = function() return CLOCK end
        """)
        self.q.call_answered()
        self.lua.execute("package.loaded['dialogue'].seen_at = 101; CLOCK = 102")
        self.assertTrue(self.q.after_call())
        self.lua.execute("CLOCK = 110")
        self.assertFalse(self.q.after_call())
        self.lua.execute("package.loaded['dialogue'].seen_at = 700; CLOCK = 701")
        self.assertFalse(self.q.after_call())

    def test_marker_clears_itself_without_a_tracker_change(self):
        # Fable re-review: only after_call cleared the marker, and nothing
        # calls it between tracker changes, so a conversation minutes later
        # still looked like the call's. call_answered now watches for the
        # call's conversation to end.
        self.lua.execute("""
            package.loaded['dialogue'] = { seen_at = 0, active = function() return DLG_UP end }
            CLOCK = 100
            os.clock = function() return CLOCK end
            DLG_UP = false
            LATER = {}
            ExecuteInGameThreadWithDelay = function(ms, fn) LATER[#LATER + 1] = fn end
            function run_later()
                local list = LATER
                LATER = {}
                for _, fn in ipairs(list) do fn() end
            end
        """)
        self.q.call_answered()
        self.lua.execute("DLG_UP = true; package.loaded['dialogue'].seen_at = 101; CLOCK = 101; run_later()")
        self.lua.execute("DLG_UP = false; CLOCK = 105; run_later()")
        # Minutes later another conversation ends; its goal is said.
        self.lua.execute("package.loaded['dialogue'].seen_at = 400; CLOCK = 401")
        self.assertFalse(self.q.after_call())

    def test_answered_call_with_another_goal_done_keeps_that_one(self):
        old = self.lua.eval("function(a, b) return { { name = 'Cold Fire', goals = { a, b } } } end")(
            "Accept COMMS request.", B)
        said = self.q.changes(old, self.mk("Cold Fire", A))
        self.assertTrue(said.startswith("Done: " + B[:-1]), said)
        self.assertNotIn("COMMS", said)

    def test_goal_back_after_real_progress_is_still_done(self):
        # "Accept COMMS request" done, research added; minutes later the
        # research is finished and COMMS comes back as the next step.
        comms = self.mk("Endgame", "Accept COMMS request.")
        research = self.mk("Endgame", "Research Admiral Janeway's medical data in the SCIENCE LABORATORY.")
        self.q.changes(comms, research)
        self.lua.execute("local c = os.clock; local base = c(); os.clock = function() return c() + 60 end")
        said = self.q.changes(research, comms)
        self.assertIn("Done: Research Admiral Janeway", said)
        self.assertNotIn("On hold", said)

    def test_goal_back_long_after_but_right_after_a_room_change_is_on_hold(self):
        # Dark Frontier, VM, 2026-10-22: the Holodeck switched off minutes
        # after the training began; "Done: Wait until..." was said.
        on = self.mk("Dark Frontier", A)
        training = self.mk("Dark Frontier, 20 cycles left", B)
        self.q.changes(on, training)
        self.lua.execute('''
local c = os.clock; os.clock = function() return c() + 300 end
package.loaded["ship"] = { state_lost_at = os.clock() - 1 }
''')
        said = self.q.changes(training, on)
        self.assertNotIn("Done:", said)
        self.assertIn("On hold: Wait until the crew completes", said)

    def test_after_a_reload_a_room_loss_still_holds(self):
        # The requirement was never seen done in this run (a save loaded with
        # the Holodeck on), then deck 6's Life Support went off.
        on = self.mk("Dark Frontier", A)
        training = self.mk("Dark Frontier, 20 cycles left", B)
        self.lua.execute('package.loaded["ship"] = { state_lost_at = os.clock() + 0.5 }')
        said = self.q.changes(training, on)
        self.assertIn("On hold: Wait until the crew completes", said)

    def test_goal_finishing_as_a_room_goes_off_is_still_done(self):
        # A research that completes in the same moment some room is switched
        # off, with nothing new in its mission, is done (Fable review).
        before = self.lua.eval('''function() return {
            { name = "Endgame", goals = { "Research Admiral Janeway's medical data.", "Collect 50 Dilithium." } } } end''')()
        after = self.mk("Endgame", "Collect 50 Dilithium.")
        self.lua.execute('package.loaded["ship"] = { state_lost_at = os.clock() }')
        said = self.q.changes(before, after)
        self.assertIn("Done: Research Admiral Janeway", said)
        self.assertNotIn("On hold", said)

    def test_room_back_on_finishes_the_requirement(self):
        # Then Life Support on: the requirement goes, the training returns.
        on = self.mk("Dark Frontier", A)
        training = self.mk("Dark Frontier, 20 cycles left", B)
        self.lua.execute('package.loaded["ship"] = { state_lost_at = os.clock() - 30 }')
        said = self.q.changes(on, training)
        self.assertIn("Done: You need an active HOLO DECK", said)
        self.assertNotIn("On hold", said)

    def test_room_change_long_ago_does_not_hold(self):
        # The negative twin: the same return with the last room change far
        # back is still "Done".
        on = self.mk("Dark Frontier", A)
        training = self.mk("Dark Frontier, 20 cycles left", B)
        self.q.changes(on, training)
        self.lua.execute('''
local c = os.clock; os.clock = function() return c() + 300 end
package.loaded["ship"] = { state_lost_at = os.clock() - 200 }
''')
        said = self.q.changes(training, on)
        self.assertIn("Done: Wait until the crew completes", said)


if __name__ == "__main__":
    unittest.main()
