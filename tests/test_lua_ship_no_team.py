"""ship.lua: "Hold E: Repair" says when no work team is free.

Casey's play, 2026-12-01: after leaving the Shift+J list, E sometimes did
nothing. In the VM (Q Trial, after a Kazon battle) E on Emergency Quarters
said "Hold E: Repair, 4 Duranium", the pointer was on the room, and no repair
started; its room window said "Not possible: no available work team", and
STVHeroManager:GetUnassignedWorkTeamsAmount() was 0 of 2. The hover panel
shows only "REPAIR 4"; the top bar shows the teams as 000/002. Runs the real
ship.lua under lupa (no_team_note, the decision only).
"""
import unittest

from tests.test_lua_ship_needs_work import STUBS, SCRIPTS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class NoTeamTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('ship'))")

    def test_repair_with_no_free_team(self):
        self.assertEqual(self.M.no_team_note("IA_SideView_RepairRoom", 0), ". No available work team")

    # Negative twins: a free team, another action, or an unknown count.
    def test_free_team_or_other_action_says_nothing(self):
        self.assertEqual(self.M.no_team_note("IA_SideView_RepairRoom", 1), "")
        self.assertEqual(self.M.no_team_note("IA_SideView_ExecuteRoomSpecific", 0), "")
        self.assertEqual(self.M.no_team_note("IA_SideView_RepairRoom", None), "")


if __name__ == "__main__":
    unittest.main()
