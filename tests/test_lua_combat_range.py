"""combat.lua: how far the target is, against Voyager's full phaser range.

Casey's battle of 2026-12-17: "Out of Range" again and again, the target
(Hazari Ship Beta) 3,882 away fighting the Maquis raider, Voyager's phasers
at full strength only within 2,000 (GetPhaserKeyDistances), and nothing said
how far. A sighted player sees the distance; Casey chose the distance on Tab
and after "Out of Range", and no auto-targeting. Runs the real combat.lua
under lupa with the stubs of test_lua_combat_pause.
"""
import unittest

from tests.test_lua_combat_pause import SCRIPTS, STUBS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class CombatRangeTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('combat'))")

    def test_beyond_full_strength(self):
        self.assertEqual(self.M.range_words(3882, 2000), "3900 away, phasers weakened past 2000")

    def test_within_full_strength(self):
        # Negative twin: the same call inside the range says so.
        self.assertEqual(self.M.range_words(1450, 2000), "1500 away, phasers full strength")

    def test_close_rounds_to_fifty(self):
        self.assertEqual(self.M.range_words(30, 2000), "50 away, phasers full strength")

    def test_no_range_known_says_distance_only(self):
        self.assertEqual(self.M.range_words(3882, None), "3900 away")

    def test_no_distance_says_nothing(self):
        self.assertIsNone(self.M.range_words(None, 2000))

    # GPT review: at 2,025 it said "2000 away, phasers weakened past 2000".
    def test_just_past_full_never_says_the_threshold(self):
        self.assertEqual(self.M.range_words(2025, 2000), "2030 away, phasers weakened past 2000")
        self.assertEqual(self.M.range_words(2001, 2000), "2010 away, phasers weakened past 2000")

    def test_just_inside_full_never_says_past_it(self):
        self.assertEqual(self.M.range_words(1990, 2000), "2000 away, phasers full strength")
        self.assertEqual(self.M.range_words(1960, 2000), "2000 away, phasers full strength")
        self.assertEqual(self.M.range_words(1999, 2000), "2000 away, phasers full strength")

    # Opus review: after "Out of Range" "phasers full strength" would
    # contradict the toast, which may be about a torpedo or an ability.
    def test_out_of_range_note_leaves_full_strength_out(self):
        self.assertEqual(self.M.range_words(1450, 2000, True), "1500 away")
        self.assertEqual(self.M.range_words(3882, 2000, True), "3900 away, phasers weakened past 2000")


if __name__ == "__main__":
    unittest.main()
