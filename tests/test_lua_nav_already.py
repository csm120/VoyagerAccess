"""N's Ship view or System map item says so when that view is already up.

Casey's play, 2026-12-03: Enter on "System map" in the N list while on the
System Map said nothing (the game ignores the click, and help.lua
announces only a view change). The Sector Map is "system" to help.context
too, and N's System map is the way out of it (GPT and Fable reviews,
2026-12-03). N's two view items take V's checks. Runs the real view.lua
under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa
from tests.test_lua_view_travel import VIEW_STUBS

STUBS = VIEW_STUBS.replace('"tr", "keys" }', '"keys" }') + r"""
package.preload["tr"] = function() return { word = function(s) return s end, line = function(s) return s end,
    fill = function(s) return s end } end
bar.GetIsEnabled = function() return true end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class NavAlreadyTests(unittest.TestCase):
    def setUp(self):
        assert '"tr", "keys" }' in VIEW_STUBS
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS.replace("local bar =", "bar ="))
        self.M = self.lua.execute("return (require('view'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)

    def said(self):
        return list(self.g.said.values())

    def enter_on(self, name):
        self.M.nav_toggle()
        for _ in range(12):
            if self.said()[-1].startswith(name + ","):
                break
            self.M.nav_step(1)
        self.assertTrue(self.said()[-1].startswith(name + ","), self.said()[-1])
        self.g.said = self.lua.table_from([])
        self.M.nav_enter()
        return self.said()

    def test_system_map_while_on_it(self):
        self.assertEqual(self.enter_on("System map"), ["Already on the System map."])
        self.assertEqual(self.g.clicked, 0)

    def test_ship_view_while_in_it(self):
        self.g.ctx = "ship"
        self.assertEqual(self.enter_on("Ship view"), ["Already in the ship view."])
        self.assertEqual(self.g.clicked, 0)

    def test_system_map_from_the_ship_view_clicks(self):
        # Negative twin: from the ship view the click goes through, and
        # help.lua says the map when it comes.
        self.g.ctx = "ship"
        self.assertEqual(self.enter_on("System map"), [])
        self.assertEqual(self.g.clicked, 1)

    def test_system_map_from_the_sector_map_clicks(self):
        self.g.in_sector = True
        # help.lua takes both maps for "system" and says no change, so the
        # map is named here (VM, 2026-12-03: silent after the click).
        self.assertEqual(self.enter_on("System map"), ["System map"])
        self.assertEqual(self.g.clicked, 1)

    def test_ship_view_while_aiming_is_refused(self):
        self.g.aiming = True
        self.assertEqual(self.enter_on("Ship view"), ["Setting course, one moment."])
        self.assertEqual(self.g.clicked, 0)

    def test_ship_view_on_a_trip_the_game_refuses(self):
        self.g.travelling = True
        self.assertEqual(self.enter_on("Ship view"), [])
        self.assertEqual(self.g.clicked, 1)
        self.g.run_later()   # the map is still up
        self.assertEqual(self.said(), ["The view did not change while Voyager travels.",
                                       "Traveling to System 9 8 5 6 point 2, 51 percent of the way"])


if __name__ == "__main__":
    unittest.main()
