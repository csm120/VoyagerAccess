"""V while the game is paused with no pause menu says how to resume.

Casey's Q Trial, 2026-12-17: after Continue Game the engine stayed paused,
the HUD's pause overlay showed and the navigation bar was collapsed, but no
pause menu was open. Every V said "Cannot switch view here", and Space
(combat only) did nothing. Recreated on his machine by removing an open
pause menu without closing it: one Escape resumed the game. V and N's view
items now say "Game paused. Escape resumes." The detection
(M.paused_without_menu) reads the live HUD and was checked in the game; here
it is stubbed, to test what V does with it. Runs the real view.lua under
lupa.
"""
import unittest

from tests.test_lua_nav_already import STUBS, SCRIPTS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class ViewStuckPauseTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS.replace("local bar =", "bar ="))
        self.M = self.lua.execute("return (require('view'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)
        self.g.ctx = "system"

    def said(self):
        return list(self.g.said.values())

    def test_v_when_paused_without_menu(self):
        self.lua.execute("require('view').paused_without_menu = function() return true end")
        self.M.toggle()
        self.assertEqual(self.said(), ["Game paused. Escape resumes."])
        self.assertEqual(self.g.clicked, 0)

    def test_n_when_paused_without_menu(self):
        # On Casey's machine N opened "Tutorials, 1 of 1" here.
        self.lua.execute("require('view').paused_without_menu = function() return true end")
        self.M.nav_toggle()
        self.assertEqual(self.said(), ["Game paused. Escape resumes."])

    def test_n_when_not_paused_opens_the_list(self):
        self.lua.execute("require('view').paused_without_menu = function() return false end")
        self.M.nav_toggle()
        self.assertNotIn("Game paused. Escape resumes.", self.said())
        self.assertTrue(self.said())

    def test_v_when_not_paused_still_switches(self):
        # Negative twin: the same map with no stuck pause clicks and says the view.
        self.lua.execute("require('view').paused_without_menu = function() return false end")
        self.M.toggle()
        self.assertEqual(self.g.clicked, 1)
        self.assertEqual(self.said(), ["Ship view"])


if __name__ == "__main__":
    unittest.main()
