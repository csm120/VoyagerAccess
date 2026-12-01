"""text.lua's prep(): a line break after a closing bracket ends a sentence.

Casey's play, 2026-12-01: O read "Increase COMBAT POWER (95 of 110) Find a
way to repair the warp core." with no pause, the two goals one line apart in
the game's text. The line-break rules covered a number, a lowercase word and
capitals, not ")". Runs the real text.lua under lupa.
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

TEXT_LUA = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts" / "text.lua"


@unittest.skipIf(lupa is None, "lupa not installed")
class BracketBreakTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        cls.lua.execute('package.preload["tr"] = function() return { word = function(w) return w end } end')
        cls.M = cls.lua.execute(TEXT_LUA.read_text(encoding="utf-8"))

    def test_bracket_then_new_sentence(self):
        self.assertEqual(self.M.prep("Increase COMBAT POWER (95/110)\nFind a way to repair the warp core."),
                         "Increase COMBAT POWER (95/110). Find a way to repair the warp core.")
        self.assertEqual(self.M.prep("Gain +5 MORALE (0/15)\r\nThe Kazon wait."),
                         "Gain +5 MORALE (0/15). The Kazon wait.")

    # GPT review, 2026-12-01: "I" alone and an accented capital.
    def test_i_and_accented_capital(self):
        self.assertEqual(self.M.prep("Repairs (1/3)\nI need more."), "Repairs (1/3). I need more.")
        self.assertEqual(self.M.prep("Puissance (95/110)\nÉvitez le combat."), "Puissance (95/110). Évitez le combat.")

    # Fable re-review, 2026-12-01: Russian and Polish ship too.
    def test_cyrillic_and_polish_capital(self):
        self.assertEqual(self.M.prep("Мощь (95/110)\nНайдите способ."), "Мощь (95/110). Найдите способ.")
        self.assertEqual(self.M.prep("Moc (1/2)\nŁódź czeka."), "Moc (1/2). Łódź czeka.")

    # Negative twin: a bracket mid-line, or a wrapped label in capitals, is
    # left alone.
    def test_other_brackets_alone(self):
        self.assertEqual(self.M.prep("Increase COMBAT POWER (95/110) now"), "Increase COMBAT POWER (95/110) now")
        self.assertNotIn(").", self.M.prep("SHIELDS (FRONT)\nGENERATOR"))


if __name__ == "__main__":
    unittest.main()
