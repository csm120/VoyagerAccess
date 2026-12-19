"""quest.lua: an exit goal in Q Trials says how to leave the sector.

Casey, 2026-12-18: "Leave the sector via the designated exit" and no exit on
either map; the way out is the Leave Sector window on L, and he asked for a
hint since it is not obvious. GPT review, 2026-12-18: the first version
followed the words "New mission", so the goal arriving as a changed
objective of Krowtonan Guard got no hint, and an unrelated new mission used
one up. Now the hint follows the game's own exit goals (Sandbox.locres
KrowtonanTurnBackText, Generic_Quest_FlyToSectorExit_POI,
Generic_Quest_TriggerSectorExit_UI, in every language), while the bar shows
Leave sector, the first two times. Runs the real quest.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "text", "tr", "ship" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
leave_shown = true
package.preload["view"] = function() return { leave_sector_shown = function() return leave_shown end } end
hint_uses = 0
package.preload["hints"] = function()
    return { text = function(_, t) hint_uses = hint_uses + 1; if hint_uses <= 2 then return t end return "" end }
end
function RegisterHook() return 1, 2 end
function StaticFindObject() return nil end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""

CHANGED = ("Changed: Krowtonan Guard: Leave the sector via the designated exit to escape the "
           "Krowtonan attacks.")
HINT = " L opens Leave Sector, the list of exits from this sector."


@unittest.skipIf(lupa is None, "lupa not installed")
class LeaveSectorHintTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('quest'))")
        self.g = self.lua.globals()

    def test_changed_objective_with_the_exit_goal(self):
        self.assertEqual(self.M.with_leave_hint(CHANGED), CHANGED + HINT)

    def test_unrelated_new_mission_gets_no_hint(self):
        line = "New mission: Scientific Survey: Acquire at least 169 SCIENCE POINTS."
        self.assertEqual(self.M.with_leave_hint(line), line)
        self.assertEqual(self.g.hint_uses, 0)

    def test_every_language(self):
        lines = [
            "Objective: Fliege zu den angegebenen Koordinaten des Sektorausgangs.",
            "Objective: Abandona el sector por la salida designada para escapar de los ataques krowtonanos.",
            "Objective: Quitter le secteur.",
            "Objective: 指定された星域の出口座標へ向かう",
            "Objective: Opuść sektor wyznaczonym wyjściem, aby uniknąć ataków Krowtonan.",
            "Objective: Покинуть сектор через указанный выход, чтобы избежать атак кроутонцев",
            "Objective: 继续前往指定的星区出口坐标。",
            "Objective: Proceed to the designated sector exit coordinates.",
        ]
        for line in lines:
            self.g.hint_uses = 0
            self.assertEqual(self.M.with_leave_hint(line), line + HINT, line)

    def test_bridge_prompt_goals_get_no_hint(self):
        # Opus re-review, 2026-12-18: the short goal matched inside the goals
        # that leave by a prompt on the Bridge (Sandbox.locres
        # QuestTracker_LeaveSector_ShipActivated, CollectiveRecoil_..._LeaveSector).
        for line in ("Objective: Engage transwarp drive via the prompt on the Bridge to leave the sector.",
                     "Objective: Leave the sector via the prompt on the Bridge.",
                     "Changed: Collective Recoil: Engage transwarp drive via the prompt on the Bridge to leave the sector. Store DEUTERIUM (5 of 900)."):
            self.assertEqual(self.M.with_leave_hint(line), line, line)
        self.assertEqual(self.g.hint_uses, 0)

    def test_short_goal_as_a_whole_goal(self):
        for line in ("Objective: Trial: Leave the Sector.", "Changed: Trial: Leave the Sector. Store DEUTERIUM (5 of 900).",
                     "Objective: 星域を離れる", "Objective: Trial: Den Sektor verlassen."):
            self.g.hint_uses = 0
            self.assertEqual(self.M.with_leave_hint(line), line + HINT, line)

    def test_a_finished_exit_goal_gets_no_hint(self):
        # GPT re-review, 2026-12-18: "Done: Leave the Sector" with a new
        # goal after it got the hint. Only the goals added or changed count.
        old = self.lua.table_from([self.lua.table_from({"name": "Trial", "goals": self.lua.table_from(["Leave the Sector."])})])
        new = self.lua.table_from([self.lua.table_from({"name": "Trial", "goals": self.lua.table_from(["Accept COMMS request."])})])
        text = self.M.changes(old, new)
        self.assertIn("Leave the Sector", text)
        self.assertEqual(self.M.with_leave_hint(text, self.M.fresh_goals), text)
        self.assertEqual(self.g.hint_uses, 0)

    def test_an_added_exit_goal_from_the_change_reader(self):
        # Negative twin: the same goal added gets the hint.
        old = self.lua.table_from([self.lua.table_from({"name": "Trial", "goals": self.lua.table_from(["Accept COMMS request."])})])
        new = self.lua.table_from([self.lua.table_from({"name": "Trial", "goals": self.lua.table_from(["Accept COMMS request.", "Leave the Sector."])})])
        text = self.M.changes(old, new)
        self.assertEqual(self.M.with_leave_hint(text, self.M.fresh_goals), text + HINT)

    def test_short_goal_inside_a_longer_goal(self):
        # GPT third review, 2026-12-18: one goal "Leave the Sector. Wait for
        # a COMMS request." got the hint; a short goal must be the whole goal.
        goals = self.lua.table_from(["Leave the Sector. Wait for a COMMS request."])
        line = "Objective: Trial: Leave the Sector. Wait for a COMMS request."
        self.assertEqual(self.M.with_leave_hint(line, goals), line)
        self.assertEqual(self.M.with_leave_hint(line, self.lua.table_from(["Leave the Sector."])), line + HINT)

    def test_every_short_goal_as_one_goal(self):
        # Opus fourth review, 2026-12-18: the trim's byte class cut the last
        # byte of Russian "сектор" (р is D1 80), so it never matched.
        for g in ("Leave the Sector.", "Den Sektor verlassen.", "Abandonar el sector.", "Quitter le secteur.",
                  "星域を離れる", "星域を離れる。", "Opuść sektor.", "Покинуть сектор.", "Покинуть сектор", "离开星区。"):
            self.g.hint_uses = 0
            self.assertEqual(self.M.with_leave_hint("x", self.lua.table_from([g])), "x" + HINT, g)

    def test_goals_of_missions(self):
        missions = self.lua.table_from([
            self.lua.table_from({"name": "A", "goals": self.lua.table_from(["Store DEUTERIUM (5 of 900)"])}),
            self.lua.table_from({"name": "B", "goals": self.lua.table_from(["Leave the Sector"])})])
        self.assertEqual(list(self.M.goals_of(missions).values()), ["Store DEUTERIUM (5 of 900)", "Leave the Sector"])

    def test_hint_only_the_first_two_times(self):
        self.M.with_leave_hint(CHANGED)
        self.M.with_leave_hint(CHANGED)
        self.assertEqual(self.M.with_leave_hint(CHANGED), CHANGED)

    def test_no_hint_without_the_leave_sector_button(self):
        # Negative twin: the campaign has no Leave sector button.
        self.g.leave_shown = False
        self.assertEqual(self.M.with_leave_hint(CHANGED), CHANGED)
        self.assertEqual(self.g.hint_uses, 0)


if __name__ == "__main__":
    unittest.main()
