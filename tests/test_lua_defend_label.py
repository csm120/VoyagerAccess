"""focus.lua label_for: a Defend segment's label has Voyager's shield.

Casey, 2026-12-01: the Defensive Actions page said "Defend Bow, 1 of 5"
with no shield. The first fix went into the ring reader (radial_focus),
which battle wheels never reach; GPT and Fable reviews found the wheel is
read through the window button list (label_for, then say_virtual). Runs
the real focus.lua under lupa with a stub combat module; the suffix itself
is tested in test_lua_defend_shield.py.
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

COMBAT = r"""
package.preload["combat"] = function()
    return setmetatable({
        player_view = function() return "view" end,
        defense_suffix = function(b, view)
            if view == "view" and b:GetClass():GetFName():ToString() == "WBP_RadialButtonCombatDefense_C" then
                return ", shield 49%"
            end
            return ""
        end,
    }, { __index = function() return function() end end })
end
local function name(s) return { ToString = function() return s end } end
function button(cls, command)
    return {
        IsValid = function() return true end,
        GetClass = function() return { GetFName = function() return name(cls) end } end,
        GetFullName = function() return cls .. " /Engine/Transient.x" end,
        Command = { IsValid = function() return true end, CommandName = name(command),
                    GetFName = function() return name("DA_Command_x") end },
    }
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class DefendLabelTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(COMBAT)
        M = self.lua.execute("return (require('focus'))")
        self.label_for = self.lua.execute("""
            local M = ...
            local seen, found = {}, nil
            local function scan(f)
                if seen[f] or found then return end
                seen[f] = true
                for i = 1, 255 do
                    local n, v = debug.getupvalue(f, i)
                    if n == nil then break end
                    if n == "label_for" and type(v) == "function" then found = v return end
                    if type(v) == "function" then scan(v) end
                end
            end
            for _, f in pairs(M) do if type(f) == "function" then scan(f) end end
            return found
        """, M)
        self.assertIsNotNone(self.label_for)

    def label(self, cls, command):
        b = self.lua.globals().button(cls, command)
        return self.label_for(b, "/Engine/Transient.x.WBP_RadialMenu_C_1.WidgetTree_1.Seg")

    def test_defend_segment_says_the_shield(self):
        out = self.label("WBP_RadialButtonCombatDefense_C", "Defend Bow")
        self.assertIn("shield 49%", out or "")

    # Fable re-review, 2026-12-01: the game's own label ("Defend Bow", as
    # heard) goes through the insertion, not the empty-label fallback.
    def test_real_label_gets_the_suffix_before_its_place(self):
        b = self.lua.globals().button("WBP_RadialButtonCombatDefense_C", "Defend Bow")
        add = self.lua.eval("require('focus').with_defend_shield")
        self.assertEqual(add("Defend Bow", b), "Defend Bow, shield 49%")
        self.assertEqual(add("Defend Bow. Locked", b), "Defend Bow, shield 49%. Locked")
        self.assertEqual(add("Defend Bow, shield 49%", b), "Defend Bow, shield 49%")
        h = self.lua.globals().button("WBP_RadialButtonCombatHelm_C", "Defensive Actions")
        self.assertEqual(add("Defensive Actions", h), "Defensive Actions")

    # Negative twin: another wheel segment gets nothing.
    def test_other_segment_has_no_shield(self):
        out = self.label("WBP_RadialButtonCombatHelm_C", "Defensive Actions")
        self.assertNotIn("shield", out or "")


if __name__ == "__main__":
    unittest.main()
