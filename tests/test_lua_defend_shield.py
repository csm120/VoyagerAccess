"""Defend Bow, Starboard, Aft and Port say Voyager's shield on that side.

Casey, 2026-12-01: "in defensive mode I get no indication of shields like
when I do for offensive". The attack wheel says the enemy's shield on each
system's side (0.4.12); the Defensive Actions page (WBP_RadialButtonCombat
Defense, which has a Section Location like the attack buttons, header dump
2026-10-28) said only "Defend Bow, 1 of 5". A sighted player sees Voyager's
shield bars beside it. Runs the real combat.lua under lupa with a stubbed
button and PlayerView; the live widgets are checked by hearing.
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
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "ship", "hints", "focus", "help", "view", "dialogue", "tr" }) do
    package.preload[m] = function() return nop end
end
package.preload["text"] = function() return { prep = function(s) return s end } end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end

local function obj(t) t.IsValid = function() return true end return t end
function make_button(cls, loc)
    return obj({ ["Section Location"] = loc,
        GetClass = function() return { GetFName = function() return { ToString = function() return cls end } end } end })
end
function make_view(sides)
    local v = {}
    for side, s in pairs(sides) do
        v["Shield_" .. side] = obj({ shieldValue = s[2],
            TXT_SHIELD = obj({ GetText = function() return { ToString = function() return s[1] end } end }) })
    end
    return v
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class DefendShieldTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('combat'))")
        self.view = self.lua.execute(
            'return make_view({ Front = { "27", 0.4925 }, Right = { "0", 0.0 }, Back = { "55", 1.0 }, Left = { "40", 0.73 } })')

    def defend(self, loc):
        b = self.lua.globals().make_button("WBP_RadialButtonCombatDefense_C", loc)
        return self.M.defense_suffix(b, self.view)

    def test_each_side_says_voyagers_shield(self):
        self.assertEqual(self.defend(0), ", shield 49%")
        self.assertEqual(self.defend(1), ", shield down")
        self.assertEqual(self.defend(2), ", shield 100%")
        self.assertEqual(self.defend(3), ", shield 73%")

    # Negative twins: other buttons and a missing panel add nothing.
    def test_other_buttons_add_nothing(self):
        for cls in ("WBP_RadialButtonCombatOffensive_C", "WBP_RadialButtonCombatHelm_C", "WBP_RadialButton_C"):
            b = self.lua.globals().make_button(cls, 0)
            self.assertEqual(self.M.defense_suffix(b, self.view), "")

    def test_middle_or_no_panel_adds_nothing(self):
        self.assertEqual(self.defend(4), "")
        b = self.lua.globals().make_button("WBP_RadialButtonCombatDefense_C", 0)
        self.assertEqual(self.M.defense_suffix(b, None), "")


if __name__ == "__main__":
    unittest.main()
