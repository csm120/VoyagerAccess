"""view.leave_sector_shown: the bar's Leave sector button, shown and usable.

GPT review, 2026-12-18: F1 and the objective's L hint took a shown but
disabled button as usable, where N's list leaves it out (GetIsEnabled).
Runs the real view.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa
from tests.test_lua_nav_already import STUBS


@unittest.skipIf(lupa is None, "lupa not installed")
class LeaveSectorShownTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS.replace("local bar =", "bar ="))
        self.M = self.lua.execute("return (require('view'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)

    def test_enabled_button(self):
        self.assertTrue(self.M.leave_sector_shown())

    def test_disabled_button(self):
        self.lua.execute("bar.GetIsEnabled = function() return false end")
        self.assertFalse(self.M.leave_sector_shown())


if __name__ == "__main__":
    unittest.main()
