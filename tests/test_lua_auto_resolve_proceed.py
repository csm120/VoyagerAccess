"""focus.lua: Enter on Auto Resolve's Proceed says "Resolving combat." at once.

Casey's play, 2026-12-04: Enter on Proceed in the Auto Resolve window was
followed by about 3.5 s of silence while the game worked out the battle,
then the result. He could not tell whether the Enter had worked. On
2026-12-05 he asked for it ("fix both"). GPT and Fable reviews, 2026-12-05:
focus stays on this Proceed while the result is read, so a second Enter
said it over the result; now once per press (until focus moves) and never
with the result up. Runs the real focus.lua under lupa (auto_resolve_line,
the decision activate() uses before its click; activate's call is checked
by hearing it in the VM).
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

AR = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_1.WBP_SpaceCombat_C_1.WidgetTree_1.AutoResolveWidget.WidgetTree_2."

COMBAT = r"""
result_up = false
package.preload["combat"] = function()
    return setmetatable({ result_up = function() return result_up end },
        { __index = function() return function() end end })
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class AutoResolveProceedTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(COMBAT)
        self.M = self.lua.execute("return (require('focus'))")
        self.button = self.lua.eval("function(on) return { IsValid = function() return true end, GetIsEnabled = function() return on end } end")
        self.note_move = self.lua.execute("""
            local M = ...
            local seen, found = {}, nil
            local function scan(f)
                if seen[f] or found then return end
                seen[f] = true
                for i = 1, 255 do
                    local n, v = debug.getupvalue(f, i)
                    if n == nil then break end
                    if n == "note_move" and type(v) == "function" then found = v return end
                    if type(v) == "function" then scan(v) end
                end
            end
            for _, f in pairs(M) do if type(f) == "function" then scan(f) end end
            return found
        """, self.M)

    def line(self, path, enabled=True):
        return self.M.auto_resolve_line(path, self.button(enabled))

    def test_proceed_says_resolving(self):
        self.assertEqual(self.line(AR + "ProceedBUtton"), "Resolving combat.")

    def test_live_name_says_resolving(self):
        # VM, 2026-12-05: the live widget is ProceedButton (the dump's
        # ProceedBUtton; names match without case in Unreal), and nothing
        # was said.
        self.assertEqual(self.line(AR + "ProceedButton"), "Resolving combat.")

    def test_said_again_after_focus_moved(self):
        self.line(AR + "ProceedBUtton")
        self.note_move(AR + "ProceedBUtton", AR + "Manual", True)
        self.assertEqual(self.line(AR + "ProceedBUtton"), "Resolving combat.")

    # Negative twins.
    def test_second_enter_says_nothing(self):
        self.line(AR + "ProceedBUtton")
        self.assertIsNone(self.line(AR + "ProceedBUtton"))

    def test_result_up_says_nothing(self):
        self.lua.execute("result_up = true")
        self.assertIsNone(self.line(AR + "ProceedBUtton"))

    def test_disabled_proceed_says_nothing(self):
        self.assertIsNone(self.line(AR + "ProceedBUtton", enabled=False))

    def test_manual_combat_says_nothing(self):
        self.assertIsNone(self.line(AR + "Manual"))

    def test_battle_result_proceed_says_nothing(self):
        self.assertIsNone(self.line(
            "/Engine/Transient.x.WBP_SpaceCombat_C_1.WidgetTree_1.CombatResultView.WidgetTree_3.ProceedButton"))


if __name__ == "__main__":
    unittest.main()
