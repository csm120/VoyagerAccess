"""ship.lua: the J list names an empty gap once, not once per space.

Casey's play, 2026-12-14: Deck 2's one empty gap, four spaces wide, was
"Empty building space, 4 spaces wide, Deck 2" four times (3 to 6 of 38).
A sighted player sees one gap; Casey chose one entry per gap. Runs the real
ship.lua with the shared stubs.
"""
import unittest

from tests.test_lua_ship_needs_work import STUBS, SCRIPTS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class GapOnceTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('ship'))")
        self.g = self.lua.globals()

    def build(self, layout):
        # layout: room types along one deck, left to right (type 0 empty).
        for i, t in enumerate(layout):
            self.g.add_hull(t, None, 0, 0, -100 * i)
        self.lua.execute("for i, h in ipairs(hulls) do local s = i - 1; h.BP_GetSlotIndex = function() return s end end")

    def said(self):
        s = self.g.said
        return [s[i] for i in range(1, len(s) + 1)]

    def test_four_empty_spaces_are_one_item(self):
        self.build([3, 0, 0, 0, 0, 3])
        self.M.list_toggle(False)
        self.M.list_edge(True)
        self.assertTrue(self.said()[-1].endswith("3 of 3"), self.said())

    def sel(self, y=None):
        # The ship view's selected room, ship.lua's local "selected".
        return self.lua.execute("""
            local fn, want = ...
            for i = 1, 255 do
                local n, v = debug.getupvalue(fn, i)
                if n == nil then break end
                if n == "selected" then
                    if want then debug.setupvalue(fn, i, want) return want end
                    return v
                end
            end
        """, self.M.list_toggle, y)

    def test_opening_inside_a_gap_keeps_the_space(self):
        # GPT review, 2026-12-14: J opened from the fourth space of a gap
        # moved the pointer to the gap's first space, so Right went to its
        # second space, not on to the next room, and a build started there.
        self.build([3, 0, 0, 0, 0, 3])
        fourth_y = -100 * 4   # the fourth empty space (hull 5)
        self.sel(self.lua.table_from({"deck": 1, "y": fourth_y}))
        self.M.list_toggle(False)
        self.assertTrue(self.said()[-1].startswith("Empty"), self.said())
        self.assertEqual(self.sel().y, fourth_y)
        # GPT re-review: Enter then went to the gap's first space.
        self.M.list_enter()
        self.assertEqual(self.sel().y, fourth_y)

    def test_gaps_apart_stay_apart(self):
        # Negative twin: two gaps with a room between are two items.
        self.build([0, 0, 3, 0, 3])
        self.M.list_toggle(False)
        self.M.list_edge(True)
        self.assertTrue(self.said()[-1].endswith("4 of 4"), self.said())


if __name__ == "__main__":
    unittest.main()
