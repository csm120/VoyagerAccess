"""Backspace closes a room window when there is nothing smaller to back out of.

Casey's play, 2026-11-28: in the Engineering Office window Backspace said
"Nothing to go back to" and only Escape closed it. Casey chose (2026-11-28)
that Backspace closes a game room window too; Escape is unchanged. Runs the
real focus.lua under lupa with the game stubbed (focus.close_room_window,
which go_back calls before "Nothing to go back to"). That the window's back
action really closes it in the game is from the Escape path's own use of it
(a damaged Aeroshuttle Bay, VM, 2026-10-16), and is checked by hearing.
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
for _, m in ipairs({ "speech", "crumb", "keys", "popups", "ship", "construction", "text", "hints", "tr" }) do
    package.preload[m] = function() return nop end
end
OPEN = {}
package.preload["popups"] = function()
    return setmetatable({ SAVE_WARNINGS = {}, ROOM_WARNINGS = {}, open_windows = function() return OPEN end },
        { __index = function() return function() end end })
end
ROOM_OPEN, SHOWN, BACKS = true, true, 0
package.preload["rooms"] = function() return { window_open = function() return ROOM_OPEN end } end
package.preload["screen"] = function()
    return setmetatable({ shown = function() return SHOWN end }, { __index = function() return function() end end })
end
local room = {
    IsValid = function() return true end,
    CallBackAction = function() BACKS = BACKS + 1 end,
    GetFullName = function() return "WBP_RoomManagementV2_C /Engine/Transient.X:WBP_RoomManagementV2_C_5" end,
}
OVERVIEW = false
PAUSE = false
RESUMED = 0
local pause = {
    IsValid = function() return true end,
    GetFullName = function() return "WBP_PauseMenu_C /Engine/Transient.X:WBP_PauseMenu_C_9" end,
    ResumeButton = {
        IsValid = function() return true end,
        HandleButtonPressed = function() end,
        HandleButtonReleased = function() end,
        HandleButtonClicked = function() RESUMED = RESUMED + 1 end,
    },
}
local over = {
    IsValid = function() return true end,
    CallBackAction = function() BACKS = BACKS + 10 end,
}
function FindAllOf(cls)
    if cls == "WBP_RoomManagementV2_C" then return { room } end
    if cls == "WBP_OverviewInfoWidget_C" and OVERVIEW then return { over } end
    if cls == "WBP_PauseMenu_C" and PAUSE then return { pause } end
    return {}
end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class BackspaceRoomWindowTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")

    def backs(self):
        return self.lua.eval("BACKS")

    def test_open_room_window_is_closed(self):
        self.assertTrue(self.M.close_room_window())
        self.assertEqual(self.backs(), 1)

    # Negative twins: no room window, or one not on screen, is left alone.
    def test_no_room_window(self):
        self.lua.execute("ROOM_OPEN = false")
        self.assertFalse(self.M.close_room_window())
        self.assertEqual(self.backs(), 0)

    def test_room_window_not_shown(self):
        self.lua.execute("SHOWN = false")
        self.assertFalse(self.M.close_room_window())
        self.assertEqual(self.backs(), 0)


    # Reviews (Fable, GPT), 2026-11-28: a confirmation, event or decision
    # window over the room window must not let Backspace close the room.
    def test_window_in_front_keeps_the_room(self):
        self.lua.execute("OPEN = { '/Engine/Transient.X:WBP_CargoSwap_Confirmation_C_3', '/Engine/Transient.X:WBP_RoomManagementV2_C_5' }")
        self.assertFalse(self.M.close_room_window())
        self.assertEqual(self.backs(), 0)

    def test_pause_menu_confirmation_keeps_everything(self):
        # Fable re-review: "WBP_PauseMenu_Confirms_C" inside the pause menu's
        # path matched "WBP_PauseMenu_C" and counted as closable.
        self.lua.execute("""ROOM_OPEN = false; PAUSE = true
            OPEN = { '/Engine/Transient.X:WBP_PauseMenu_C_9.WidgetTree_3.WBP_PauseMenu_Confirms_C_4' }""")
        self.M.current_path = self.lua.eval(
            "function() return '/Engine/Transient.X:WBP_PauseMenu_C_9.WidgetTree_3.MainMenuButton' end")
        self.assertFalse(self.M.close_room_window())
        self.assertEqual(self.lua.eval("RESUMED"), 0)

    def test_passing_notification_does_not_block(self):
        self.lua.execute("OPEN = { '/Engine/Transient.X:WBP_SingleNotification_Default_C_2', '/Engine/Transient.X:WBP_RoomManagementV2_C_5' }")
        self.assertTrue(self.M.close_room_window())

    def test_overview_is_closed(self):
        # Casey's play, 2026-11-28: Backspace on the Overview's Warp Core tab
        # said "Nothing to go back to"; Escape closed it.
        self.lua.execute("ROOM_OPEN = false; OVERVIEW = true")
        self.assertTrue(self.M.close_room_window())
        self.assertEqual(self.backs(), 10)


    def test_pause_menu_resumes(self):
        # Casey's play, 2026-11-28: Backspace on the pause menu said "Nothing
        # to go back to"; Escape closed it. Backspace presses its Resume.
        self.lua.execute("ROOM_OPEN = false; PAUSE = true")
        self.M.current_path = self.lua.eval(
            "function() return '/Engine/Transient.X:WBP_PauseMenu_C_9.WidgetTree_3.ResumeButton' end")
        self.assertTrue(self.M.close_room_window())
        self.assertEqual(self.lua.eval("RESUMED"), 1)

    # Negative twin: focus inside the pause menu's Settings window, which
    # leaves the menu shown under it; Resume would close two steps.
    def test_pause_menu_settings_not_resumed(self):
        self.lua.execute("ROOM_OPEN = false; PAUSE = true")
        self.M.current_path = self.lua.eval(
            "function() return '/Engine/Transient.X:WBP_PauseMenu_C_9.WidgetTree_3.SettingsWindow.WidgetTree_7.Row_2' end")
        self.assertFalse(self.M.close_room_window())
        self.assertEqual(self.lua.eval("RESUMED"), 0)


if __name__ == "__main__":
    unittest.main()
