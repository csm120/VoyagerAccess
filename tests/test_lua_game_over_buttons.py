"""Game Over's buttons work from the keyboard.

Casey's play, 2026-12-11: the ship was destroyed, and Enter on Restart Sector
(the Game Over window's AlternativeButton) twice did nothing: the game did
not take the mod's HandleButtonClicked, though all three buttons were
enabled. The window's own OnAlternativeClicked (UGXCommonInfoWidget) closed
it and loaded the sector at once (probe in his game). Now, when the window
is still up 0.5 s after the click and no other key came, its own handler for
that button runs. Runs the real focus.lua under lupa (info_click_fallback).
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

DRIVE = r"""
queue = {}
function ExecuteInGameThreadWithDelay(ms, fn) queue[#queue + 1] = fn end
key_count, press_count, shown, called = 5, 2, true, {}
package.loaded["keys"] = setmetatable({}, { __index = function(_, k) if k == "key_count" then return key_count end
    if k == "press_count" then return press_count end end })
package.loaded["screen"] = { shown = function() return shown end }
activated, open = true, {}
local win = { IsValid = function() return true end, IsActivated = function() return activated end }
for _, h in ipairs({ "OnAcceptClicked", "OnAlternativeClicked", "OnCloseClicked" }) do
    win[h] = function() called[#called + 1] = h end
end
function StaticFindObject(p) if p:find("WBP_GameOver_C_1$") then return win end return nil end
WIN = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_GameOver_C_1"
function run() for _, f in ipairs(queue) do f() end queue = {} end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class GameOverButtonTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('focus'))")
        self.lua.execute("require('popups').open_windows = function() return open end")
        self.g = self.lua.globals()

    def press(self, button, win=None):
        win = win or self.g.WIN
        return self.M.info_click_fallback(win, win + ".WidgetTree_3." + button, 5)

    def called(self):
        return list(self.g.called.values())

    def test_restart_sector_ignored_click_runs_the_handler(self):
        self.assertTrue(self.press("AlternativeButton"))
        self.g.run()
        self.assertEqual(self.called(), ["OnAlternativeClicked"])

    def test_each_button_has_its_handler(self):
        self.press("AcceptButton")
        self.press("CloseButton")
        self.g.run()
        self.assertEqual(self.called(), ["OnAcceptClicked", "OnCloseClicked"])

    # Negative twins.
    def test_window_closed_by_the_click_nothing_more(self):
        self.press("AlternativeButton")
        self.g.shown = False
        self.g.run()
        self.assertEqual(self.called(), [])

    def test_another_key_since_nothing_more(self):
        self.press("AlternativeButton")
        self.g.key_count = 6
        self.g.run()
        self.assertEqual(self.called(), [])

    # GPT re-review, 2026-12-12: Tab or a mouse button after Enter counts
    # as press_count only, and the restart still ran.
    def test_tab_or_a_game_key_since_nothing_more(self):
        self.press("AlternativeButton")
        self.g.press_count = 3
        self.g.run()
        self.assertEqual(self.called(), [])

    # GPT and Fable reviews, 2026-12-12: a click the game took can leave the
    # window shown, deactivated or with its load on screen.
    def test_deactivated_window_nothing_more(self):
        self.press("AlternativeButton")
        self.g.activated = False
        self.g.run()
        self.assertEqual(self.called(), [])

    def test_loading_screen_up_nothing_more(self):
        self.press("AlternativeButton")
        self.lua.execute("open = { '/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_Loading_Screen_C_7' }")
        self.g.run()
        self.assertEqual(self.called(), [])

    def test_other_windows_untouched(self):
        other = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_GreyModeRestoreInfoWidget_C_1"
        self.assertFalse(self.press("AlternativeButton", other))
        self.assertEqual(len(self.g.queue), 0)


if __name__ == "__main__":
    unittest.main()
