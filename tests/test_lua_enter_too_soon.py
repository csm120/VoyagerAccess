"""Enter presses a conversation choice only once its label has been said.

Casey's play, 2026-12-14 20:37:59: Enter on CLOSE REPORT closed the research
report, Tuvok's Final Warning opened at once and the game put focus on its
first choice, and a second Enter 29 ms later (a bounce, now refused by the
helper) clicked "We must increase MORALE or this is the end." before it was
said; the event stayed Active and the game stayed paused. The first guard,
by time and key count, had holes (GPT review, 2026-12-15: a third Enter at
150 ms, a new choice set replacing an old one), so the rule is now the one
the sector choices already had: the choice must be the one last said
(heard_choice). Runs the real focus.lua under lupa (choice_unheard).
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
local nop = setmetatable({}, { __index = function() return function() end end })
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "ship", "construction", "text", "hints", "tr" }) do
    package.preload[m] = function() return nop end
end
package.preload["popups"] = function()
    return setmetatable({ SAVE_WARNINGS = {}, ROOM_WARNINGS = {} }, { __index = function() return function() end end })
end
package.preload["dialogue"] = function()
    return setmetatable({ is_choice = function() return false end }, { __index = function() return function() end end })
end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""

G = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2."
CHOICE = G + "WBP_MultipleChoice_Button_C_5"
CHOICE2 = G + "WBP_MultipleChoice_Button_C_6"
CANCEL = G + "WBP_LeaveSector_C_9.WidgetTree_1.CancelButton"


@unittest.skipIf(lupa is None, "lupa not installed")
class ChoiceUnheardTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")

    def heard(self, path):
        set_up = self.lua.eval("""function(fn, value)
            local i = 1
            while true do
                local n = debug.getupvalue(fn, i)
                if n == nil then error("heard_choice not found") end
                if n == "heard_choice" then debug.setupvalue(fn, i, value) return end
                i = i + 1
            end
        end""")
        set_up(self.M.choice_unheard, path)

    def test_a_choice_the_game_just_focused_is_not_pressed(self):
        self.heard(None)
        self.assertTrue(self.M.choice_unheard(CHOICE))

    def test_any_number_of_quick_enters_stay_refused(self):
        # The old guard let the third Enter through at 150 ms.
        self.heard(None)
        for _ in range(3):
            self.assertTrue(self.M.choice_unheard(CHOICE))

    def test_a_new_choice_replacing_a_heard_one(self):
        self.heard(CHOICE)
        self.assertTrue(self.M.choice_unheard(CHOICE2))

    def test_a_choice_read_by_the_window_counts_as_heard(self):
        # Opus review, 2026-12-15: a side mission offer's option 1 is said
        # by popups through current_label, not the focus look; its first
        # Enter was refused.
        self.heard(None)
        self.lua.execute('package.loaded["screen"] = { shown = function() return true end }')
        self.lua.execute('StaticFindObject = function() return { IsValid = function() return true end } end')
        set_up = self.lua.eval("""function(fn, name, value)
            local i = 1
            while true do
                local n = debug.getupvalue(fn, i)
                if n == nil then error(name) end
                if n == name then debug.setupvalue(fn, i, value) return end
                i = i + 1
            end
        end""")
        set_up(self.M.current_label, "current", CHOICE)
        set_up(self.M.current_label, "label_for", self.lua.eval('function() return "Accept the mission" end'))
        self.assertTrue(self.M.current_label())
        self.assertFalse(self.M.choice_unheard(CHOICE))

    def test_the_same_choice_with_new_wording_is_not_heard(self):
        # GPT review round 3: the path alone let new wording through.
        self.M.mark_heard(CHOICE, "Accept the mission, 1 of 2")
        self.assertTrue(self.M.choice_unheard(CHOICE, "Refuse the mission, 1 of 2"))

    def test_the_same_wording_is_heard(self):
        # Negative twin: the position may differ, the words do not.
        self.M.mark_heard(CHOICE, "Accept the mission, 1 of 2")
        self.assertFalse(self.M.choice_unheard(CHOICE, "Accept the mission"))

    def test_f1_over_a_choice_unhears_it(self):
        # GPT final review: F1 cut off the option as it was read; Enter
        # then took it.
        self.M.mark_heard(CHOICE, "Accept the mission, 1 of 2")
        self.M.key_unhears("f1")
        self.assertTrue(self.M.choice_unheard(CHOICE))

    def test_an_arrow_keeps_it_heard(self):
        # Negative twin: arrows and Enter say or take the choice.
        self.M.mark_heard(CHOICE, "Accept the mission, 1 of 2")
        self.M.key_unhears("down")
        self.M.key_unhears("enter")
        self.assertFalse(self.M.choice_unheard(CHOICE))

    # Negative twins.
    def test_the_choice_just_said_is_pressed(self):
        self.heard(CHOICE)
        self.assertFalse(self.M.choice_unheard(CHOICE))

    def test_not_a_conversation_choice(self):
        self.heard(None)
        self.assertFalse(self.M.choice_unheard(CANCEL))

    def test_no_path(self):
        self.heard(None)
        self.assertFalse(self.M.choice_unheard(None))


if __name__ == "__main__":
    unittest.main()
