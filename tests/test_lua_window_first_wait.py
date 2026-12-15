"""A window whose focus the game sets itself waits before the mod's list speaks.

Casey's play, 2026-12-14 20:16:22: the Q Trials Trial Results window
(WBP_SandboxSectorResult_C) was read, the mod's window button list said its
first button, "Borg nanites 0, 1 of 13", and 0.29 s later the game put focus
on the first hero ("Hero: Joe Carey ..."). The list's first button now waits
(first_button_wait); real focus inside the wait drops the list unsaid (the
look clears `virtual` whenever a button has real focus). Runs the real
focus.lua under lupa; the timing in the game is checked by hearing.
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
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""

RESULT = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_SandboxSectorResult_C_2147390490"


@unittest.skipIf(lupa is None, "lupa not installed")
class WindowFirstWaitTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")

    def test_trial_results_waits_for_the_games_focus(self):
        self.assertGreaterEqual(self.M.first_button_wait(RESULT), 0.5)

    # Negative twins: other windows speak their first button at once.
    def test_other_windows_do_not_wait(self):
        for p in ("/Engine/Transient.X:WBP_LeaveSector_C_1",
                  "/Engine/Transient.X:WBP_ResearchReport_C_4",
                  "/Engine/Transient.X:WBP_SandboxSectorResultEntry_C_4"):
            with self.subTest(p=p):
                self.assertEqual(self.M.first_button_wait(p), 0)

    def test_no_window_does_not_wait(self):
        self.assertEqual(self.M.first_button_wait(None), 0)


if __name__ == "__main__":
    unittest.main()
