"""The crew loss warning after a battle names the deactivated rooms.

Casey's play, 2026-11-28: after the Array battle the window was read only as
"Warning. Deactivated rooms", never which. Its content is built from the same
deck rows as the Energy Loss Report (WBP_EnergyLossReportByDeckWidget:
DeckLabel, DeckNumber digits, RoomsLost), so it is read by that report's
reader. Runs the real popups.lua under lupa; the widget walk is stubbed with
the texts in the order the game's tree has them. That the live window's walk
gives these texts is checked by hearing.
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
for _, m in ipairs({ "speech", "crumb", "keys", "ship", "hints", "tr", "combat", "dialogue", "focus", "help", "view", "events", "system", "language" }) do
    package.preload[m] = function() return nop end
end
package.preload["tr"] = function()
    return setmetatable({ word = function(s) return s end, fill = function(s) return s end, lower = string.lower },
        { __index = function() return function(s) return s end end })
end
package.preload["language"] = function() return { english = function() return true end } end
CLASS = "WBP_CrewLossInfoWidget_C"
TEXTS = {}
local TEXT, BTN = { IsValid = function() return true end }, { IsValid = function() return true end }
local function widget(name, text)
    return {
        IsValid = function() return true end,
        IsA = function(_, c) return c == TEXT end,
        GetText = function() return { ToString = function() return text end } end,
        GetFName = function() return { ToString = function() return name end } end,
    }
end
package.preload["screen"] = function()
    return setmetatable({
        shown = function() return true end,
        inside = function() return true end,
        walk = function(_, fn)
            for _, t in ipairs(TEXTS) do fn(widget(t[1], t[2])) end
        end,
    }, { __index = function() return function() end end })
end
function StaticFindObject(p)
    if p == "/Script/UMG.TextBlock" or p == "/Script/UMG.RichTextBlock" then return TEXT end
    if p == "/Script/CommonUI.CommonButtonBase" then return BTN end
    return {
        IsValid = function() return true end,
        GetClass = function() return { GetFName = function() return { ToString = function() return CLASS end } end } end,
    }
end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""

ROWS = [
    ["HeaderTextBlock", "Warning"],
    ["RoomsLostMsg", "Deactivated rooms"],
    ["DeckLabel", "Deck"], ["DeckNumber", "0"], ["DeckNumber", "5"],
    ["RoomsLost", "Battery Compartment, Cargo Bay"],
]


@unittest.skipIf(lupa is None, "lupa not installed")
class CrewLossRoomsTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('popups'))")
        g = self.lua.globals()
        g.TEXTS = self.lua.table_from([self.lua.table_from(r) for r in ROWS])
        # What the plain reading had: the two texts outside the deck rows.
        self.parts = self.lua.table_from([self.lua.table_from({"text": t, "path": "/X.W.T"})
                                          for t in ("Warning", "Deactivated rooms")])

    def test_crew_loss_names_the_rooms(self):
        said = self.M.text_from(self.parts, "/Engine/Transient.X:WBP_CrewLossInfoWidget_C_1")
        self.assertIn("Deck 5: Battery Compartment, Cargo Bay", said)

    def test_deck_label_in_another_language(self):
        # GPT review, 2026-11-28: Spanish "Cubierta" was read "Cubierta. 0. 5.
        # Bodega"; the deck row is known by its DeckLabel widget, not the
        # English word.
        rows = [["HeaderTextBlock", "Advertencia"], ["DeckLabel", "Cubierta"], ["DeckNumber", "0"],
                ["DeckNumber", "5"], ["RoomsLost", "Bodega de carga"]]
        self.lua.globals().TEXTS = self.lua.table_from([self.lua.table_from(r) for r in rows])
        said = self.M.text_from(self.parts, "/Engine/Transient.X:WBP_CrewLossInfoWidget_C_1")
        self.assertIn("Cubierta 5: Bodega de carga", said)

    # Casey's play, 2026-12-03: deck 10 was "Deck. 10. Stellar Cartography":
    # its number came as one text, and only single digits were joined.
    def test_two_digit_deck_in_one_text(self):
        rows = [["HeaderTextBlock", "Warning"], ["DeckLabel", "Deck"], ["DeckNumber", "10"],
                ["RoomsLost", "Stellar Cartography"]]
        self.lua.globals().TEXTS = self.lua.table_from([self.lua.table_from(r) for r in rows])
        said = self.M.text_from(self.parts, "/Engine/Transient.X:WBP_CrewLossInfoWidget_C_1")
        self.assertIn("Deck 10: Stellar Cartography", said)

    def test_two_digit_deck_one_digit_per_box(self):
        rows = [["HeaderTextBlock", "Warning"], ["DeckLabel", "Deck"], ["DeckNumber", "1"], ["DeckNumber", "2"],
                ["RoomsLost", "Sickbay"]]
        self.lua.globals().TEXTS = self.lua.table_from([self.lua.table_from(r) for r in rows])
        said = self.M.text_from(self.parts, "/Engine/Transient.X:WBP_CrewLossInfoWidget_C_1")
        self.assertIn("Deck 12: Sickbay", said)

    # Casey, 2026-12-04 ("y add the count"): the battery's Energy loss report
    # read every switched-off room, deck by deck, with no word of how many.
    # The count follows the reason, before the list.
    def energy_report(self, rows):
        self.lua.execute('CLASS = "WBP_EnergyLossInfoWidget_C"')
        self.lua.execute('require("tr").fill = function(t, ...) local a = { ... } local k = 0 '
                         'return (t:gsub("{[ns]}", function() k = k + 1 return tostring(a[k]) end)) end')
        self.lua.globals().TEXTS = self.lua.table_from([self.lua.table_from(r) for r in rows])
        return self.M.text_from(self.parts, "/Engine/Transient.X:WBP_EnergyLossInfoWidget_C_1")

    def test_energy_loss_says_how_many_rooms_first(self):
        said = self.energy_report([
            ["HeaderTextBlock", "Energy loss report"], ["EnergyLossReason", "Battery depleted"],
            ["RoomsLostMsg", "Deactivated Rooms due to Energy loss"],
            ["DeckLabel", "Deck"], ["DeckNumber", "0"], ["DeckNumber", "4"],
            ["RoomsLost", "Regeneration Alcoves -5, Observation Lounge -3"],
            ["DeckLabel", "Deck"], ["DeckNumber", "0"], ["DeckNumber", "3"],
            ["RoomsLost", "Engineering Office -3"]])
        self.assertIn("Battery depleted. 3 rooms switched off. Deactivated Rooms", said)
        self.assertIn("Deck 4: Regeneration Alcoves 5 energy, Observation Lounge 3 energy. Deck 3", said)

    def test_one_room_is_singular(self):
        said = self.energy_report([
            ["EnergyLossReason", "Battery depleted"], ["RoomsLostMsg", "Deactivated Rooms due to Energy loss"],
            ["DeckLabel", "Deck"], ["DeckNumber", "0"], ["DeckNumber", "3"], ["RoomsLost", "Sickbay -7"]])
        self.assertIn("Battery depleted. 1 room switched off. Deactivated", said)

    def test_japanese_list_separator_counts_each_room(self):
        # Fable review, 2026-12-04: the game joins the Japanese room list with
        # "、" (General.locres 8CC31AFA...), so commas alone counted decks.
        said = self.energy_report([
            ["EnergyLossReason", "Battery depleted"], ["RoomsLostMsg", "Deactivated Rooms"],
            ["DeckLabel", "Deck"], ["DeckNumber", "0"], ["DeckNumber", "4"],
            ["RoomsLost", "再生アルコーブ -5、展望ラウンジ -3"]])
        self.assertIn("2 rooms switched off", said)

    def test_no_rooms_no_count(self):
        # Negative twin: Deuterium's report (gray mode) lists no rooms.
        said = self.energy_report([
            ["EnergyLossReason", "Deuterium depleted\nEntering gray mode"],
            ["Prior", "240"], ["Label", "Energy provided"], ["Now", "60"]])
        self.assertNotIn("switched off", said)
        self.assertIn("Deuterium depleted. Entering gray mode. Energy provided 60, was 240", said)

    # Negative twin: a plain report keeps the plain reading.
    def test_other_report_reads_plainly(self):
        self.lua.execute('CLASS = "WBP_CommonInfoWidget_C"')
        said = self.M.text_from(self.parts, "/Engine/Transient.X:WBP_CommonInfoWidget_C_1")
        self.assertEqual(said, "Warning. Deactivated rooms")


if __name__ == "__main__":
    unittest.main()
