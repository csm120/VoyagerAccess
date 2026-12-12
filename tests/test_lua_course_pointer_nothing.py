"""Set course with nothing under the game's pointer goes straight on.

Casey's play, 2026-12-11: twice Shift+Enter on the Borg Probe took 4 and 7
seconds to "under way". Both times Alt+Tab came with the key, the game's
pointer was over nothing at the selection and at the hold, the selection
waited its full 2 s for a detail panel, the hold ran its full second plus
1.5 s, and only then did DeclareTravel start the trip. Every logged hold
over nothing failed (also Class P Planet, 2026-11-29). Now: nothing under
the pointer at the selection gives the selection up at once, and nothing at
the hold tries DeclareTravel before the hold (the hold still runs if
DeclareTravel cannot, so the game's refusal reason is still said).
Runs the real system.lua under lupa, the game stubbed; delays are queued.
"""
import unittest

from tests.test_lua_techtree_opens import SCRIPTS, lupa
from tests.test_lua_view_travel import SYSTEM_STUBS

DRIVE = r"""
lines = {}
print = function(s) lines[#lines + 1] = s end
queue = {}
function ExecuteInGameThreadWithDelay(ms, fn) queue[#queue + 1] = { ms = ms, fn = fn } end
function StaticFindObject() return { IsValid = function() return true end } end
function run_next() local q = table.remove(queue, 1); q.fn(); return q.ms end
under, tapped, declared, held = "nothing", 0, 0, 0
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
    function set(name, value)
        for _, f in pairs(M) do
            if type(f) == "function" and setlocal(f, name, value) then return end
        end
        error("no local " .. name)
    end
    M.inspect_view = function() return false end
    package.loaded["help"] = { context = function() return "system" end }
    on_ship = false
    set("context_active", function(m) return m == "IMC_System_Map" end)
    set("selected_point", function() return { path = "/P", actor = {} } end)
    set("ship_at_point", function() return nil end)
    set("busy_now", function() return false end)
    set("input_action", function() return true end)
    set("on_screen", function() return true end)
    set("pawn", function() return { SetFocusPoint = function() end } end)
    set("aim_at", function() end)
    set("name_of", function() return "Borg Probe" end)
    set("under_pointer", function() return under end)
    set("tap", function() tapped = tapped + 1 return true end)
    set("declare_travel", function() declared = declared + 1 return declare_ok end)
    set("hold_set_course", function() held = held + 1 return true end)
    M.last_move = -100
end
function logged(s)
    for _, l in ipairs(lines) do if l:find(s, 1, true) then return true end end
    return false
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class PointerNothingTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(SYSTEM_STUBS + DRIVE)
        self.M = self.lua.execute("return (require('system'))")
        self.g = self.lua.globals()
        self.g.declare_ok = True
        self.g.prepare(self.M)

    # The selection (Shift+Enter): camera wait, then 600 ms, then the tap.
    def select_to_tap(self):
        self.assertTrue(self.M.course_key())
        # The point stays chosen with its action list (the stale check).
        self.g.set("selected", "/P")
        self.g.set("menu", self.lua.table())
        self.g.run_next()                    # camera wait: aims
        self.assertEqual(self.g.run_next(), 600)   # the look under the pointer

    def test_selection_over_nothing_goes_on_at_once(self):
        self.select_to_tap()
        self.assertEqual(self.g.tapped, 0)
        self.assertTrue(self.g.logged("system: set course"), list(self.g.lines.values()))
        self.assertFalse(any(q.ms == 2000 for q in self.g.queue.values()))

    def test_selection_on_the_point_taps_and_waits(self):
        # Negative twin: the point under the pointer is selected as before.
        self.g.under = "target"
        self.select_to_tap()
        self.assertEqual(self.g.tapped, 1)
        self.assertFalse(self.g.logged("system: set course"))
        self.assertTrue(any(q.ms == 2000 for q in self.g.queue.values()))

    # The course itself: 900 ms camera, aim, 700 ms, then the hold.
    def course_to_hold(self):
        set_course = self.g.find_local(self.M, "set_course")
        set_course("Borg Probe", "/P")
        self.assertEqual(self.g.run_next(), 900)
        self.assertEqual(self.g.run_next(), 700)

    def test_hold_over_nothing_declares_travel_first(self):
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (1, 0))

    def test_hold_over_nothing_still_holds_when_travel_cannot_be_declared(self):
        # CanTravel refused: the game's own hold, so its reason is said.
        self.g.declare_ok = False
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (1, 1))

    def test_hold_on_the_point_holds(self):
        # Negative twin: on the point, the game's hold and no DeclareTravel.
        self.g.under = "target"
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (0, 1))

    # Casey's play, 2026-12-11 15:49: Class P Planet 9 cycles away stayed off
    # screen after three zoom-outs; the pointer was on Voyager, the selection
    # selected Voyager, both holds failed, and the trip started after 11.7 s.
    def test_selection_on_another_object_goes_on_at_once(self):
        self.g.under = "other BP_SectorVoyager_C_2147470510"
        self.select_to_tap()
        self.assertEqual(self.g.tapped, 0)
        self.assertTrue(self.g.logged("system: set course"))

    def test_hold_on_another_object_declares_travel_first(self):
        self.g.under = "other BP_SectorVoyager_C_2147470510"
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (1, 0))

    def test_hidden_cursor_other_still_holds(self):
        self.g.under = "other BP_SectorVoyager_C_1 (hidden cursor)"
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (0, 1))

    # GPT and Fable reviews, 2026-12-12: the quick DeclareTravel went on
    # under a window or conversation that opened meanwhile.
    def test_busy_no_quick_declare(self):
        self.g.set("busy_now", lambda: True)
        self.course_to_hold()
        self.assertEqual(self.g.declared, 0)

    # GPT re-review, 2026-12-12: busy, the hold not available, and the
    # fallback DeclareTravel ran under the window anyway.
    def test_busy_and_no_hold_declares_nothing(self):
        self.g.set("busy_now", lambda: True)
        self.g.set("hold_set_course", lambda: False)
        self.course_to_hold()
        self.assertEqual(self.g.declared, 0)
        self.assertTrue(self.g.logged("not declared"))

    def test_not_busy_and_no_hold_declares(self):
        # Negative twin: the last fallback still runs with no window up.
        self.g.set("hold_set_course", lambda: False)
        self.course_to_hold()
        self.assertEqual(self.g.declared, 1)

    # GPT review: CanTravel refused with another object under the pointer;
    # the hold there could take that object. Aimed once more, then not set.
    def test_other_object_refused_never_holds(self):
        self.g.under = "other BP_POI_Planet_C_7"
        self.g.declare_ok = False
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (1, 0))
        steps = 0
        while len(self.g.queue) and steps < 6:   # aimed once more, to its end
            self.g.run_next()
            steps += 1
        self.assertGreaterEqual(steps, 2)
        self.assertEqual((self.g.declared, self.g.held), (2, 0))
        self.assertTrue(self.g.logged("no hold over other"))

    # Fable review: a DeclareTravel trip was named from the pawn's
    # PoiSelectedForTravel, still the trip before (Casey's log, 2026-12-11
    # 23:19: "under way to Asteroid Field" for Class O Planet).
    def started(self, declared):
        self.lua.execute("""
            local old = { IsValid = function() return true end,
                GetOwner = function() return { IsValid = function() return true end, nm = "Asteroid Field", p = "/A" } end }
            set("pawn", function() return { PoiSelectedForTravel = old } end)
            set("path_of", function(a) return a.p or "/O" end)
            set("name_of", function(a) return a.nm end)
            set("battle_up", function() return false end)
        """)
        self.g.set("pending", self.lua.table(name="Class O Planet", path="/O", declared=declared))
        self.g.find_local(self.M, "on_started")()

    def test_declared_trip_keeps_its_name(self):
        self.started(True)
        self.assertTrue(self.g.logged("under way to Class O Planet"), list(self.g.lines.values()))

    def test_held_trip_takes_the_games_target(self):
        # Negative twin: a trip from the hold is named from the game's target.
        self.started(None)
        self.assertTrue(self.g.logged("under way to Asteroid Field"), list(self.g.lines.values()))

    def test_hidden_cursor_nothing_still_holds(self):
        # A hidden cursor's "nothing" proves nothing (GPT and Fable reviews).
        self.g.under = "nothing (hidden cursor)"
        self.course_to_hold()
        self.assertEqual((self.g.declared, self.g.held), (0, 1))


if __name__ == "__main__":
    unittest.main()
