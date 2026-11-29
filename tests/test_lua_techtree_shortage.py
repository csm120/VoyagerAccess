"""The Research tree says which cost is short, as rooms already do.

Casey's play, 2026-11-28: Crew Tier 3 said "8 cycles, 100 research points, 8
dilithium, 25 tritanium. Insufficient Resources" and not which one; a sighted
player sees the short cost in red. Casey chose (2026-11-28) to have it said.
The costs are the panel's icon numbers (techtree.view_texts); the stock is
STVResourceManager:GetResourceAmount, as construction.lua's shortages use.
Runs the real techtree.lua under lupa (shortage_text only); that the live
resource names answer is checked by hearing.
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
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "ship", "text", "hints", "focus", "help", "view", "combat", "dialogue" }) do
    package.preload[m] = function() return nop end
end
package.preload["tr"] = function() return setmetatable({ word = function(s) return s end }, { __index = function() return function(s) return s end end }) end
package.preload["language"] = function() return { english = function() return true end } end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
STOCK = { SciencePoints = 40, Dilithium = 42, Tritanium = 168 }
function have(id) return STOCK[id] end
"""

COSTS = [["cycles", "Cycle", 8], ["research points", "SciencePoints", 100],
         ["dilithium", "Dilithium", 8], ["tritanium", "Tritanium", 25]]


@unittest.skipIf(lupa is None, "lupa not installed")
class TechtreeShortageTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('techtree'))")

    def costs(self):
        return self.lua.table_from([self.lua.table_from({"word": w, "id": i, "amount": n}) for w, i, n in COSTS])

    def test_short_research_points_are_named(self):
        said = self.M.shortage_text(self.costs(), self.lua.globals().have)
        self.assertEqual(said, "Missing resources: research points, 40 of 100")

    # Negative twins.
    def test_nothing_short_says_nothing(self):
        self.lua.execute("STOCK.SciencePoints = 500")
        self.assertIsNone(self.M.shortage_text(self.costs(), self.lua.globals().have))

    def test_cycles_are_not_a_resource(self):
        self.lua.execute("STOCK.SciencePoints = 500; STOCK.Cycle = 0")
        self.assertIsNone(self.M.shortage_text(self.costs(), self.lua.globals().have))

    def test_unknown_stock_says_nothing(self):
        self.lua.execute("STOCK = {}")
        self.assertIsNone(self.M.shortage_text(self.costs(), self.lua.globals().have))


if __name__ == "__main__":
    unittest.main()
