"""The battle target line repeats only after Tab.

Casey's play, 2026-11-30: "Target: Kazon Fighter Zeta, hull 11 of 23" was
said twice within a second, nothing changed. The game sends its own target
event again after an attack order or a pause; the mod let a repeat through
after any key, to keep a Tab on the one enemy left answered (firefly82,
2026-10-23). The helper now reports Tab by name (keys.tab_at), so only a Tab
lets the same line through. Runs the real combat.lua and keys.lua under lupa.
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
for _, m in ipairs({ "speech", "screen", "crumb", "popups", "ship", "text", "hints", "focus", "help", "view", "dialogue", "tr" }) do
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
class TargetRepeatTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('combat'))")

    def test_same_line_soon_without_tab_is_quiet(self):
        # The game's own repeat after an order or a pause (any other key).
        self.assertFalse(self.M.target_repeat(True, True, True, 1.0, False))

    def test_same_line_after_tab_is_said(self):
        # A Tab on the one enemy left is answered (firefly82).
        self.assertTrue(self.M.target_repeat(True, True, True, 1.0, True))

    def test_new_hull_or_ship_is_said(self):
        self.assertTrue(self.M.target_repeat(True, True, False, 1.0, False))
        self.assertTrue(self.M.target_repeat(True, False, True, 1.0, False))

    # Casey, 2026-11-30: "when tabbing through ships it would be helpful to
    # hear 1 of 1, 1 of 2". From the enemy list beside the target panel, in
    # its screen order; the targeted mark first, the ship's name when the
    # mark has not moved yet.
    def entries(self, rows):
        t = self.lua.eval("{}")
        for k, (i, name, sel) in enumerate(rows, 1):
            t[k] = self.lua.table_from({"i": i, "name": name, "selected": sel})
        return t

    def test_position_by_the_targeted_mark(self):
        rows = self.entries([(1, "Kazon Fighter Beta", True), (0, "Kazon Fighter Alpha", False)])
        self.assertEqual(self.M.position_of(rows, "Kazon Fighter Beta"), "2 of 2")

    def test_position_by_name_when_the_mark_lags(self):
        rows = self.entries([(0, "Kazon Fighter Alpha", True), (1, "Kazon Fighter Beta", False)])
        self.assertEqual(self.M.position_of(rows, "Kazon Fighter Beta"), "2 of 2")

    def test_one_enemy(self):
        rows = self.entries([(0, "Vidiian Warship", True)])
        self.assertEqual(self.M.position_of(rows, "Vidiian Warship"), "1 of 1")

    def test_no_list_says_nothing(self):
        self.assertIsNone(self.M.position_of(self.entries([]), "Vidiian Warship"))

    def test_same_line_later_is_said(self):
        self.assertTrue(self.M.target_repeat(True, True, True, 5.0, False))
