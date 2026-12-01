"""speech.lua: Wolf 359 is said digit by digit, as the crew says it.

Casey's play, 2026-12-01: "Riley Frazier: At Wolf 359." was read as
"three hundred fifty-nine". The same rule as Species 116 (memory:
designations digit by digit). English, German, Spanish, French and Polish
write "Wolf 359"; Japanese, Russian and Chinese spell Wolf in their own
script and are not covered. Runs the real speech.lua under lupa.
"""
import unittest

from tests.test_lua_speech_lvl import LvlTests, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class Wolf359Tests(unittest.TestCase):
    said = LvlTests.said

    def test_wolf_359_digit_by_digit(self):
        out = self.said("Riley Frazier: At Wolf 359. I was a Science Officer aboard a Starfleet ship...")
        self.assertIn("Wolf 3 5 9.", out)
        self.assertIn("Bei Wolf 3 5 9", self.said("Bei Wolf 359 war ich"))

    # GPT review, 2026-12-01: the game's Russian, Japanese and Chinese lines.
    def test_other_scripts(self):
        self.assertIn("Волке 3 5 9", self.said("Я был на Волке 359."))
        self.assertIn("ウルフ3 5 9", self.said("ウルフ359で"))
        self.assertIn("沃尔夫3 5 9", self.said("在沃尔夫359"))

    # Negative twins: other numbers and other words stay numbers.
    def test_other_numbers_stay(self):
        self.assertIn("Wolf 360", self.said("Wolf 360"))
        self.assertIn("Wolfgang 359", self.said("Wolfgang 359"))
        self.assertIn("MORALE -400", self.said("MORALE -400"))
        self.assertIn("Wolf Run", self.said("Wolf Run"))


if __name__ == "__main__":
    unittest.main()
