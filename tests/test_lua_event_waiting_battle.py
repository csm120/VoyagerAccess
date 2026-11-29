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


if __name__ == "__main__":
    unittest.main()
