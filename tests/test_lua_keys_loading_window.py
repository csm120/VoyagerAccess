"""keys.lua: no "Loading, please wait." over a window that has focus.

Casey's play, 2026-12-14 (Q Trials): after Leave Sector and the Trial
Results, the sector reward choice (hero, technology, resources) was open
while STVGameStateSubsystem.CurrentTransition was still the
TransitionToNextSector (live probe); no loading screen. Every arrow said
"Loading, please wait." before the item. Drives the real keys.lua dispatch.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
said = {}
for _, m in ipairs({ "crumb", "dialogue" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
package.preload["speech"] = function()
    return setmetatable({ say = function(s) said[#said + 1] = s end }, { __index = function() return function() end end })
end
busy = true
package.preload["help"] = function() return setmetatable({ transitioning = function() return busy end },
    { __index = function() return function() end end }) end
focused = nil
package.preload["focus"] = function() return setmetatable({ current_path = function() return focused end },
    { __index = function() return function() end end }) end
shown = true
package.preload["screen"] = function() return { shown = function() return shown end } end
has_focus = true
window_focus = false   -- focus on another button of the same window
local window = { IsValid = function() return true end, HasKeyboardFocus = function() return false end,
    HasFocusedDescendants = function() return window_focus end, GetParent = function() return nil end,
    GetOuter = function() return nil end }
function StaticFindObject(p) if p == focused then return { IsValid = function() return true end,
    HasKeyboardFocus = function() return has_focus end, HasFocusedDescendants = function() return false end,
    GetParent = function() return window end } end return nil end
package.preload["popups"] = function() return setmetatable({ tutorial_open = function() return false end,
    loading_step = function() return nil end }, { __index = function() return function() end end }) end
print = function() end
function LoopAsync() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
lines = ""
function find_local(fn, name, seen)
    seen = seen or {}
    if seen[fn] then return nil end
    seen[fn] = true
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then return v, fn, i end
        if type(v) == "function" then
            local a, f, j = find_local(v, name, seen)
            if f then return a, f, j end
        end
    end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class LoadingWindowTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute("""
            K = require('keys')
            local dispatch
            for _, fn in pairs(K) do
                if type(fn) == "function" then
                    local v = find_local(fn, "dispatch")
                    if v then dispatch = v break end
                end
            end
            local _, f, i = find_local(dispatch, "read_new")
            debug.setupvalue(f, i, function() local d = lines; lines = ""; if d == "" then return nil end return d end)
            run = dispatch
            K.on("down", function() require("speech").say("Bio Laboratory, 2 of 3") end)
        """)
        self.g = self.lua.globals()

    def said(self):
        return list(self.g.said.values())

    def press(self):
        self.g.lines = "down\n"
        self.g.run()

    def test_focused_window_during_transition_is_not_loading(self):
        self.g.focused = "/Engine/Transient.Reward.Button_1"
        self.press()
        self.assertEqual(self.said(), ["Bio Laboratory, 2 of 3"])

    def test_transition_with_nothing_focused_is_loading(self):
        # Negative twin: a scene change with no focused button still says so.
        self.press()
        self.assertIn("Loading, please wait.", self.said())

    def test_focused_button_not_shown_is_loading(self):
        # A focus left on a button that is no longer shown does not count.
        self.g.focused = "/Engine/Transient.Reward.Button_1"
        self.g.shown = False
        self.press()
        self.assertIn("Loading, please wait.", self.said())

    def test_remembered_button_without_focus_is_loading(self):
        # Fable and GPT review, 2026-12-14: the mod's remembered path can be
        # a button still shown whose window lost focus (taken out of the
        # viewport); during a real scene change the key must still answer.
        self.g.focused = "/Engine/Transient.Reward.Button_1"
        self.g.has_focus = False
        self.press()
        self.assertIn("Loading, please wait.", self.said())

    def test_focus_moved_to_a_sibling_by_the_same_key_is_not_loading(self):
        # VM, 2026-12-14: the game moves focus to the next reward card
        # before the mod reads the key, so the remembered card has just lost
        # focus; its window still has it. Two of three arrows said Loading.
        self.g.focused = "/Engine/Transient.Reward.Button_1"
        self.g.has_focus = False
        self.g.window_focus = True
        self.press()
        self.assertEqual(self.said(), ["Bio Laboratory, 2 of 3"])


if __name__ == "__main__":
    unittest.main()
