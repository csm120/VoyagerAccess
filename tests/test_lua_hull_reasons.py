"""resources.lua: the hull's reasons do not repeat the total.

Casey's play, 2026-11-29: "Hull 321, max 450, plus 6 per cycle: repairs plus
6" says the 6 twice. With one reason worth the whole change, only its name is
said ("plus 6 per cycle: repairs"); with two or more, each keeps its figure.
Runs the real resources.lua under lupa (resources.hull_why).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
for _, m in ipairs({ "speech", "crumb", "keys", "focus", "help", "tr", "text", "hints", "screen", "popups",
        "ship", "combat", "view", "system", "construction" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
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
class HullReasonTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('resources'))")

    def why(self, total, *pairs):
        t = self.lua.eval("{}")
        for i, (name, n) in enumerate(pairs, 1):
            t[i] = self.lua.table_from({"name": name, "n": n})
        return self.M.hull_why(t, total)

    def test_one_reason_worth_the_total_is_its_name(self):
        self.assertEqual(self.why(6, ("repairs", 6)), "repairs")

    def test_one_reason_not_the_whole_change_keeps_its_figure(self):
        # Negative twin: a reason that is not the whole change keeps its number.
        self.assertEqual(self.why(4, ("repairs", 6)), "repairs plus 6")

    def test_two_reasons_keep_their_figures(self):
        self.assertEqual(self.why(-12, ("deflector offline", -15), ("repairs", 3)),
                         "deflector offline minus 15, repairs plus 3")


if __name__ == "__main__":
    unittest.main()
