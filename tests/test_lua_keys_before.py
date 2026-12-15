"""keys.lua: before-key functions run before the key's handler.

GPT review, 2026-12-12: the tech tree rebuilt a lost list from an on_any
listener, which keys.lua runs after the batch's handlers, so the key that
found the list gone acted behind the tree. keys.on_before runs first. This
drives the real keys.lua dispatch with keys.txt's reading replaced.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
order = {}
for _, m in ipairs({ "crumb", "speech", "dialogue", "help" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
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
class KeysBeforeTests(unittest.TestCase):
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
            assert(dispatch, "dispatch")
            local _, f, i = find_local(dispatch, "read_new")
            assert(f, "read_new")
            debug.setupvalue(f, i, function() local d = lines; lines = ""; if d == "" then return nil end return d end)
            run = dispatch
            K.on("down", function() order[#order + 1] = "handler" end)
            K.on_before(function(name) order[#order + 1] = "before " .. name end)
            K.on_any(function() order[#order + 1] = "after" end)
        """)
        self.g = self.lua.globals()

    def order(self):
        return list(self.g.order.values())

    def test_before_runs_first(self):
        self.g.lines = "down\n"
        self.g.run()
        self.assertEqual(self.order(), ["before down", "handler", "after"])

    def test_a_refused_bounce_is_no_game_press(self):
        # GPT review, 2026-12-14: the input log's bounce line counted as a
        # game key, so it ended the mod's speech hold.
        before = self.g.K.press_count
        self.g.lines = "log:20:13:03.615 Enter down (bounce, not passed to the mod)\n"
        self.g.run()
        self.assertEqual(self.g.K.press_count, before)

    def test_a_logged_game_key_is_a_press(self):
        # Negative twin: a game key in the input log still counts.
        before = self.g.K.press_count
        self.g.lines = "log:20:13:03.615 E down\n"
        self.g.run()
        self.assertEqual(self.g.K.press_count, before + 1)

    def test_not_for_commands_or_log_lines(self):
        # Negative twin: a development command and the helper's notes are no key.
        self.g.lines = "cmd:run\nlog:00:00:01.000 helper: speech took 1 ms\n"
        self.g.run()
        self.assertNotIn("before cmd:run", self.order())
        self.assertFalse(any(s.startswith("before log") for s in self.order()), self.order())

    def test_true_keeps_the_key_from_its_handler(self):
        self.lua.execute("K.on_before(function() return true end)")
        self.g.lines = "down\n"
        self.g.run()
        self.assertNotIn("handler", self.order())
        self.assertIn("after", self.order())

    def test_a_failing_before_does_not_stop_the_key(self):
        self.lua.execute("K.on_before(function() error('boom') end)")
        self.g.lines = "down\n"
        self.g.run()
        self.assertIn("handler", self.order())


if __name__ == "__main__":
    unittest.main()
