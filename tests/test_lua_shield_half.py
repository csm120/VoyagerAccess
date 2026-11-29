"""Each side's shield is said when it falls to half, for both ships.

Casey, 2026-11-28: the hull is said at its milestones but a shield only once
it is down, when the systems behind it are already open. He chose 50% only,
and the enemy's too, as a sighted player sees both ships' shield bars. The
figures are the shield widget's own shieldValue and MaxShield (WBP_SHIELDS_LR
and _UD, header dump). Runs the real combat.lua under lupa (shield_half only:
when to speak); the live figures are checked by hearing.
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
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "ship", "text", "hints", "focus", "help", "view", "dialogue", "tr" }) do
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
class ShieldHalfTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('combat'))")

    def test_falling_to_half_is_said(self):
        self.assertTrue(self.M.shield_half(62, 48))
        self.assertTrue(self.M.shield_half(51, 50))

    # Negative twins.
    def test_already_below_half_is_quiet(self):
        self.assertFalse(self.M.shield_half(40, 30))

    def test_straight_to_zero_is_left_to_shield_down(self):
        self.assertFalse(self.M.shield_half(80, 0))

    def test_rising_is_quiet(self):
        self.assertFalse(self.M.shield_half(30, 60))

    def test_percent_is_the_widgets_fraction(self):
        # Read live, Casey's battle 2026-11-28: bow shieldValue 0.4925 with
        # MaxShield 1200; dividing by MaxShield gave 0% and nothing was said.
        self.assertEqual(self.M.shield_pct_of(0.49249260691078), 49)
        self.assertEqual(self.M.shield_pct_of(1.0), 100)
        self.assertIsNone(self.M.shield_pct_of(1200.0))

    # Reviews, 2026-11-28: compare the fractions, not rounded percents, and
    # re-arm a side only once it has recharged above 60%.
    def test_crossing_is_on_the_fraction(self):
        st = self.lua.table_from({})
        self.assertFalse(self.M.shield_watch(st, 0.51))
        self.assertFalse(self.M.shield_watch(st, 0.504))   # 50.4%: not half yet
        self.assertTrue(self.M.shield_watch(st, 0.49))

    def test_hovering_near_half_is_said_once(self):
        st = self.lua.table_from({})
        self.M.shield_watch(st, 0.9)
        self.assertTrue(self.M.shield_watch(st, 0.49))
        self.assertFalse(self.M.shield_watch(st, 0.52))
        self.assertFalse(self.M.shield_watch(st, 0.48))
        self.M.shield_watch(st, 0.7)
        self.assertTrue(self.M.shield_watch(st, 0.45))

    def test_unknown_is_quiet(self):
        self.assertFalse(self.M.shield_half(None, 40))


if __name__ == "__main__":
    unittest.main()
