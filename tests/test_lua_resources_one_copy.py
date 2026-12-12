"""C and the arrows work on the same C list, even if resources.lua is loaded twice.

Casey's play, 2026-12-11 16:43 to 16:50: C opened the list ("Hull 272 ...
1 of 18") but Down moved the System Map; C said "Closed" and Down still
moved a list. Probed in his game: the C key's handler was the say() of the
copy loaded at start, while package.loaded.resources (what focus.lua's
arrows, Backspace and Escape ask) was a second copy of the same file, each
with its own list. What loaded it again is not known. C now asks
package.loaded each press, so both keys use the same copy. Runs the real
resources.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
handlers = {}
said = {}
package.preload["keys"] = function() return { on = function(k, fn) handlers[k] = fn end } end
package.preload["speech"] = function() return { say = function(t) said[#said + 1] = t end } end
package.preload["screen"] = function() return { shown = function() return false end } end
package.preload["focus"] = function() return { park_focus = function() end } end
package.preload["techtree"] = function() return { showing = function() return false end } end
package.preload["ship"] = function() return { list_dismiss = function() end } end
package.preload["tr"] = function() return setmetatable({}, { __index = function() return function(s) return s end end }) end
package.preload["text"] = function() return setmetatable({}, { __index = function() return function(s) return s end end }) end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function fake_lines(M)
    for i = 1, 255 do
        local n = debug.getupvalue(M.say, i)
        if n == nil then break end
        if n == "lines" then debug.setupvalue(M.say, i, function() return { "Hull 272", "Fuel lasts 34 cycles" } end) end
    end
end
function load_copy()
    package.loaded["resources"] = nil
    local M = require("resources")
    fake_lines(M)
    return M
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ResourcesOneCopyTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.g = self.lua.globals()
        self.first = self.g.load_copy()
        self.first.install()

    def test_c_opens_the_list_the_arrows_use_after_a_second_load(self):
        second = self.g.load_copy()
        self.g.handlers["c"]()
        self.assertTrue(second.list_open())

    def test_c_closes_the_list_the_arrows_use_after_a_second_load(self):
        second = self.g.load_copy()
        second.say()
        self.assertTrue(second.list_open())
        self.g.handlers["c"]()
        self.assertFalse(second.list_open())

    # Negative twin: with one copy, C opens and closes it as before.
    def test_one_copy_still_toggles(self):
        self.g.handlers["c"]()
        self.assertTrue(self.first.list_open())
        self.g.handlers["c"]()
        self.assertFalse(self.first.list_open())


if __name__ == "__main__":
    unittest.main()
