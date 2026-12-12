"""The pointer follows the chosen room while the camera glides to it.

Casey's play, 2026-12-11 16:20: Enter on Hydroponics Bay in the Shift+J list,
then E 0.4 s later: the camera was still gliding, the game's pointer was
where the mod had put it at the start (over the Cargo Bay by then), and the
game switched the Cargo Bay off; the rest of the hold repaired Hydroponics.
The pointer was set at the glide's start and again at its end only. Now it
is put on the room's current place every 50 ms while the camera moves, and
stops when the camera has arrived. Runs the real ship.lua under lupa.
"""
import unittest

from tests.test_lua_ship_needs_work import STUBS, SCRIPTS, lupa

DRIVE = r"""
delayed = {}
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = { ms = ms, fn = fn } end
function run_delayed(ms)
    local d = delayed; delayed = {}
    for _, q in ipairs(d) do if q.ms == ms then q.fn() else delayed[#delayed + 1] = q end end
end
aims = 0
camera_to = {}
pawn = { ForceCameraOnRoom = function(_, s) camera_to[#camera_to + 1] = s end }
ship_active = true
local base_first = FindFirstOf
function FindFirstOf(cls) if cls == "STVConstructionPawn" then return pawn end return base_first(cls) end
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
    local _, f, i = find(M, "aim")
    assert(f, "aim")
    debug.setupvalue(f, i, function() aims = aims + 1 return "on" end)
    point_at = find(M, "point_at")
    camera_arrived = find(M, "camera_arrived")
    assert(point_at and camera_arrived, "locals")
    M.active = function() return ship_active end
    local _, hf, hi = find(M, "hover_slot")
    function set_hover(s) debug.setupvalue(hf, hi, s) end
    assert(hf, "hover_slot")
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class PointerFollowsTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('ship'))")
        self.g = self.lua.globals()
        self.g.add_hull(3, None, 0, 100, 0)
        self.g.add_hull(3, None, 0, 100, 500)
        # The shared stub's slot is the hull count at call time; fix each.
        self.lua.execute("for i, h in ipairs(hulls) do local s = i - 1; h.BP_GetSlotIndex = function() return s end end")
        self.g.prepare(self.M)
        self.hull = self.g.hulls[2]

    def test_pointer_follows_during_the_glide(self):
        self.g.point_at(self.hull)
        start = self.g.aims
        for _ in range(5):
            self.g.run_delayed(50)
        self.assertGreaterEqual(self.g.aims - start, 5)

    def test_following_stops_when_the_camera_arrives(self):
        self.g.point_at(self.hull)
        self.g.run_delayed(50)
        self.g.camera_arrived()
        n = self.g.aims
        for _ in range(5):
            self.g.run_delayed(50)
        self.assertEqual(self.g.aims, n)

    # GPT review, 2026-12-12: the follow went on after the ship view lost
    # the pointer (a window or the map opened).
    def test_following_stops_when_the_ship_view_is_left(self):
        self.g.point_at(self.hull)
        self.g.run_delayed(50)
        self.g.ship_active = False
        n = self.g.aims
        for _ in range(5):
            self.g.run_delayed(50)
        self.assertEqual(self.g.aims, n)

    # Both re-reviews, 2026-12-12: after the follow stopped, the camera's
    # arrival (and a hover change) still aimed once more under the window.
    def test_arrival_after_leaving_the_view_does_not_aim(self):
        self.g.point_at(self.hull)
        self.g.run_delayed(50)
        self.g.ship_active = False
        self.g.run_delayed(50)         # the follow sees it and stops
        n = self.g.aims
        self.g.camera_arrived()
        self.assertEqual(self.g.aims, n)

    def test_arrival_after_leaving_and_coming_back_does_not_aim(self):
        # The target was dropped, so a later arrival in the ship view
        # does not send the pointer to the old room either.
        self.g.point_at(self.hull)
        self.g.ship_active = False
        self.g.run_delayed(50)
        self.g.ship_active = True
        n = self.g.aims
        self.g.camera_arrived()
        self.assertEqual(self.g.aims, n)

    def test_arrival_in_the_view_still_aims(self):
        # Negative twin.
        self.g.point_at(self.hull)
        self.g.run_delayed(50)
        n = self.g.aims
        self.g.camera_arrived()
        self.assertEqual(self.g.aims, n + 1)

    # GPT review: Down then Up at once in a room list. Room 1 still hovered,
    # the camera already going to room 2: room 1 is pointed at again.
    def test_quick_reversal_points_back(self):
        first = self.g.hulls[1]
        self.g.set_hover(0)            # room 1 (slot 0) under the pointer
        self.g.point_at(self.hull)     # Down: room 2, the camera moves
        self.g.point_at(first)         # Up at once: room 1
        cams = [self.g.camera_to[i] for i in range(1, len(self.g.camera_to) + 1)]
        self.assertEqual(cams, [1, 0])

    def test_hovered_room_with_camera_still_is_left_alone(self):
        # Negative twin: no camera move needed for the room already hovered.
        self.g.set_hover(0)
        self.g.point_at(self.g.hulls[1])
        self.assertEqual(len(self.g.camera_to), 0)

    def test_following_is_bounded(self):
        # The game's zoom end never reported: no more than about 1.5 s.
        self.g.point_at(self.hull)
        start = self.g.aims
        for _ in range(100):
            self.g.run_delayed(50)
        self.assertLessEqual(self.g.aims - start, 31)


if __name__ == "__main__":
    unittest.main()
