"""C says the warp core's integrity after the hull, with its repair.

Casey, 2026-11-28: the warp core repair has no notice when it finishes, and
he asked for it in the C list. Laid out as the hull line is ("Hull 259, max
400, plus 3 per cycle"), always listed so C answers whether the repair is
done. The figures are STVConstructionManager's GetWarpCoreIntegrity,
GetMaxWarpCoreIntegrity and GetWarpCoreIntegrityRepairPerCycle (read live in
his game: 160.0, 160.0, 8). Runs the real resources.lua under lupa
(warp_core_line only).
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
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "ship", "text", "hints", "focus", "help", "view", "combat", "dialogue", "techtree" }) do
    package.preload[m] = function() return nop end
end
package.preload["tr"] = function() return setmetatable({ word = function(s) return s end, lower = string.lower }, { __index = function() return function(s) return s end end }) end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ResourcesWarpCoreTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('resources'))")

    def test_damaged_core_says_its_repair(self):
        self.assertEqual(self.M.warp_core_line(120.0, 160.0, 8), "Warp core integrity 120, max 160, plus 8 per cycle")

    # Negative twins.
    def test_repaired_core_says_no_repair(self):
        self.assertEqual(self.M.warp_core_line(160.0, 160.0, 8), "Warp core integrity 160, max 160")

    def test_no_figures_no_line(self):
        self.assertIsNone(self.M.warp_core_line(None, 160.0, 8))


if __name__ == "__main__":
    unittest.main()
