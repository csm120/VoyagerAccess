"""Enter on finished work says the room's new state.

Casey's play, 2026-12-11: Enter on Main Engineering ("upgrading, ready, Enter
finishes it") and on the Regeneration Alcoves finished the upgrade and said
nothing; the room read "on, B'Elanna" only on the next Enter, 3 s later. The
game's state change came with the tile still showing its old "ready" text,
which 0.4.22 drops (offering Enter on a finished room was wrong), so nothing
was left to say. Now Enter on a ready room looks again until the tile
changes and says the new line. Runs the real ship.lua under lupa with its
local helpers replaced through their upvalues.
"""
import unittest

from tests.test_lua_ship_needs_work import STUBS, SCRIPTS, lupa

DRIVE = r"""
queue = {}
function ExecuteInGameThreadWithDelay(ms, fn) queue[#queue + 1] = { ms = ms, fn = fn } end
function run_next() local q = table.remove(queue, 1); q.fn(); return q.ms end
done, window, tile_lag = false, false, false
local hull = { GetRoomType = function() return 3 end, OnHoveredRoom = function() end,
    ClickedRoom = function() end, BP_GetSlotIndex = function() return 7 end }
local room = { hull = hull, deck = 10 }
local function setlocal(fn, name, value, seen)
    seen = seen or {}
    if seen[fn] then return false end
    seen[fn] = true
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then debug.setupvalue(fn, i, value) return true end
        if type(v) == "function" and setlocal(v, name, value, seen) then return true end
    end
    return false
end
function prepare(M)
    local function set(name, value) assert(setlocal(M.open, name, value), name) end
    set("rooms", function() return { room } end)
    set("index_of_selected", function() return 1 end)
    set("raw_name", function() return "MainEngineering" end)
    set("describe", function(r, with_deck)
        local s = (done and not tile_lag) and "Main Engineering, on, B'Elanna" or "Main Engineering, upgrading, ready, Enter finishes it"
        return with_deck and ("Deck 10, " .. s) or s
    end)
    M.work_group = function() return done and "fine" or "ready" end
    M.active = function() return true end
    package.loaded["rooms"] = { window_open = function() return window end }
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class EnterFinishesTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('ship'))")
        self.g = self.lua.globals()
        self.g.prepare(self.M)

    def said(self):
        return list(self.g.said.values())

    def test_finished_work_said_after_enter(self):
        self.M.open()
        self.assertEqual(self.said(), [])          # nothing at once
        self.g.done = True                         # the tile changes
        while len(self.g.queue) > 0:
            self.g.run_next()
        self.assertEqual(self.said(), ["Main Engineering, on, B'Elanna"])

    def test_tile_slow_to_change_still_said(self):
        self.M.open()
        self.g.run_next()                          # first look: still ready
        self.g.done = True
        while len(self.g.queue) > 0:
            self.g.run_next()
        self.assertEqual(self.said(), ["Main Engineering, on, B'Elanna"])

    # Fable review, 2026-12-12 (Casey's log): the state moved on while the
    # tile's text still offered Enter, and the stale line was said.
    def test_tile_text_behind_the_state_waits(self):
        self.M.open()
        self.g.done = True
        self.g.tile_lag = True
        self.g.run_next()                          # state done, text not yet
        self.g.tile_lag = False
        while len(self.g.queue) > 0:
            self.g.run_next()
        self.assertEqual(self.said(), ["Main Engineering, on, B'Elanna"])

    def test_bounded_when_it_never_changes(self):
        self.M.open()
        n = 0
        while len(self.g.queue) > 0 and n < 20:
            self.g.run_next()
            n += 1
        self.assertLess(n, 6)
        self.assertEqual(self.said(), [])

    def test_room_not_ready_no_looks(self):
        # Negative twin: Enter on a room with no finished work only opens it.
        self.g.done = True
        self.M.open()
        self.assertEqual(len(self.g.queue), 0)

    def test_window_opened_says_nothing_more(self):
        # A room window that opened is read by its own reader.
        self.M.open()
        self.g.done = True
        self.g.window = True
        while len(self.g.queue) > 0:
            self.g.run_next()
        self.assertEqual(self.said(), [])


if __name__ == "__main__":
    unittest.main()
