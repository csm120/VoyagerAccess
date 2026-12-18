"""awaymission.lua: "Prepare for combat" is said once per battle setup.

Casey's play, 2026-12-17: the setup's lookups can fail for a while during
a load. GPT review: one missed lookup reset the mark and the reading came
twice; fixed by keeping the mark 3 s. GPT re-review: 3.5 s of failed
lookups still said it twice. A setup comes once per battle, minutes apart,
so the mark is kept longer. Runs the real awaymission.lua under lupa with
combat_loadout and the reading stubbed.
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

FLOW = r"""
said = {}
T = 100
os.clock = function() return T end
package.preload["speech"] = function() return setmetatable({
    say_long = function(t) said[#said + 1] = t end, say = function() end },
    { __index = function() return function() end end }) end
package.preload["focus"] = function() return setmetatable({ current_label = function() return nil end },
    { __index = function() return function() end end }) end
package.preload["dialogue"] = function() return setmetatable({}, { __index = function() return function() end end }) end
loadout = { GetFullName = function() return "X /Engine/Transient.Game.WBP_SpaceCombat_C_1.HeroLoadout" end,
    IsValid = function() return true end }
up = true
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class PrepSaidOnceTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(FLOW)
        self.lua.execute("print = function() end")
        self.M = self.lua.execute("return (require('awaymission'))")
        self.lua.execute(
            "local M = ... M.combat_loadout = function() if up then return loadout end return nil end "
            "M.combat_prep_text = function() return 'Prepare for combat.' end", self.M)
        self.g = self.lua.globals()

    def poll(self, t, up):
        self.lua.execute(f"T = {t}; up = {'true' if up else 'false'}")
        self.M.combat_prep_poll()

    def test_lookups_failing_for_several_seconds_say_it_once(self):
        self.poll(100, True)
        for i in range(1, 9):              # 4 s of failed lookups, every 0.5 s
            self.poll(100 + i * 0.5, False)
        self.poll(104.5, True)
        self.assertEqual(list(self.g.said.values()), ["Prepare for combat."])

    def test_next_battles_setup_is_said_again(self):
        # Negative twin: a setup gone for good is said again the next battle.
        self.poll(100, True)
        for i in range(1, 41):             # 20 s with no setup: the battle
            self.poll(100 + i * 0.5, False)
        self.poll(200, True)
        self.assertEqual(list(self.g.said.values()), ["Prepare for combat.", "Prepare for combat."])


if __name__ == "__main__":
    unittest.main()
