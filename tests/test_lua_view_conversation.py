"""V during a conversation does not claim a view it cannot reach.

VM, 2026-12-03: V pressed as an arrival conversation opened said "Ship
view" while the game kept the System map (a conversation is not one of the
windows virtual_window_open knows). Runs the real view.lua under lupa.
"""
import unittest

from tests.test_lua_nav_already import STUBS, SCRIPTS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class ViewConversationTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS.replace("local bar =", "bar ="))
        self.M = self.lua.execute("return (require('view'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)

    def said(self):
        return list(self.g.said.values())

    def test_v_in_a_conversation(self):
        for ctx in ("dialogue", "cutscene", "story"):
            self.g.said = self.lua.table_from([])
            self.g.ctx = ctx
            self.M.toggle()
            self.assertEqual(self.said(), ["Cannot switch view here"], ctx)
        self.assertEqual(self.g.clicked, 0)

    def test_v_over_a_mission_conversation(self):
        # VM, 2026-12-03: the conversation that starts a mission
        # (WBP_MultipleChoiceWidget) is "menu" to help.context, not "dialogue".
        self.g.ctx = "menu"
        self.g.windows = self.lua.table_from(["/Engine/Transient.X:WBP_MultipleChoiceWidget_C_2147473006"])
        self.M.toggle()
        self.assertEqual(self.said(), ["Close the window first"])
        self.assertEqual(self.g.clicked, 0)

    def test_v_with_a_focused_game_button_still_switches(self):
        # Fable review, 2026-12-03: "menu" is also any focused game button
        # (the build ring, the map's action list), where V worked.
        self.g.ctx = "menu"
        self.M.toggle()
        self.assertEqual(self.g.clicked, 1)

    def test_v_on_the_map_still_switches(self):
        # Negative twin: on the System map V clicks and says the view at once.
        self.g.ctx = "system"
        self.M.toggle()
        self.assertEqual(self.g.clicked, 1)
        self.assertEqual(self.said(), ["Ship view"])


if __name__ == "__main__":
    unittest.main()
