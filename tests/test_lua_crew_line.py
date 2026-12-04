"""rooms.lua: a quarters room opens on a short inhabitants line.

Casey's play, 2026-12-01: Emergency Quarters opened on "Inhabitants 12 of
12: T'Pel Vorin, Workshop; Samantha Collins, Stellar Cartography; ..." with
all twelve read before anything else in the room (play_watch flagged it as a
long line). He chose a short opening; R and switching to the Crew Info tab
still read every name, condition and workplace. Runs the real rooms.lua under
lupa (crew_line, the wording only).
"""
import unittest

from tests.test_lua_shuttle_building import SCRIPTS, STUBS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class CrewLineTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        # hints.text gives its text while the hint is fresh.
        self.lua.execute('package.preload["hints"] = function() return { text = function(k, t) return t end } end')
        self.M = self.lua.execute("return (require('rooms'))")
        self.rows = self.lua.table_from([
            self.lua.table_from({"name": "Jelan K'Var", "cond": "injured"}),
            self.lua.table_from({"name": "Jacob Baker", "work": "Science Laboratory"}),
            self.lua.table_from({"name": "Ava Johnson", "cond": "injured", "work": "Workshop"}),
            self.lua.table_from({"name": "T'Pel Vorin", "cond": "sick"}),
        ])

    def test_full_reads_everyone(self):
        self.assertEqual(self.M.crew_line("12/12", self.rows, True),
                         "Inhabitants 12 of 12: Jelan K'Var, injured; Jacob Baker, Science Laboratory; "
                         "Ava Johnson, injured, Workshop; T'Pel Vorin, sick.")

    def test_short_counts_conditions_and_no_names(self):
        t = self.M.crew_line("12/12", self.rows, False)
        self.assertEqual(t, "Inhabitants 12 of 12: 2 injured, 1 sick. R reads their names.")
        self.assertNotIn("Jelan", t)

    def test_short_with_no_condition(self):
        rows = self.lua.table_from([self.lua.table_from({"name": "Jacob Baker", "work": "Workshop"})])
        self.assertEqual(self.M.crew_line("1/12", rows, False),
                         "Inhabitants 1 of 12. R reads their names.")

    def test_empty_room(self):
        self.assertEqual(self.M.crew_line("0/12", self.lua.table_from([]), False), "Inhabitants 0 of 12.")
        self.assertEqual(self.M.crew_line("", self.lua.table_from([]), True), "Inhabitants.")


if __name__ == "__main__":
    unittest.main()
