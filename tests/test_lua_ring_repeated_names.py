"""The order wheel's first line keeps a name or number said twice.

Casey's play, 2026-11-28 (Array battle): the OFFENSE page was read "Engines.
19. 50. Shield. 25", the second Weapons system (aft, 50 health) without its
name, because popups.text_from drops repeated text. On a ring two systems
share a name, and two can share a figure. Runs the real popups.lua under
lupa with the stubs of test_lua_event_repeat.
"""
import unittest

from tests.test_lua_event_repeat import SCRIPTS, STUBS, lupa

EXTRA = r"""
CLASS = "WBP_RadialMenu_C"
function StaticFindObject()
    return {
        IsValid = function() return true end,
        GetClass = function() return { GetFName = function() return { ToString = function() return CLASS end } end } end,
    }
end
function parts_of(list)
    local out = {}
    for i, t in ipairs(list) do out[i] = { text = t, path = "/Engine/Transient.X:W_1.T_" .. i } end
    return out
end
"""

OFFENSE = ["OFFENSE", "Weapons", "0", "Warp Core", "61", "Engines", "19", "Weapons", "50", "Shield", "25"]


@unittest.skipIf(lupa is None, "lupa not installed")
class RingRepeatedNamesTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(EXTRA)
        self.M = self.lua.execute("return (require('popups'))")

    def text(self, items):
        g = self.lua.globals()
        return self.M.text_from(g.parts_of(self.lua.table_from(items)), "/Engine/Transient.X:W_1")

    def test_ring_keeps_second_weapons(self):
        self.assertEqual(self.text(OFFENSE), "OFFENSE. Weapons. 0. Warp Core. 61. Engines. 19. Weapons. 50. Shield. 25")

    def test_ring_keeps_a_shared_figure(self):
        self.assertIn("Engines. 25. Shield. 25", self.text(["OFFENSE", "Engines", "25", "Shield", "25"]))

    def test_battle_wheel_says_only_its_page(self):
        # Casey's play, 2026-11-28: "I hear everything read together, and
        # not the option I'm on". In battle the page name only; the focused
        # segment follows it.
        self.lua.execute("package.loaded['combat'] = { screen_up = function() return true end }")
        g = self.lua.globals()
        said = self.M.text_from(g.parts_of(self.lua.table_from(OFFENSE)), "/Engine/Transient.X:W_1", "announce")
        self.assertEqual(said, "OFFENSE")
        # GPT review, 2026-11-28: R (no mode) still reads the whole page.
        self.assertEqual(self.text(OFFENSE), "OFFENSE. Weapons. 0. Warp Core. 61. Engines. 19. Weapons. 50. Shield. 25")

    # Negative twin: other windows still drop repeated text.
    def test_other_windows_still_drop_repeats(self):
        self.lua.execute('CLASS = "WBP_CommonInfoWidget_C"')
        self.assertEqual(self.text(["Report", "Hull", "Report"]), "Report. Hull")


if __name__ == "__main__":
    unittest.main()
