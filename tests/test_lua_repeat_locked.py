"""dialogue.lua's R in an event with locked options.

Casey, 2026-11-29: the event window no longer reads its locked options when
it opens; R reads only them (the event's text before them was a lot to
listen through), and R again within 5 seconds reads the event's text. With
no locked options, R reads the event again. Runs the real dialogue.lua
under lupa with the game stubbed.
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

EVENT = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_1.WBP_POIMultipleChoice_C_5"

STUBS = r"""
said = {}
locked = ""
event_text = "Small Debris Field. We detected a small debris field."
package.preload["speech"] = function() return { say = function(t, i) said[#said + 1] = t end } end
package.preload["screen"] = function() return { shown = function() return true end } end
package.preload["techtree"] = function() return { open = function() return false end } end
package.preload["events"] = function() return { locked_summary = function() return locked end } end
package.preload["popups"] = function() return {
    open_windows = function() return { EVENT_PATH } end,
    text_under = function(p) return event_text end,
} end
for _, m in ipairs({ "crumb", "keys", "focus", "help", "tr", "text", "hints", "story", "quest",
        "awaymission", "combat", "view", "system", "language", "timing" }) do
    if not package.preload[m] then
        package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
    end
end
print = function() end
function FindFirstOf() return nil end
function FindAllOf() return {} end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class RepeatLockedTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.globals().EVENT_PATH = EVENT
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('dialogue'))")

    def said(self):
        return list(self.lua.globals().said.values())

    def test_r_reads_only_the_locked_options(self):
        self.lua.globals().locked = "Locked: Recycle the remnants. Needs Waste Disassembler level 1."
        self.M.repeat_line()
        self.assertEqual(self.said(), ["Locked: Recycle the remnants. Needs Waste Disassembler level 1."])

    def test_r_again_reads_the_event(self):
        self.lua.globals().locked = "Locked: Recycle the remnants."
        self.M.remember("A toast that came since.")
        self.M.repeat_line()
        self.M.repeat_line()
        self.assertEqual(self.said()[1], "Small Debris Field. We detected a small debris field.")

    def test_r_again_after_the_result_does_not_read_the_old_story(self):
        # Enter on an option between the two Rs: the window now shows the
        # result, and the old story is not read (GPT and Fable reviews).
        self.lua.globals().locked = "Locked: Recycle the remnants."
        self.M.repeat_line()
        self.lua.execute('locked = ""; event_text = "Outcome: good. 88 Tritanium."')
        self.M.repeat_line()
        self.assertNotIn("Small Debris Field. We detected a small debris field.", self.said())

    def test_no_locked_options_r_reads_the_event(self):
        # Negative twin: without locked options the event's text, as before.
        self.M.repeat_line()
        self.assertEqual(self.said(), ["Small Debris Field. We detected a small debris field."])


if __name__ == "__main__":
    unittest.main()
