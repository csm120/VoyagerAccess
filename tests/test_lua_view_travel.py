"""V during Set course and during a trip; DeclareTravel not from the ship view.

Casey's play, 2026-12-03: Shift+Enter on the Sector Map, then V about two
seconds later while the mod was still aiming. V switched to the ship view,
both holds missed (the second aimed at 12,0 over the ship view), and the
DeclareTravel fallback sent Voyager off from the ship view. The trip stuck
at 51 percent (IsTravelling true, OnTravelProgress silent for minutes), and
every later V said "Ship view" while the game, travelling, kept the map.
Runs the real view.lua and system.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

VIEW_STUBS = r"""
print = function() end
said = {}
package.preload["speech"] = function() return setmetatable({ say = function(t) said[#said + 1] = t end },
    { __index = function() return function() end end }) end
package.preload["focus"] = function() return setmetatable({ virtual_window_open = function() return false end },
    { __index = function() return function() end end }) end
on_ship = false
package.preload["ship"] = function() return setmetatable({
    active = function() return on_ship end,
    list_open = function() return false end,
}, { __index = function() return function() end end }) end
aiming, travelling, in_sector = false, false, false
package.preload["system"] = function() return setmetatable({
    course_aiming = function() return aiming end,
    travelling = function() return travelling end,
    sector = function() return in_sector end,
    travel_status = function() return "Traveling to System 9 8 5 6 point 2, 51 percent of the way" end,
}, { __index = function() return function() end end }) end
ctx = "system"
package.preload["help"] = function() return setmetatable({ context = function() return ctx end },
    { __index = function() return function() end end }) end
windows = {}
package.preload["popups"] = function() return setmetatable({ open_windows = function() return windows end },
    { __index = function() return function() end end }) end
for _, m in ipairs({ "crumb", "dialogue", "text", "hints", "calllisten", "screen", "tr", "keys" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
later = {}
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay(ms, fn) later[#later + 1] = fn end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function FindFirstOf() return nil end
function FindAllOf() return {} end
clicked = 0
local bar = { HandleButtonPressed = function() end, HandleButtonReleased = function() end,
    HandleButtonClicked = function() clicked = clicked + 1 end }
function setup(M)
    for i = 1, 255 do
        local n = debug.getupvalue(M.toggle, i)
        if n == nil then break end
        if n == "find" then debug.setupvalue(M.toggle, i, function() return bar end) end
    end
end
function run_later() local l = later; later = {}; for _, f in ipairs(l) do f() end end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ViewTravelTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(VIEW_STUBS)
        self.M = self.lua.execute("return (require('view'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)

    def said(self):
        return list(self.g.said.values())

    def test_v_while_aiming_clicks_nothing(self):
        self.g.aiming = True
        self.M.toggle()
        self.assertEqual(self.g.clicked, 0)
        self.assertEqual(self.said(), ["Setting course, one moment."])

    def test_v_on_the_map_while_travelling_does_not_claim_ship_view(self):
        self.g.travelling = True
        self.M.toggle()
        self.assertEqual(self.g.clicked, 1)
        self.assertNotIn("Ship view", self.said())
        self.g.run_later()   # the game kept the map
        self.assertEqual(self.said(), ["The view did not change while Voyager travels.",
                                       "Traveling to System 9 8 5 6 point 2, 51 percent of the way"])

    def test_two_v_presses_say_the_trip_line_once(self):
        # Fable re-review, 2026-12-03: each V queued its own check.
        self.g.travelling = True
        self.M.toggle()
        self.M.toggle()
        self.g.run_later()
        self.assertEqual(self.said(), ["The view did not change while Voyager travels.",
                                       "Traveling to System 9 8 5 6 point 2, 51 percent of the way"])

    def test_trip_ended_during_the_wait_says_nothing(self):
        # GPT and Fable reviews, 2026-12-03: Voyager arrived inside the wait
        # and "did not change while Voyager travels" was said after the trip.
        self.g.travelling = True
        self.M.toggle()
        self.g.travelling = False
        self.g.run_later()
        self.assertEqual(self.said(), [])

    def test_window_over_the_map_during_the_wait_says_nothing(self):
        # An arrival window or conversation came up: not the map's refusal.
        self.g.travelling = True
        self.M.toggle()
        self.g.ctx = "event"
        self.g.run_later()
        self.assertEqual(self.said(), [])

    def test_v_while_travelling_that_does_switch_says_nothing_more(self):
        self.g.travelling = True
        self.M.toggle()
        self.g.on_ship = True   # the game did switch: help.lua announces the view
        self.g.run_later()
        self.assertEqual(self.said(), [])

    def test_v_not_travelling_says_ship_view_at_once(self):
        # Negative twin: no trip, no aim, the old immediate line.
        self.M.toggle()
        self.assertEqual(self.g.clicked, 1)
        self.assertEqual(self.said(), ["Ship view"])


SYSTEM_STUBS = r"""
print = function() end
on_ship = true
journey_looked = 0
package.preload["tr"] = function()
    return { line = function(s) return s end, word = function(s) return s end, fill = function(s) return s end }
end
package.preload["ship"] = function() return setmetatable({ active = function() return on_ship end },
    { __index = function() return function() end end }) end
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "focus", "dialogue", "combat", "hints", "text", "events", "help" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
function FindFirstOf(cls) if cls == "STVJourneySubsystem" then journey_looked = journey_looked + 1 end return nil end
function FindAllOf() return {} end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
local function up(fn, name, seen)
    seen = seen or {}
    if seen[fn] then return nil end
    seen[fn] = true
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then return v end
        if type(v) == "function" then
            local a = up(v, name, seen)
            if a ~= nil then return a end
        end
    end
end
function find_local(M, name)
    for _, f in pairs(M) do
        if type(f) == "function" then
            local v = up(f, name)
            if v ~= nil then return v end
        end
    end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class DeclareTravelShipViewTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(SYSTEM_STUBS)
        self.M = self.lua.execute("return (require('system'))")
        self.g = self.lua.globals()
        self.declare = self.g.find_local(self.M, "declare_travel")
        self.assertIsNotNone(self.declare, "declare_travel not reachable")

    def test_no_declare_travel_from_the_ship_view(self):
        self.assertFalse(self.declare("System 9 8 5 6 point 2", "/Game/X.Y"))
        self.assertEqual(self.g.journey_looked, 0)

    def test_declare_travel_tried_from_the_map(self):
        # Negative twin: on the map it goes on to the journey (which the
        # stubs leave out, so it still returns false).
        self.g.on_ship = False
        self.declare("System 9 8 5 6 point 2", "/Game/X.Y")
        # At least once: since 2026-12-18 the ship lookup asks the journey
        # for ControlledShip too.
        self.assertGreaterEqual(self.g.journey_looked, 1)

    def test_course_aiming_bounded(self):
        self.assertFalse(self.M.course_aiming())

    def set_since(self, ago):
        # course_since through its upvalue, os.time() seconds ago.
        self.lua.execute("""
            local M, ago = ...
            for i = 1, 255 do
                local n = debug.getupvalue(M.course_aiming, i)
                if n == nil then break end
                if n == "course_since" then debug.setupvalue(M.course_aiming, i, ago and os.time() - ago or nil) end
            end
        """, self.M, ago)

    def test_course_aiming_covers_a_zoomed_request(self):
        # GPT and Fable reviews, 2026-12-03: three zoom-outs and a second
        # hold run to about 9.7 s; 9 s let V through near the end.
        self.set_since(10)
        self.assertTrue(self.M.course_aiming())
        self.set_since(13)
        self.assertFalse(self.M.course_aiming())   # still bounded

    def shift_enter_then_enter(self, enter=True):
        # The real course_key and select_in_game, the game stubbed; delays
        # are queued, not run.
        self.lua.execute(r"""
            local M = ...
            queue = {}
            function ExecuteInGameThreadWithDelay(ms, fn) queue[#queue + 1] = fn end
            function StaticFindObject() return { IsValid = function() return true end } end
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
            function set(name, value)
                for _, f in pairs(M) do
                    if type(f) == "function" and setlocal(f, name, value) then return end
                end
                error("no local " .. name)
            end
            M.inspect_view = function() return false end
            package.loaded["help"] = { context = function() return "system" end }
            set("context_active", function(m) return m == "IMC_System_Map" end)
            set("selected_point", function() return { path = "/P", actor = {} } end)
            set("ship_at_point", function() return nil end)
            set("busy_now", function() return false end)
            set("input_action", function() return true end)
            set("on_screen", function() return true end)
            set("pawn", function() return { SetFocusPoint = function() end } end)
            set("aim_at", function() end)
            M.last_move = -100
        """, self.M)
        self.assertTrue(self.M.course_key())
        self.assertTrue(self.M.course_aiming())          # the selection's aim
        if not enter:
            return
        # Enter on Set course while the selection runs: a new request.
        set_course = self.g.find_local(self.M, "set_course")
        set_course("Asteroid", "/P")
        self.g.set("menu", None)
        self.assertTrue(self.M.course_aiming())

    def test_old_selection_does_not_clear_the_new_aim(self):
        # Fable re-review, 2026-12-03: the old selection job, now stale,
        # cleared the newer request's aim, and V was let through mid-aim.
        self.shift_enter_then_enter()
        first = self.g.queue[1]       # the selection's first step
        first()
        self.assertTrue(self.M.course_aiming())

    def test_abandoned_selection_clears_its_own_aim(self):
        # Negative twin: a move after Shift+Enter (menu gone, no course)
        # ends the selection's aim.
        self.shift_enter_then_enter(enter=False)
        self.g.set("menu", None)
        self.assertTrue(self.M.course_aiming())
        self.g.queue[1]()                 # the stale selection gives up
        self.assertFalse(self.M.course_aiming())

    def test_request_that_ends_at_once_clears_the_aim(self):
        # No pawn: set_course returns at once; V must not say "Setting
        # course" for the next 9 s (both reviews, 2026-12-03).
        set_course = self.g.find_local(self.M, "set_course")
        self.assertIsNotNone(set_course)
        set_course("Asteroid", "/Game/X.Y")
        self.assertFalse(self.M.course_aiming())


if __name__ == "__main__":
    unittest.main()
