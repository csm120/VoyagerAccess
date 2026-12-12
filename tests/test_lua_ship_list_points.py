"""ship.lua: the J and Shift+J lists move the pointer to the room said.

Casey's play, 2026-12-12 00:15: in the Shift+J list on Aeroshuttle Bay
("Damaged"), he held E to repair it and the game switched the Shield
Generator off and on four times. The list moved only the mod's index; the
game's pointer stayed on the Shield Generator, the room the ship view was on
before the list opened, and the game's E acts on the room under its pointer.
Now each room the list says gets the camera and pointer, as the ship view's
arrows do, so E, F and T act on the room heard. Runs the real ship.lua.
"""
import unittest

from tests.test_lua_ship_needs_work import STUBS, SCRIPTS, lupa

DRIVE = r"""
camera_to = {}
pawn = { ForceCameraOnRoom = function(_, slot) camera_to[#camera_to + 1] = slot end }
local base_first = FindFirstOf
function FindFirstOf(cls) if cls == "STVConstructionPawn" then return pawn end return base_first(cls) end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ListPointsTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('ship'))")
        self.g = self.lua.globals()
        self.g.add_hull(3, None, 0, 0, 0)                  # slot 0, working: where the view was
        self.g.add_hull(3, "Damaged_State", 0, 0, -100)    # slot 1
        self.g.add_hull(3, "Damaged_State", 0, 0, -200)    # slot 2
        # The shared stub's slot is the hull count at call time; fix each.
        self.lua.execute("for i, h in ipairs(hulls) do local s = i - 1; h.BP_GetSlotIndex = function() return s end end")

    def cameras(self):
        c = self.g.camera_to
        return [c[i] for i in range(1, len(c) + 1)]

    def said(self):
        s = self.g.said
        return [s[i] for i in range(1, len(s) + 1)]

    def test_opening_points_at_the_first_room(self):
        self.M.list_toggle(True)
        self.assertTrue(self.said()[-1].endswith("1 of 2"), self.said())
        self.assertEqual(self.cameras()[-1:], [1])

    def test_down_points_at_the_room_said(self):
        self.M.list_toggle(True)
        self.M.list_step(1)
        self.assertTrue(self.said()[-1].endswith("2 of 2"), self.said())
        self.assertEqual(self.cameras()[-1], 2)

    def test_end_and_home_point_too(self):
        self.M.list_toggle(True)
        self.M.list_edge(True)
        self.assertEqual(self.cameras()[-1], 2)
        self.M.list_edge(False)
        self.assertEqual(self.cameras()[-1], 1)

    # Negative twin: a room gone since the list was made is still said
    # (from its kept text) and nothing is pointed at for it.
    def test_room_gone_is_said_and_not_pointed_at(self):
        self.M.list_toggle(True)
        n = len(self.cameras())
        self.lua.execute("table.remove(hulls, 3)")
        self.M.list_step(1)
        self.assertTrue(self.said()[-1].endswith("2 of 2"), self.said())
        self.assertEqual(len(self.cameras()), n)


if __name__ == "__main__":
    unittest.main()
