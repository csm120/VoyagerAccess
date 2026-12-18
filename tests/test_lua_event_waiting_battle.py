"""A battle that opens on arrival is the point's event: no "did not start".

Casey's play, 2026-11-28: at the Array a Sensor Alert came first, then the
battle setup ("Prepare for combat"), and 1.5 s later the mod said "The event
at Array did not start. Set course to another point and back to start it."
The combat screen is not in popups' windows and the event stays Activatable
(3) through the setup. Runs the real system.lua under lupa
(system.waiting_verdict, the look's decision).
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
local nop = setmetatable({}, { __index = function() return function() end end })
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "ship", "text", "hints", "tr", "combat", "dialogue", "focus", "help", "view", "events" }) do
    package.preload[m] = function() return nop end
end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class EventWaitingBattleTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('system'))")

    def verdict(self, **kw):
        t = self.lua.table_from(kw)
        return self.M.waiting_verdict(t)

    def test_battle_on_arrival_is_the_event(self):
        # The Array: a report was up (busy), then the combat setup, event still 3.
        self.assertEqual(self.verdict(busy=False, was_busy=True, waiting=True, battle=True), "battle")

    # Negative twin: the same without a battle is still said.
    def test_held_event_without_battle_is_said(self):
        self.assertEqual(self.verdict(busy=False, was_busy=True, waiting=True, battle=False), "say")

    def test_still_busy_waits(self):
        self.assertEqual(self.verdict(busy=True, was_busy=True, waiting=True, battle=False), "busy")

    def test_no_window_ever_up_is_quiet(self):
        self.assertEqual(self.verdict(busy=False, was_busy=False, waiting=True, battle=False), "quiet")

    # Casey's play, 2026-12-17: the Talaxian Baxial Freighter's Survey Ship
    # trade opened on arrival, the trade was made, and after CONTINUE "The
    # event at Talaxian Baxial Freighter did not start" was said. A trade
    # event stays Activatable (3) while its window is up and after it, so
    # the state never showed it open; its window opening does. popups tells
    # system.event_window_opened when the window opens; the arrival comes
    # about 0.75 s after it, so a window within 3 s before counts.
    def at(self, t):
        self.lua.execute(f"os.clock = function() return {t} end")

    def test_event_window_just_before_arrival_counts(self):
        self.at(100.0)
        self.M.event_window_opened()
        self.at(100.8)
        self.assertTrue(self.M.event_window_recent())

    # Negative twin: a window from long before (a decision already up while
    # travelling) is not this point's event (Opus review).
    def test_old_event_window_does_not_count(self):
        self.at(100.0)
        self.M.event_window_opened()
        self.at(110.0)
        self.assertFalse(self.M.event_window_recent())

    def test_no_event_window_does_not_count(self):
        self.at(5.0)
        self.assertFalse(self.M.event_window_recent())


FLOW = r"""
said = {}
windows = {}
timers = {}
close_cbs = {}
package.preload["speech"] = function() return setmetatable({ say = function(t) said[#said + 1] = t end },
    { __index = function() return function() end end }) end
package.preload["popups"] = function() return setmetatable({
    open_windows = function() return windows end,
    on_close = function(f) close_cbs[#close_cbs + 1] = f end,
}, { __index = function() return function() end end }) end
package.preload["dialogue"] = function() return setmetatable({ active = function() return false end },
    { __index = function() return function() end end }) end
package.preload["combat"] = function() return setmetatable({ screen_up = function() return false end },
    { __index = function() return function() end end }) end
function ExecuteInGameThreadWithDelay(ms, fn) timers[#timers + 1] = fn end
function fire() local t = timers timers = {} for _, f in ipairs(t) do f() end end
function close_all() windows = {} for _, f in ipairs(close_cbs) do f() end end
-- One point "B" with one event, its state and its config (the game's
-- GetEventById(id, 0, 0) answers the config, VM probe 2026-12-17).
state = 3
local function valid(t) t.IsValid = function() return true end return t end
local comp = valid({ EventIds = { ForEach = function(_, fn) fn(1, { get = function() return "Ev_B" end }) end } })
local actor = valid({ GetComponentByClass = function() return comp end })
local es = valid({
    GetEventStateById = function(_, id) return state end,
    GetEventById = function(_, id) return valid({ GetFullName = function() return "STVPOIEvent /Game/DA_POI_B.DA_POI_B" end }) end,
})
function StaticFindObject(p) if p == "B" then return actor end return valid({}) end
function FindFirstOf(c) if c == "STVEventSubsystem" then return es end return nil end
function RegisterHook() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class EventWindowIdentityTests(unittest.TestCase):
    """The waiting event's line through the real system.lua: the arrival,
    the 1.5 s look, the window closing, and the line said or not. GPT
    re-review (2026-12-17) asked that only the point's own event window
    count; the VM showed arrival windows whose event is not among the
    point's EventIds, so any event window after the arrival counts, and
    one up to 1 s before it."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(FLOW)
        self.lua.execute("print = function() end; os.clock = function() return T or 0 end; T = 100")
        self.M = self.lua.execute("return (require('system'))")
        self.M.hook_travel()
        self.g = self.lua.globals()

    def run_arrival(self, window_cfg=None, before=False, opened=True):
        if before and opened:
            self.M.event_window_opened(window_cfg)
            self.lua.execute("T = 100.5")
        self.M.arrived("B", "B")
        self.lua.execute('windows = { "/Engine/Transient.X.WBP_POIMultipleChoice_C_1" }')
        if not before and opened:
            self.M.event_window_opened(window_cfg)
        self.lua.execute("fire()")            # the look: a window up, busy
        self.lua.execute("T = 104; close_all(); fire()")   # closed, event still 3
        return list(self.g.said.values())

    def test_control_no_event_window_says_did_not_start(self):
        self.assertEqual(self.run_arrival(opened=False),
                         ["The event at B did not start. Set course to another point and back to start it."])

    def test_own_event_window_is_quiet(self):
        # The trade at the Talaxian freighter: its own window opened.
        self.assertEqual(self.run_arrival("STVPOIEvent /Game/DA_POI_B.DA_POI_B"), [])

    def test_arrival_window_not_among_the_points_events_is_quiet(self):
        # The VM, 2026-12-17: at the Talaxian Baxial Freighter the game
        # opened DA_POI_Tutorial_LostSpaceship, which is not in the
        # freighter's EventIds (only its resource event). Matching the
        # Config (GPT re-review's proposal) would have said "did not start"
        # here; any event window after the arrival counts.
        self.assertEqual(self.run_arrival("STVPOIEvent /Game/DA_POI_Tutorial_LostSpaceship.DA_POI_Tutorial_LostSpaceship"), [])

    def test_window_more_than_a_second_before_arrival_does_not_count(self):
        self.M.event_window_opened("STVPOIEvent /Game/DA_POI_B.DA_POI_B")
        self.lua.execute("T = 101.5")
        self.M.arrived("B", "B")
        self.lua.execute('windows = { "/Engine/Transient.X.Report_1" }')
        self.lua.execute("fire()")
        self.lua.execute("T = 104; close_all(); fire()")
        self.assertEqual(list(self.g.said.values()),
                         ["The event at B did not start. Set course to another point and back to start it."])

    def test_own_window_just_before_arrival_is_quiet(self):
        self.assertEqual(self.run_arrival("STVPOIEvent /Game/DA_POI_B.DA_POI_B", before=True), [])

    def test_window_config_unknown_counts_as_before(self):
        # Config unreadable: counted, as before this check (the false "did
        # not start" is what Casey met).
        self.assertEqual(self.run_arrival(None), [])


if __name__ == "__main__":
    unittest.main()
