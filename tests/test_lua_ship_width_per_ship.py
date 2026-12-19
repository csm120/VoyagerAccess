"""ship.lua: which room is selected uses each room's own width.

Casey's play, 2026-12-18: Voyager first (Main Engineering 6 spaces wide),
then a Q Trial on the Equinox, where Main Engineering is 4 wide with Life
Support beside it. Left from Life Support said Stellar Cartography: Main
Engineering was skipped. half_span cached each room type's width from the
first ship seen, so the Equinox's Main Engineering was taken as 6 wide and
seemed to cover Life Support, and index_of_selected (first room at distance
0) chose Main Engineering as the room Left starts from. Runs the real
ship.lua under lupa.
"""
import unittest

from tests.test_lua_ship_needs_work import STUBS, SCRIPTS, lupa

DRIVE = r"""
config_width = 6       -- Voyager's Main Engineering
package.loaded["construction"] = nil
package.preload["construction"] = function()
    return setmetatable({ extent = function() return config_width, 1 end },
        { __index = function() return function() end end })
end
local grid = { DefaultRoomExtend = { Y = 400 } }
function FindFirstOf(cls) if cls == "STVRoomGrid" then return grid end return nil end
local function getlocal(fn, name, seen)
    seen = seen or {}
    if seen[fn] then return nil end
    seen[fn] = true
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then return v, fn, i end
        if type(v) == "function" then
            local a, f, j = getlocal(v, name, seen)
            if a ~= nil then return a, f, j end
        end
    end
end
local function find(M, name)
    for _, fn in pairs(M) do
        if type(fn) == "function" then
            local v, f, i = getlocal(fn, name)
            if f ~= nil then return v, f, i end
        end
    end
end
function prepare(M)
    index_of_selected = find(M, "index_of_selected")
    rooms = find(M, "rooms")
    local _, f, i = find(M, "selected")
    assert(index_of_selected and rooms and f, "locals")
    function set_selected(deck, y) debug.setupvalue(f, i, { deck = deck, y = y }) end
end
function set_width(n, w) hulls[n].GridSize = { X = 1, Y = w, Z = 1 } end
function selected_y() return rooms()[index_of_selected(rooms())].y end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class WidthPerShipTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('ship'))")
        self.g = self.lua.globals()
        self.g.prepare(self.M)

    def voyager_then_equinox(self):
        # Voyager: one 6-wide room of the type, looked at once.
        self.g.add_hull(3, None, 0, 0, 0)
        self.g.set_width(1, 6)
        self.g.set_selected(1, 0)
        self.g.index_of_selected(self.g.rooms())
        # Equinox: the same type 4 wide, a 1-wide room 1000 units on (two
        # and a half cells: they touch, as Main Engineering and Life Support).
        self.lua.execute("hulls = {}")
        self.g.config_width = 4
        self.g.add_hull(3, None, 0, 0, -1275)
        self.g.set_width(1, 4)
        self.g.add_hull(3, None, 0, 0, -2275)
        self.g.set_width(2, 1)

    def test_room_beside_a_room_narrower_than_on_voyager(self):
        self.voyager_then_equinox()
        self.g.set_selected(1, -2275)
        self.assertEqual(self.g.selected_y(), -2275)

    def test_the_wide_room_itself_is_still_found(self):
        # Negative twin: selected on Main Engineering stays there.
        self.voyager_then_equinox()
        self.g.set_selected(1, -1275)
        self.assertEqual(self.g.selected_y(), -1275)

    def test_a_built_room_is_found_from_a_space_it_covers(self):
        # The reason half_span exists (VM, 2026-10-17): a room built on the
        # space chosen is found from that space, not the empty one beside it.
        self.g.add_hull(3, None, 0, 0, 0)
        self.g.set_width(1, 3)          # covers -400 to 400 around 0
        self.g.add_hull(0, None, 0, 0, -800)
        self.g.set_width(2, 1)
        self.g.set_selected(1, -400)
        self.assertEqual(self.g.selected_y(), 0)

    def test_a_wide_ruin_is_found_from_a_space_it_covers(self):
        # GPT review, 2026-12-18: the Equinox's 4-wide ruin at -1275 beside
        # Life Support at -2275; a place in the ruin's outer cell (-1875)
        # chose Life Support, the ruin counted as no width.
        self.g.add_hull(1, None, 0, 0, -1275)   # RuinedRoom
        self.g.set_width(1, 4)
        self.g.add_hull(3, None, 0, 0, -2275)
        self.g.set_width(2, 1)
        self.g.set_selected(1, -1875)
        self.assertEqual(self.g.selected_y(), -1275)


if __name__ == "__main__":
    unittest.main()
