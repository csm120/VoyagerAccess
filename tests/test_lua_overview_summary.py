"""An Overview tab opens on its figures, not the whole tab.

Casey's play, 2026-11-29: the Warp Core tab was 745 characters when it
opened (the game's fixed explanation inside), Morale about 1,300 with its
threshold rules, Combat a row for every room type. Every line stays in the
Up and Down list. Runs the real popups.lua under lupa (the rule only).
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
package.preload["speech"] = function() return { say = function() end } end
package.preload["screen"] = function() return { shown = function() return true end } end
package.preload["crumb"] = function() return setmetatable({}, { __index = function() return function() end end }) end
package.preload["hints"] = function() return { text = function(k, t) return t end } end
function FindAllOf() return {} end
function StaticFindObject() return nil end
function RegisterHook() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay(_, fn) fn() end
function LoopAsync() end
"""

WARP = [
    "Overview, Warp Core tab",
    "The warp core uses 36 deuterium per cycle",
    "It produces 180 energy",
    "Warp Core Statistics",
    "Available Energy 171 of 180",
    "Deuterium Stock 992 of 2000",
    "27 Cycles before forced gray mode",
    "Warp Core Info",
    "The warp core is the main energy reactor aboard your ship. It converts deuterium into the needed "
    "energy to power the different rooms. The more rooms you have, the more energy you will need.",
]

MORALE = [
    "Overview, Morale tab",
    "Maximum Morale",
    "32 crew, Without Quarters, max morale -390",
    "Total max morale change -450",
    "Morale Modifiers",
    "Promise broken: Excess Power -2",
    "Total -22 per cycle",
    "Neutral Morale 801 to 3000",
    "Current morale 2677",
]

COMBAT = [
    "Overview, Combat tab",
    "Defense",
    "Metaphasic Shield Room, 0 built, combat power 0",
    "Shield Generator, 1 built, combat power 13",
    "Tech combat power 4",
    "Voyager combat power 77, against average enemy power 60",
]

CREW = ["Overview, Crew tab", "Crew", "Engineering"]

# The real Crew tab (VM, 2026-11-29): it has "Total" lines but no current
# morale, and opened on "Total Crew 124. Total 3." with the rest gone.
CREW_REAL = [
    "Overview, Crew tab",
    "Crew Assignment Overview",
    "Available Crew 63",
    "Assigned Crew 61",
    "Ex-Borg 0",
    "Total Crew 124",
    "Habitation",
    "Emergency Quarters 0",
    "Crew Quarters 7",
    "Quarterless Crew / Ex-Borg",
    "Crew 52",
    "Total 3",
]


@unittest.skipIf(lupa is None, "lupa not installed")
class OverviewSummaryTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('popups'))")

    def summary(self, lines):
        t = self.lua.table_from(lines)
        return list(self.M.overview_summary(t).values())

    def test_warp_core_keeps_figures_and_drops_the_explanation(self):
        s = self.summary(WARP)
        self.assertIn("Available Energy 171 of 180", s)
        self.assertTrue(any(x.startswith("27 Cycles before forced gray mode") for x in s))
        self.assertFalse(any("main energy reactor" in x for x in s))
        self.assertNotIn("Warp Core Statistics", s)
        self.assertTrue(s[-1].endswith("Up and Down read every line"))

    def test_morale_opens_on_its_totals(self):
        s = self.summary(MORALE)
        self.assertEqual(s[0], "Overview, Morale tab")
        self.assertEqual(s[1:3], ["Total max morale change -450", "Total -22 per cycle"])
        self.assertTrue(s[3].startswith("Current morale 2677"))
        self.assertEqual(len(s), 4)

    def test_combat_opens_on_voyager_combat_power(self):
        s = self.summary(COMBAT)
        self.assertEqual(len(s), 2)
        self.assertTrue(s[1].startswith("Voyager combat power 77, against average enemy power 60"))

    def test_combat_opens_on_equinox_combat_power(self):
        # GPT review, 2026-12-18: on the Equinox the line names her, and the
        # summary knew only "Voyager combat power".
        rows = [l.replace("Voyager combat power", "Equinox combat power") for l in COMBAT]
        s = self.summary(rows)
        self.assertEqual(len(s), 2)
        self.assertTrue(s[1].startswith("Equinox combat power 77, against average enemy power 60"))

    def test_crew_tab_is_read_whole(self):
        # It has "Total" lines but is no Morale tab (VM, 2026-11-29), and its
        # zero rows and headings matter (Fable review): read whole.
        self.assertEqual(self.summary(CREW_REAL), CREW_REAL)

    def test_q_trials_tab_is_read_whole(self):
        # Its headings tell the two "Active" counts apart (GPT review).
        q = ["Overview, Q Trials tab", "Q Modifier", "Active 1 of 1", "Q Challenges", "Active 0 of 10"]
        self.assertEqual(self.summary(q), q)

    def test_a_tab_without_figures_is_read_whole(self):
        # Negative twin: nothing is cut where there is no figure to keep.
        self.assertEqual(self.summary(CREW), CREW)


if __name__ == "__main__":
    unittest.main()
