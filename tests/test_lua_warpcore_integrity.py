"""Main Engineering's running tier says the warp core's damage and repair.

Casey, 2026-11-28: after a subspace shear wave damaged the warp core (tier 2
locked), he asked how to find out the repair's status. The game's Warp Core
tab shows it (WBP_MainEngineeringModule: WarpCoreDamaged_TXT, Integrity,
RepairSpeed, a progress bar); the mod read only the tiers. The figures come
from STVConstructionManager (GetWarpCoreIntegrity, GetMaxWarpCoreIntegrity,
GetWarpCoreIntegrityRepairPerCycle). Runs the real warpcore.lua under lupa
with the manager stubbed; that the live functions return these numbers is
checked by hearing.
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
package.preload["speech"] = function() return { say = function() end } end
INTEGRITY, MAX, RATE = 40.0, 100.0, 7.5
local cm = {
    IsValid = function() return true end,
    GetSelectedWarpcoreLevel = function() return 1 end,
    GetMaxSelectableWarpcoreLevel = function() return 1 end,
    GetWarpcoreInfo = function() return { WarpcoreEnergyOutputMax = 120, DeuteriumAmount = 1800 } end,
    GetEnergyProducedPerDeuterium = function() return 5 end,
    GetWarpCoreIntegrity = function() return INTEGRITY end,
    GetMaxWarpCoreIntegrity = function() return MAX end,
    GetWarpCoreIntegrityRepairPerCycle = function() return RATE end,
}
function FindFirstOf(c) if c == "STVConstructionManager" then return cm end end
function FindAllOf() return {} end
function StaticFindObject() return nil end
function ExecuteInGameThreadWithDelay() end
"""

TIER1 = "/Engine/Transient.X:WBP_MainEngineeringModule_C_3.WidgetTree_4.Button_Tier1"


@unittest.skipIf(lupa is None, "lupa not installed")
class WarpcoreIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('warpcore'))")

    def test_damaged_core_says_integrity_and_repair(self):
        said = self.M.label(TIER1)
        self.assertIn("Warp core integrity 40 of 100, repairs 7.5 per cycle", said)

    # Negative twin: a whole core says nothing more.
    def test_whole_core_says_nothing_more(self):
        self.lua.execute("INTEGRITY = 100.0")
        self.assertNotIn("integrity", self.M.label(TIER1))


if __name__ == "__main__":
    unittest.main()
