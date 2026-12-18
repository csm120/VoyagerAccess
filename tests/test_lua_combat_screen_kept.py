"""combat.lua: a battle screen is not forgotten on one failed lookup.

Casey's battle of 2026-12-17: the combat screen was made at 10:55:55 under a
loading screen ("combat: screen made ..."), then the mod's list of combat
screens was empty while the screen was alive and shown (a live probe found it
by StaticFindObject at 10:58). With the list empty, "Prepare for combat" was
never read and focus.lua held every slot line waiting for it: the battle setup
said nothing. One miss dropped the screen for good; it is now dropped only
after it has been missing for a while.
Runs the real combat.lua under lupa with the stubs of test_lua_combat_pause.
"""
import unittest

from tests.test_lua_combat_pause import SCRIPTS, STUBS, lupa

EXTRA = r"""
made_cb = nil
package.loaded["popups"] = nil
package.preload["popups"] = function()
    return { on_widget = function(cls, fn) if cls == "WBP_CombatMainWidget_C" then made_cb = fn end end,
             open_of = function() return false end }
end
function LoopInGameThreadWithDelay() end
function FindAllOf() return {} end
P = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2.WBP_CombatMainWidget_C_3"
findable = true
function WIDGET:GetFullName() return "WBP_CombatMainWidget_C " .. P end
function StaticFindObject(p)
    if p == P and findable then return WIDGET end
    return nil
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class CombatScreenKeptTests(unittest.TestCase):
    def load(self):
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute(STUBS)
        lua.execute(EXTRA)
        M = lua.execute("return (require('combat'))")
        M.install()
        g = lua.globals()
        self.assertIsNotNone(g.made_cb, "combat.lua no longer asks to hear of new combat screens")
        g.made_cb(g.P)
        return lua, M

    def count(self, M):
        return len(list(M.screens().values()))

    def test_one_failed_lookup_keeps_the_screen(self):
        lua, M = self.load()
        g = lua.globals()
        self.assertEqual(self.count(M), 1)
        g.findable = False      # a moment under the loading screen
        g.T = 1
        self.assertEqual(self.count(M), 0)
        g.findable = True
        g.T = 2
        self.assertEqual(self.count(M), 1, "the screen was forgotten after one failed lookup")
        self.assertTrue(M.screen_up())

    def test_a_screen_gone_for_good_is_dropped(self):
        # Negative twin: a screen missing far longer than a load is forgotten,
        # and does not come back on its own.
        lua, M = self.load()
        g = lua.globals()
        g.findable = False
        g.T = 1
        M.screens()
        g.T = 120
        M.screens()
        g.findable = True
        g.T = 121
        self.assertEqual(self.count(M), 0)


if __name__ == "__main__":
    unittest.main()
