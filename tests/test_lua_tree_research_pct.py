"""The tech tree's opening line (R) says the research percentage.

Casey, 2026-12-01: R in the tech tree said "Researching Improved Phaser
Fire Rate." with no percentage, while the N list says it. The figure comes
from the navigation bar's Research button, and research_progress required
every ancestor shown (screen.shown); with the tree over the bar that is
false. research_progress(btn, true) judges each bar up to the button
(screen.shown with the button as its stop), so active and paused are still
told apart; the bar's own visibility alone said "in progress, -100%" with
nothing researching (VM, 2026-12-01). Runs the real view.lua under
lupa; that the bar's ancestors are what hides it is the working theory,
checked by hearing R in the game.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa
from tests.test_lua_nav_research_progress import STUBS

HIDDEN = STUBS.replace(
    'package.preload["screen"] = function() return { shown = function(w) return w.visible end } end',
    # Hidden above the Research button (the tree covers the bar); with a
    # stop at the button, a widget's own state inside it decides.
    'package.preload["screen"] = function() return { shown = function(w, stop) return stop ~= nil and w.visible end } end'
)


@unittest.skipIf(lupa is None, "lupa not installed")
class TreeResearchPctTests(unittest.TestCase):
    def setUp(self):
        assert "stop ~= nil and w.visible" in HIDDEN
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(HIDDEN)
        self.M = self.lua.execute("return (require('view'))")

    def words(self, spec, own):
        t = self.lua.table_from(spec)
        return self.M.research_progress(self.lua.globals().button(t), own)

    def test_bar_behind_the_tree_still_gives_the_percent(self):
        self.assertEqual(self.words({"Border_inProgress": 0, "ResearchBar_active": 0.404}, True),
                         "in progress, 40%")
        self.assertEqual(self.words({"Border_paused": 0, "ResearchBar_paused": 0.25}, True), "paused, 25%")

    # Negative twins: the N list's own reading still asks for the bar on
    # screen, and a hidden border is still nothing.
    def test_n_list_reading_unchanged(self):
        self.assertIsNone(self.words({"Border_inProgress": 0, "ResearchBar_active": 0.4}, None))

    # VM, 2026-12-01: with nothing researching the active bar read -1, said
    # "in progress, -100%". A figure outside 0 to 100 is no figure.
    def test_idle_bar_value_is_not_said(self):
        self.assertIsNone(self.words({"Border_inProgress": 0, "ResearchBar_active": -1}, True))
        # GPT review, 2026-12-01: NaN passed the range check ("nan%").
        self.assertIsNone(self.words({"Border_inProgress": 0, "ResearchBar_active": float("nan")}, True))

    def test_hidden_border_still_nothing(self):
        self.assertIsNone(self.words({"ResearchBar_active": 0.5}, True))


if __name__ == "__main__":
    unittest.main()
