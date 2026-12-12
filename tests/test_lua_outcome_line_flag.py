"""dialogue.lua: Enter on an away mission's result with the line flag stuck off.

Casey's play, 2026-12-12: "Mission complete" took eight Enters and none moved
it on. The away mission window (WBP_Dialogue_Window_AwayMission) had
bLineFinished false although its text had finished playing, and the game
ignores the continue action until that flag is on. Calling the window's own
FinishShowingDialogueRow set it, and his next Enter closed the result (live
probe). The mod now does that when Enter comes with a result shown inside the
active window, its flag off and its text finished; never otherwise (GPT
review, 2026-12-12: not for an old result left under the next conversation;
Fable review: whatever the reason the Enter was not counted).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa
from tests.test_lua_continue_retry import STUBS

WIN = ("/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_1.WBP_Dialogue_Window_AwayMission_C_1")
OUTCOME = WIN + ".WidgetTree_1.DialogueConsequences.WidgetTree_2.WBP_AwayMissionOutcome"
OLD = ("/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_1.WBP_Dialogue_Window_AwayMission_C_9"
       ".WidgetTree_1.DialogueConsequences.WidgetTree_2.WBP_AwayMissionOutcome")


@unittest.skipIf(lupa is None, "lupa not installed")
class OutcomeLineFlagTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute("""
            package.loaded["screen"] = nil
            package.preload["screen"] = function() return setmetatable({ shown = function(o) return o.shown end },
                { __index = function() return function() end end }) end
            finish_calls = 0
            outcomes = {}
            win.DialogueText.SkipToLineEnd = function() end
            win.FinishShowingDialogueRow = function(self)
                finish_calls = finish_calls + 1
                self.bLineFinished = true
            end
            function FindAllOf(cls) if cls == "WBP_AwayMissionOutcome_C" then return outcomes end return {} end
            function add_outcome(path, shown)
                outcomes[#outcomes + 1] = { IsValid = function() return true end, shown = shown,
                    GetFullName = function() return "WBP_AwayMissionOutcome_C " .. path end }
            end
            local M = require('dialogue'); M.active = function() return win end
        """)
        self.g = self.lua.globals()
        self.lua.execute("win.GetFullName = function() return 'WBP_Dialogue_Window_AwayMission_C %s' end" % WIN)

    def press(self, outcome=OUTCOME, shown=True, flag=False, text_done=True, windows=None):
        if outcome:
            self.g.add_outcome(outcome, shown)
        self.lua.execute("open_list = { %s }" % ", ".join(repr(w) for w in (windows if windows is not None else [OUTCOME])))
        self.lua.execute("win.bLineFinished = %s" % ("true" if flag else "false"))
        self.lua.execute("win.DialogueText.HasFinishedPlayingLine = function() return %s end"
                         % ("true" if text_done else "false"))
        self.lua.execute("require('dialogue').continue()")
        return self.g.finish_calls

    def test_result_with_flag_off_sets_it(self):
        self.assertEqual(self.press(), 1)
        self.assertTrue(self.g.win.bLineFinished)

    def test_continue_still_sent(self):
        self.press()
        printed = list(self.g.printed.values())
        self.assertTrue(any("dialogue: continue" in str(s) for s in printed), printed)

    def test_set_whatever_the_reason(self):
        # Fable review: no window in the list (an away mission still marked
        # active gives "away mission"); the result in this window still counts.
        self.assertEqual(self.press(windows=[]), 1)

    # Negative twins: the call is made only in that one state.
    def test_flag_already_on_is_left_alone(self):
        self.assertEqual(self.press(flag=True), 0)

    def test_text_still_typing_is_left_alone(self):
        self.assertEqual(self.press(text_done=False), 0)

    def test_no_result_is_left_alone(self):
        self.assertEqual(self.press(outcome=None, windows=[]), 0)

    def test_hidden_result_is_left_alone(self):
        self.assertEqual(self.press(shown=False), 0)

    def test_old_result_of_another_window_is_left_alone(self):
        # GPT review: a result left up under the next conversation.
        self.assertEqual(self.press(outcome=OLD, windows=[OLD]), 0)


if __name__ == "__main__":
    unittest.main()
