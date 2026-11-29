"""ship.lua: Shift+J lists only the rooms that need work.

Casey, 2026-11-29: "is there a way I can get a readout of what rooms are
damaged?" The game has no such list (the Overview's tabs and the Bridge give
none), and J lists every room, ruined rooms left out. Shift+J lists damaged
and ruined rooms and rooms under repair, paused or not. Runs the real
ship.lua under lupa with room hulls stubbed (ship.needs_work).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
for _, m in ipairs({ "crumb", "keys", "help", "text", "popups", "rooms",
        "construction", "combat", "resources", "view", "system" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
said = {}
package.preload["speech"] = function() return setmetatable({ say = function(t) said[#said + 1] = t end },
    { __index = function() return function() end end }) end
-- tr returns its text, so a busy room's state is read as in the game
-- (with nil it threw inside room_state's pcall; Fable review, 2026-11-29).
package.preload["tr"] = function() return setmetatable({ lower = function(s) return s and s:lower() end,
    word = function(s) return s end, fill = function(t, s) return (t:gsub("{s}", s)) end },
    { __index = function() return function() end end }) end
hint_calls = 0
-- Counts the hints given, honouring quiet as the real hints.lua does.
package.preload["hints"] = function()
    local H = { quiet = false }
    H.text = function() if H.quiet then return "" end hint_calls = hint_calls + 1; return "" end
    return H
end
dismissed = {}
-- As the real one: it closes an open room list, so a call made after the new
-- list is set would close it (Fable re-review).
package.preload["focus"] = function() return setmetatable({ dismiss_mod_lists = function(why)
        dismissed[#dismissed + 1] = why
        local ship = require("ship")
        if ship.list_open() then ship.list_dismiss() end
    end }, { __index = function() return function() end end }) end
package.preload["screen"] = function() return setmetatable({ shown = function(w) return w and w.shown == true end },
    { __index = function() return function() end end }) end
local TYPES = { [0] = "None", [1] = "RuinedRoom", [2] = "TurboShaft", [3] = "CargoBay" }
local enum = { GetNameByValue = function(_, v)
    return { ToString = function() return "ESTVRoomType::" .. TYPES[v] end } end }
function StaticFindObject(path) if path:find("ESTVRoomType", 1, true) then return enum end end
function FindFirstOf() return nil end
hulls = {}
function FindAllOf(cls) if cls == "STVRoomHull" then return hulls end return {} end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
local function part(visible) return { IsValid = function() return true end, IsVisible = function() return visible end } end
local function text(s) return { shown = s ~= "", GetText = function() return { ToString = function() return s end } end } end
text_block = text
-- A room: type number, which state part shows, work state (ESTVRoomState) and its text.
function room(t, shows, kind, state_text, left)
    local w = { IsValid = function() return true end, StateText = text(state_text or ""), CycleText = text(""),
        State = { State = kind or 0, RemainingCycles = left or 2 }, IsPaused = false }
    for _, n in ipairs({ "Damaged_NoLifeSupport_State", "Damaged_State", "Offline_State", "PauseImage" }) do
        w[n] = part(n == shows)
    end
    return { hull = { GetRoomType = function() return t end, RoomHullWidget = w }, deck = 3, y = 0 }
end
-- A room hull in the level for rooms(): z sets the deck, y the place.
function add_hull(t, shows, kind, z, y)
    local r = room(t, shows, kind)
    local h = r.hull
    h.IsValid = function() return true end
    h.GetFullName = function() return "STVRoomHull /Game/Map.Map:PersistentLevel.Hull_" .. #hulls end
    h.K2_GetActorLocation = function() return { Z = z, Y = y } end
    h.BP_GetSlotIndex = function() return #hulls end
    hulls[#hulls + 1] = h
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class NeedsWorkTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('ship'))")
        self.room = self.lua.globals().room

    def test_damaged_room_needs_work(self):
        self.assertTrue(self.M.needs_work(self.room(3, "Damaged_State")))

    def test_damaged_without_life_support_needs_work(self):
        self.assertTrue(self.M.needs_work(self.room(3, "Damaged_NoLifeSupport_State")))

    def test_ruined_room_needs_work(self):
        self.assertTrue(self.M.needs_work(self.room(1, None)))

    def test_repair_under_way_needs_work(self):
        self.assertTrue(self.M.needs_work(self.room(3, None, 3, "Repairing")))

    # Negative twins: a working room, a switched-off room, a room being
    # built, empty space and a turbolift are not listed.
    def test_working_room_does_not(self):
        self.assertFalse(self.M.needs_work(self.room(3, None)))

    def test_switched_off_room_does_not(self):
        self.assertFalse(self.M.needs_work(self.room(3, "Offline_State")))

    def test_room_being_built_does_not(self):
        self.assertFalse(self.M.needs_work(self.room(3, None, 1, "Building")))

    def test_groups(self):
        self.assertEqual(self.M.work_group(self.room(3, "Damaged_State")), "damaged")
        self.assertEqual(self.M.work_group(self.room(3, None, 4)), "damaged")   # ESTVRoomState 4
        self.assertEqual(self.M.work_group(self.room(3, None, 3, "Repairing")), "repair")
        self.assertEqual(self.M.work_group(self.room(1, None)), "ruined")

    # Casey, 2026-11-29: damaged rooms first, ruined rooms last, each group
    # in ship order; GPT review: repairs under way after untouched damage.
    def test_order_damaged_then_repairs_then_ruined(self):
        items = self.lua.eval("""{
            { text = "Ruined Room, Deck 3", group = "ruined" },
            { text = "Life Support, repairing, Deck 1", group = "repair" },
            { text = "Cargo Bay, Damaged, Deck 5", group = "damaged" },
            { text = "Ruined Room, Deck 4", group = "ruined" } }""")
        out = self.M.work_order(items)
        self.assertEqual([out[i].text for i in range(1, len(out) + 1)],
                         ["Cargo Bay, Damaged, Deck 5", "Life Support, repairing, Deck 1",
                          "Ruined Room, Deck 3", "Ruined Room, Deck 4"])

    def test_search_does_not_use_up_the_enter_hint(self):
        # GPT review: a finished upgrade waiting for Enter counted the
        # "Enter finishes it" hint while being left out of the list.
        self.M.needs_work(self.room(3, None, 2, "Upgrading", 0))
        self.assertEqual(self.lua.globals().hint_calls, 0)

    # The lists themselves, over real ship.lua rooms().
    def said(self):
        s = self.lua.globals().said
        return [s[i] for i in range(1, len(s) + 1)]

    def test_shift_j_with_nothing_keeps_j_open(self):
        # Fable review: the J list closed without a word.
        self.lua.globals().add_hull(3, None, 0, 0, 0)
        self.M.list_toggle(False)
        self.M.list_toggle(True)
        self.assertEqual(self.said()[-1], "No rooms need repair")
        self.assertTrue(self.M.list_open())

    def test_shift_j_opens_at_its_top_and_closes_other_lists(self):
        g = self.lua.globals()
        g.add_hull(3, None, 0, 0, 0)               # working, not listed
        g.add_hull(1, None, 0, 0, -100)            # ruined
        g.add_hull(3, "Damaged_State", 0, 0, -200) # damaged
        self.M.list_toggle(True)
        self.assertTrue(self.said()[-1].endswith("1 of 2"), self.said())
        self.assertIn("Damaged", self.said()[-1])
        self.assertEqual(len(g.dismissed), 1)
        self.assertTrue(self.M.list_open())
        # Shift+J again closes it.
        self.M.list_toggle(True)
        self.assertEqual(self.said()[-1], "Closed")
        self.assertFalse(self.M.list_open())

    def test_j_over_shift_j_starts_from_its_room(self):
        # Fable review: J opened on the ship view's old room.
        g = self.lua.globals()
        g.add_hull(3, None, 0, 0, 0)                 # deck 1 working room, first in J
        g.add_hull(3, None, 0, -1000, 0)             # a working room one deck down
        g.add_hull(3, "Damaged_State", 0, -1000, -50)  # damaged, beside it
        self.M.list_toggle(True)
        self.M.list_toggle(False)
        last = self.said()[-1]
        self.assertTrue(last.endswith("3 of 3"), last)

    def test_building_the_list_uses_no_hint(self):
        # Fable re-review: describe() for every listed room counted hints.
        g = self.lua.globals()
        g.add_hull(3, None, 3, 0, 0)
        hull = g.hulls[1]
        hull.RoomHullWidget.State.RemainingCycles = 0   # finished, waiting for Enter
        hull.RoomHullWidget.StateText = g.text_block("Repairing")
        self.lua.execute("hint_calls = 0")
        self.lua.execute("require('ship').list_toggle(true)")
        # Only the line said for the open item may count it, not the build.
        self.assertLessEqual(g.hint_calls, 1)

    def test_empty_space_and_turbolift_do_not(self):
        self.assertFalse(self.M.needs_work(self.room(0, None)))
        self.assertFalse(self.M.needs_work(self.room(2, None)))


if __name__ == "__main__":
    unittest.main()
