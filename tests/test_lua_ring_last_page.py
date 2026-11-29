"""The battle's order wheel opens on the segment chosen last.

Casey, 2026-11-28: he goes to Offensive Actions nearly every time, three Downs
from where the wheel opens (the game's clockwise order, kept). His choice:
"last page works well". The order is unchanged; only the first focus moves,
and only after Enter chose a segment on that same page. Runs the real
focus.lua under lupa (ring_note and ring_start; that focus_radial and Enter
call them is checked by hearing).
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
local nop = setmetatable({}, { __index = function() return function() end end })
for _, m in ipairs({ "speech", "screen", "crumb", "keys", "popups", "ship", "construction", "text", "hints", "tr" }) do
    package.preload[m] = function() return nop end
end
package.preload["popups"] = function()
    return setmetatable({ SAVE_WARNINGS = {}, ROOM_WARNINGS = {} }, { __index = function() return function() end end })
end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""

HELM = ["INITIATE REPAIRS", "Surrender (Instant!)", "Defensive Actions", "OFFENSIVE ACTIONS", "Flee Combat (Instant!)"]
OFFENSE = ["Weapons", "Warp Core", "Engines", "Weapons", "Shield"]


@unittest.skipIf(lupa is None, "lupa not installed")
class RingLastPageTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")

    def t(self, items):
        return self.lua.table_from(items)

    def test_opens_on_the_segment_chosen_last(self):
        self.M.ring_note(self.t(HELM), 4)
        self.assertEqual(self.M.ring_start(self.t(HELM)), 4)

    # Negative twins.
    def test_first_open_starts_at_the_top(self):
        self.assertEqual(self.M.ring_start(self.t(HELM)), 1)

    def test_another_page_is_not_moved(self):
        self.M.ring_note(self.t(HELM), 4)
        self.assertEqual(self.M.ring_start(self.t(["Repair Weapons", "Repair Shield"])), 1)

    def test_a_name_on_two_segments_is_not_remembered(self):
        # Weapons bow and aft: which one is not known by name.
        self.M.ring_note(self.t(OFFENSE), 4)
        self.assertEqual(self.M.ring_start(self.t(OFFENSE)), 1)

    def test_a_name_on_two_segments_clears_the_old_choice(self):
        # GPT review, 2026-11-28: Engines once, then aft Weapons, reopened on
        # Engines.
        self.M.ring_note(self.t(OFFENSE), 3)
        self.assertEqual(self.M.ring_start(self.t(OFFENSE)), 3)
        self.M.ring_note(self.t(OFFENSE), 4)
        self.assertEqual(self.M.ring_start(self.t(OFFENSE)), 1)

    def test_a_page_whose_segments_moved_finds_it_by_name(self):
        self.M.ring_note(self.t(HELM), 4)
        moved = ["Surrender (Instant!)", "OFFENSIVE ACTIONS", "INITIATE REPAIRS", "Defensive Actions", "Flee Combat (Instant!)"]
        self.assertEqual(self.M.ring_start(self.t(moved)), 2)


    # The battle wheel's segments are the mod's window button list, not game
    # focus (Casey's play, 2026-11-28, 20:16: "window button: INITIATE
    # REPAIRS, 1 of 6" again). Its names come from virtual_ring_labels.
    def test_window_list_names_a_battle_wheel(self):
        self.lua.execute(WHEEL_STUBS)
        win = "/Engine/Transient.X:WBP_RadialMenu_C_5"
        btns = self.lua.table_from([win + ".WidgetTree_1.Seg_1", win + ".WidgetTree_1.Seg_4"])
        labels = self.M.virtual_ring_labels(win, btns)
        self.assertEqual(list(labels.values()), ["INITIATE REPAIRS", "OFFENSIVE ACTIONS"])
        self.M.ring_note(labels, 2)
        self.assertEqual(self.M.ring_start(labels), 2)

    def test_window_list_outside_battle_is_left_alone(self):
        self.lua.execute('package.loaded["combat"] = { screen_up = function() return false end }')
        self.assertIsNone(self.M.virtual_ring_labels("/Engine/Transient.X:WBP_RadialMenu_C_5", self.lua.table_from(["a"])))


WHEEL_STUBS = r"""
package.loaded["combat"] = { screen_up = function() return true end }
local names = { Seg_1 = "INITIATE REPAIRS", Seg_4 = "OFFENSIVE ACTIONS" }
function StaticFindObject(p)
    local last = p:match("([^%.]+)$")
    if not names[last] then return nil end
    return {
        IsValid = function() return true end,
        Command = { IsValid = function() return true end, CommandName = { ToString = function() return names[last] end } },
    }
end
"""


if __name__ == "__main__":
    unittest.main()
