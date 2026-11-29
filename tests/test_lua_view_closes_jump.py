"""view.lua: V closes the J room list when it switches the view.

Casey's play, 2026-11-29: J open in the ship view, V to the System Map, and
Up and Down still read "Battery Compartment, ..., 11 of 43" over the map;
Backspace then said "Closed". The J list belongs to the ship view, so a
switch closes it quietly. Runs the real view.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
said = {}
package.preload["speech"] = function() return setmetatable({ say = function(t) said[#said + 1] = t end },
    { __index = function() return function() end end }) end
window_open = false
package.preload["focus"] = function() return setmetatable({ virtual_window_open = function() return window_open end },
    { __index = function() return function() end end }) end
jump_open = true
dismissed = 0
package.preload["ship"] = function() return setmetatable({
    active = function() return true end,
    list_open = function() return jump_open end,
    list_dismiss = function() dismissed = dismissed + 1; jump_open = false end,
}, { __index = function() return function() end end }) end
for _, m in ipairs({ "crumb", "dialogue", "text", "hints", "popups", "calllisten", "screen", "help", "tr", "keys" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function FindFirstOf() return nil end
function FindAllOf() return {} end
clicked = 0
local bar = { HandleButtonPressed = function() end, HandleButtonReleased = function() end,
    HandleButtonClicked = function() clicked = clicked + 1 end }
function setup(M)
    for i = 1, 255 do
        local n = debug.getupvalue(M.toggle, i)
        if n == nil then break end
        if n == "find" then debug.setupvalue(M.toggle, i, function() return bar end) end
    end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ViewClosesJumpTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('view'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)

    def test_v_closes_the_room_list(self):
        self.M.toggle()
        self.assertEqual(self.g.clicked, 1)
        self.assertEqual(self.g.dismissed, 1)
        self.assertEqual(list(self.g.said.values()), ["System map"])

    def test_v_refused_leaves_the_list(self):
        # Negative twin: behind a window V switches nothing, so the list stays.
        self.g.window_open = True
        self.M.toggle()
        self.assertEqual(self.g.clicked, 0)
        self.assertEqual(self.g.dismissed, 0)


if __name__ == "__main__":
    unittest.main()
