"""construction.lua: a built room's width, and the gap dismantling it leaves.

Casey (2026-12-01): he wants to rearrange rooms (food before Borg space,
rooms that need several decks) and could not tell what dismantling a room
would free. A sighted player sees a room's length on its deck and the empty
spaces beside it. Runs the real construction.lua under lupa with a small
grid of hulls stubbed (grid 10 wide; slot = row * 10 + column).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
for _, m in ipairs({ "speech", "crumb", "keys", "focus", "help", "text", "hints", "screen", "popups", "rooms", "ship" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
package.preload["tr"] = function()
    return { fill = function(t, s) return (t:gsub("{s}", tostring(s)):gsub("{n}", tostring(s))) end, word = function(w) return w end }
end
widths = { [5] = 3, [9] = 4 }   -- room type -> footprint width
config = { IsValid = function() return true end,
           GetRoomConfig = function(self, t, lvl, out)
               if not widths[t] then error("no config") end
               out.OutConfig = { Extent = { X = widths[t], Y = 1 } }
           end }
function hull(slot, rtype)
    return { IsValid = function() return true end,
             GetRoomType = function() return rtype end,
             BP_GetSlotIndex = function() return slot end,
             GetFullName = function() return "BP_RoomHull_C /Game/Map.Map:PersistentLevel.Hull" .. slot end }
end
hulls = {}
function StaticFindObject(path) if path:find("DA_RoomConfig", 1, true) then return config end end
function FindFirstOf(cls)
    if cls == "STVRoomGrid" then return { GetGridWidth = function() return 10 end } end
end
function FindAllOf(cls) if cls == "STVRoomHull" then return hulls end return {} end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class RoomWidthGapTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('construction'))")

    def room(self, slot, rtype, empties):
        """A room at slot, with one empty hull per slot in empties."""
        self.lua.execute("hulls = {}")
        for e in empties:
            self.lua.execute(f"hulls[#hulls + 1] = hull({e}, 0)")
        return self.lua.eval(f"hull({slot}, {rtype})")

    def test_width_said(self):
        h = self.room(12, 5, [])
        self.assertEqual(self.M.room_width_text(h), "3 spaces wide")

    def test_gap_counts_empty_neighbours(self):
        # Room at columns 2 to 4 of row 1, empty at 1 and 5 and 6.
        h = self.room(12, 5, [11, 15, 16])
        self.assertEqual(self.M.gap_if_removed(h, 0), 6)
        self.assertEqual(self.M.gap_text(h, 0), ", leaves 6 spaces empty side by side")

    def test_gap_without_neighbours_is_its_width(self):
        # Negative twin: nothing empty beside it, only its own width.
        h = self.room(12, 5, [19, 21])
        self.assertEqual(self.M.gap_if_removed(h, 0), 3)

    def test_gap_stops_at_the_deck_end(self):
        # Slot 19 ends row 1 and slot 20 starts row 2: not side by side.
        h = self.room(16, 5, [15, 19, 20, 21])
        self.assertEqual(self.M.gap_if_removed(h, 0), 5)

    def test_gap_on_a_lower_deck_of_a_tall_room(self):
        # Row offset 1: the room's cells on row 2 (22 to 25 for width 4).
        h = self.room(12, 9, [21, 26])
        self.assertEqual(self.M.gap_if_removed(h, 1), 6)
        self.assertEqual(self.M.gap_if_removed(h, 0), 4)

    def test_ruin_width_from_its_hull(self):
        # Casey's ship, 2026-12-01: ruined rooms on deck 7 start 4, 2, 3
        # spaces apart and their hull's GridSize.Y says so, while the room
        # config gives no real figure (every ruin was said "1 space wide").
        self.lua.execute("widths[30] = 1")
        h = self.lua.eval("(function() local x = hull(32, 30); x.GridSize = { X = 1, Y = 4, Z = 1 }; return x end)()")
        self.lua.execute("hulls = { hull(31, 0), hull(36, 0) }")
        self.assertEqual(self.M.room_width(h), 4)
        self.assertEqual(self.M.gap_if_removed(h, 0), 6)

    def test_hull_size_wins_over_config(self):
        # Negative twin of the config fallback: with a hull size, it is used.
        h = self.lua.eval("(function() local x = hull(12, 5); x.GridSize = { X = 2, Y = 6, Z = 1 }; return x end)()")
        self.assertEqual(self.M.room_width_text(h), "6 spaces wide")

    def test_unknown_type_says_nothing(self):
        h = self.room(12, 77, [11])
        self.assertIsNone(self.M.room_width_text(h))
        self.assertIsNone(self.M.gap_text(h, 0))

    def test_empty_space_has_no_room_width(self):
        h = self.room(12, 0, [])
        self.assertIsNone(self.M.room_width(h))


@unittest.skipIf(lupa is None, "lupa not installed")
class GapTranslatedTests(unittest.TestCase):
    """Real tr.lua: the count inside the gap line is translated too (Fable
    and GPT reviews, 2026-12-01: Japanese said "6 spaces" in English)."""

    def gap(self, culture):
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute(STUBS.replace('package.preload["tr"]', 'package.preload["tr_stub_unused"]'))
        lua.globals().culture = culture
        lua.execute('''
            local cfg = config
            function StaticFindObject(path)
                if path:find("DA_RoomConfig", 1, true) then return cfg end
                return { GetCurrentCulture = function() return { ToString = function() return culture end } end,
                         IsValid = function() return true end }
            end
            hulls = { hull(11, 0), hull(15, 0) }
        ''')
        M = lua.execute("return (require('construction'))")
        return M.gap_text(lua.eval("hull(12, 5)"), 0)

    def test_japanese_has_no_english_unit(self):
        t = self.gap("ja")
        self.assertNotIn("space", t)
        self.assertIn("5マス", t)

    def test_english_unchanged(self):
        self.assertEqual(self.gap("en"), ", leaves 5 spaces empty side by side")


if __name__ == "__main__":
    unittest.main()
