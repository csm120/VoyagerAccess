"""The pause menu up with nothing focused gets its focus back.

Casey's play, 2026-12-14 19:28:52: Escape held over the Mess Hall closed it,
a repeat the mod never sees opened the pause menu, and C pressed as Escape
was let go opened the C list, which parks focus on the game viewport. After
C closed the list ("Closed"), the pause menu was up with no focus: Up, Down,
Tab and Enter ("enter: no focused button") said nothing for 24 s, until
Escape closed the menu. Reproduced in the VM (2026-12-15, Profile 03:
pause_menu_up true, current nil). refocus_pause puts focus on Resume.
Runs the real focus.lua under lupa; the game's side was heard in the VM.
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
for _, m in ipairs({ "speech", "crumb", "keys", "ship", "construction", "text", "hints", "tr" }) do
    package.preload[m] = function() return nop end
end
package.preload["screen"] = function()
    return setmetatable({ shown = function(w) return w.shown ~= false end }, { __index = function() return function() end end })
end
package.preload["popups"] = function()
    return setmetatable({ SAVE_WARNINGS = {}, ROOM_WARNINGS = {} }, { __index = function() return function() end end })
end
focused = {}
PM = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_PauseMenu_C_3"
local function widget(path, extra)
    local w = extra or {}
    w.IsValid = function() return true end
    w.GetFullName = function() return "X " .. path end
    w.SetFocus = function() focused[#focused + 1] = path end
    return w
end
resume = widget(PM .. ".WidgetTree_4.ResumeButton")
menu = widget(PM, { ResumeButton = resume })
menus = {}
function FindAllOf(c) if c == "WBP_PauseMenu_C" then return menus end return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class PauseRefocusTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")

    def focused(self):
        return list(self.lua.eval("focused").values())

    def test_pause_menu_without_focus_gets_resume(self):
        self.lua.execute("menus = { menu }")
        self.assertTrue(self.M.refocus_pause())
        self.assertEqual(len(self.focused()), 1)
        self.assertTrue(self.focused()[0].endswith(".ResumeButton"))

    # Negative twins.
    def test_no_pause_menu_leaves_focus_alone(self):
        self.assertFalse(self.M.refocus_pause())
        self.assertEqual(self.focused(), [])

    def test_hidden_pause_menu_leaves_focus_alone(self):
        self.lua.execute("menu.shown = false; menus = { menu }")
        self.assertFalse(self.M.refocus_pause())
        self.assertEqual(self.focused(), [])

    def set_up(self, name, value):
        # current and last_real are focus.lua locals: set through the
        # function's own upvalues.
        self.lua.execute("""
            local f, name, value = ...
            for i = 1, 200 do
                local n = debug.getupvalue(f, i)
                if n == nil then error("no upvalue " .. name) end
                if n == name then debug.setupvalue(f, i, value) return end
            end
        """, self.M.refocus_pause, name, value)

    # Fable review, 2026-12-15: the Audio settings opened from the pause
    # menu are WBP_Setting_C rows outside its path; every arrow went back
    # to Resume.
    def test_a_settings_row_with_focus_is_left_alone(self):
        self.lua.execute("menus = { menu }")
        self.lua.execute('row = { IsValid = function() return true end, HasKeyboardFocus = function() return true end, HasFocusedDescendants = function() return false end }; function StaticFindObject(p) if p:find("WBP_Setting_C", 1, true) then return row end end')
        self.set_up("current", "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_Setting_C_7.WidgetTree_1.Row")
        self.assertFalse(self.M.refocus_pause())
        self.assertEqual(self.focused(), [])

    # GPT review, 2026-12-15: while the C list was open the looks kept the
    # old `current`, a shown pause button no longer focused; closing C said
    # only "Closed".
    # GPT review round 3, 2026-12-15: Resume had real focus, the mod still
    # knew a conversation choice behind the menu, and Down moved the
    # choices. The key now says the menu's button.
    def test_menu_focus_not_yet_seen_is_said(self):
        self.lua.execute("menus = { menu }")
        self.set_up("focused_button", self.lua.eval("function() return resume end"))
        self.set_up("current", "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_MultipleChoice_Button_C_9")
        self.assertTrue(self.M.refocus_pause())
        # Said by a fresh look (it now knows Resume), no focus moved.
        self.assertTrue(self.M.current_path().endswith("ResumeButton"))
        self.assertEqual(self.focused(), [])

    def test_menu_focus_already_seen_is_left_alone(self):
        # Negative twin: the mod already says Resume, the key is the menu's.
        self.lua.execute("menus = { menu }")
        self.set_up("focused_button", self.lua.eval("function() return resume end"))
        self.set_up("current", self.lua.eval("PM") + ".WidgetTree_4.ResumeButton")
        self.assertFalse(self.M.refocus_pause())

    # GPT review round 4: a mission offer's mod list behind the pause menu
    # took Enter and clicked its option.
    def list_behind(self, window):
        v = self.lua.eval("function(w) return { window = w, buttons = { w .. '.WidgetTree_1.B' }, index = 1 } end")(window)
        self.lua.execute("""
            local f, value = ...
            for i = 1, 200 do
                local n = debug.getupvalue(f, i)
                if n == nil then error("no virtual") end
                if n == "virtual" then debug.setupvalue(f, i, value) return end
            end
        """, self.M.virtual_active, v)

    def real_focus(self, w):
        self.lua.execute("""
            local f, value = ...
            for i = 1, 200 do
                local n = debug.getupvalue(f, i)
                if n == nil then error("no focused_button") end
                if n == "focused_button" then debug.setupvalue(f, i, value) return end
            end
        """, self.M.virtual_active, w)

    def test_a_list_behind_the_menu_waits(self):
        self.lua.execute("menus = { menu }")
        self.real_focus(self.lua.eval("function() return resume end"))
        self.list_behind("/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_MultipleChoiceWidget_C_7")
        self.assertFalse(self.M.virtual_active())

    def test_the_gamma_window_over_the_menu_keeps_its_list(self):
        # VM, 2026-12-15: Gamma, opened from the menu, has no focus; its
        # list must keep Down (it moved the deck).
        self.lua.execute("menus = { menu }")
        self.real_focus(self.lua.eval("function() return nil end"))
        self.list_behind("/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_GammaCorrection_C_9")
        self.assertTrue(self.M.virtual_active())

    def test_the_list_has_its_keys_without_the_menu(self):
        # Negative twin.
        self.list_behind("/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_MultipleChoiceWidget_C_7")
        self.assertTrue(self.M.virtual_active())

    def test_the_menus_own_confirmation_list_keeps_its_keys(self):
        self.lua.execute("menus = { menu }")
        self.list_behind("/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_PauseMenu_Confirms_C_8")
        self.assertTrue(self.M.virtual_active())

    def test_a_shown_button_without_focus_does_not_count(self):
        self.lua.execute("menus = { menu }")
        self.lua.execute('stale = { IsValid = function() return true end, HasKeyboardFocus = function() return false end, HasFocusedDescendants = function() return false end }; function StaticFindObject(p) if p:find("MainMenuButton", 1, true) then return stale end end')
        self.set_up("current", "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_PauseMenu_C_3.WidgetTree_4.MainMenuButton")
        self.assertTrue(self.M.refocus_pause())
        self.assertEqual(len(self.focused()), 1)

    # Fable review: Escape closed the menu, it fades out still shown, and
    # an arrow went to its Resume instead of the deck.
    def test_a_closing_menu_is_left_alone(self):
        # Fading out: still shown, no longer activated (VM, 2026-12-15).
        self.lua.execute("menu.IsActivated = function() return false end; menus = { menu }")
        self.assertFalse(self.M.refocus_pause())
        self.assertEqual(self.focused(), [])

    def test_back_to_the_menus_own_last_button(self):
        self.lua.execute("menus = { menu }")
        save = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_PauseMenu_C_3.WidgetTree_4.SaveButton"
        self.lua.execute('saveb = { IsValid = function() return true end, SetFocus = function() focused[#focused + 1] = "Save" end }; function StaticFindObject(p) if p:find("SaveButton", 1, true) then return saveb end end')
        self.set_up("last_real", save)
        self.assertTrue(self.M.refocus_pause())
        self.assertEqual(self.focused(), ["Save"])

    def test_a_view_button_behind_the_menu_is_not_taken(self):
        self.lua.execute("menus = { menu }")
        hud = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_HUD_C_5.WidgetTree_1.Btn"
        self.lua.execute('hudb = { IsValid = function() return true end, SetFocus = function() focused[#focused + 1] = "HUD" end }; function StaticFindObject(p) if p:find("WBP_HUD_C", 1, true) then return hudb end end')
        self.set_up("last_real", hud)
        self.assertTrue(self.M.refocus_pause())
        self.assertTrue(self.focused()[0].endswith(".ResumeButton"))

    def test_a_mod_list_open_keeps_its_arrows(self):
        # The C list open over the pause menu: the arrows are the list's.
        self.lua.execute("menus = { menu }")
        self.lua.execute('package.loaded["resources"] = { list_open = function() return true end }')
        self.assertFalse(self.M.refocus_pause())
        self.assertEqual(self.focused(), [])


if __name__ == "__main__":
    unittest.main()
