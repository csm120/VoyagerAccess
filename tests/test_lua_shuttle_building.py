"""rooms.lua: a shuttle being built is read as building, not "Build shuttle".

Casey's play, 2026-12-01 17:02: Enter on "Build shuttle" in the Shuttle bay
said nothing. In the VM the same Enter started the build (the Shuttles tab
showed "Class 2 Shuttle", a progress icon and "12 Remaining ..."), but the
button was still read "Build shuttle. Costs 40 Duranium, 2 Dilithium. 12
cycles.", and a second Enter did nothing (capacity 1). The building state
shows RemainingTextBlock. Runs the real rooms.lua under lupa
(shuttle_build_text, the wording only).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
for _, m in ipairs({ "speech", "crumb", "keys", "focus", "help", "text", "hints", "screen", "popups", "ship", "construction", "events" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
package.preload["tr"] = function()
    return { fill = function(t, a, b)
                 local s = t:gsub("{n}", tostring(a)):gsub("{s}", tostring(a))
                 return s
             end,
             word = function(w) return w end, line = function(s) return s end }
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


@unittest.skipIf(lupa is None, "lupa not installed")
class ShuttleBuildingTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('rooms'))")

    def text(self, **s):
        return self.M.shuttle_build_text(self.lua.table_from(s))

    def test_building_says_building_and_cycles_left(self):
        self.assertEqual(self.text(kind="Class 2 Shuttle", cycles="12", remaining="Remaining ..."),
                         "Building Class 2 Shuttle. 12 cycles left.")

    def test_one_cycle_left(self):
        self.assertEqual(self.text(kind="Class 2 Shuttle", cycles="1", remaining="Remaining ..."),
                         "Building Class 2 Shuttle. 1 cycle left.")

    # Casey's play, 2026-12-04: Enter on "Build shuttle. Costs 40 Duranium,
    # 2 Dilithium." did nothing; he had too little Duranium. The game shows
    # that cost red (1.00, 0.08, 0.08; VM with 10 Duranium) and the mod did
    # not say it. The same red rule as a room's costs.
    def test_short_cost_says_not_enough(self):
        red = self.lua.table_from({"R": 1.0, "G": 0.08, "B": 0.08})
        grey = self.lua.table_from({"R": 0.78, "G": 0.78, "B": 0.78})
        self.assertEqual(self.M.shuttle_cost("40", "Duranium", red, True), "40 Duranium not enough")
        self.assertEqual(self.M.shuttle_cost("2", "Dilithium", grey, True), "2 Dilithium")
        # Negative twin: a refund (Dismantle) never says it.
        self.assertEqual(self.M.shuttle_cost("40", "Duranium", red, False), "40 Duranium")

    def test_building_entry_has_remaining_and_no_buttons(self):
        # VM, 2026-12-01: while it builds, the entry's Build, Status and
        # Remove buttons are all collapsed ("No buttons here" was said).
        self.assertTrue(self.M.shuttle_is_building(self.lua.table_from(
            {"remaining": "Remaining ..."})))

    def test_shuttle_with_a_status_button_is_not_building(self):
        # Negative twin: a shuttle on assignment can show a remaining time
        # beside its Status button; that is not a build.
        self.assertFalse(self.M.shuttle_is_building(self.lua.table_from(
            {"remaining": "Remaining ...", "status_shown": True})))
        self.assertFalse(self.M.shuttle_is_building(self.lua.table_from({"remaining": ""})))

    def test_only_a_new_build_is_said(self):
        # Reviews, 2026-12-01: with one shuttle already building, a refused
        # second Build said the first one's line. Only an entry that began
        # building since the click is said.
        before = self.lua.table_from({"A": "Building Class 2 Shuttle. 5 cycles left."})
        same = self.lua.table_from({"A": "Building Class 2 Shuttle. 5 cycles left."})
        self.assertIsNone(self.M.new_build(before, same))
        after = self.lua.table_from({"A": "Building Class 2 Shuttle. 5 cycles left.",
                                     "B": "Building Class 1 Shuttle. 8 cycles left."})
        self.assertEqual(self.M.new_build(before, after), "Building Class 1 Shuttle. 8 cycles left.")
        self.assertEqual(self.M.new_build(self.lua.table_from({}), same),
                         "Building Class 2 Shuttle. 5 cycles left.")
        # The same build under a new path (the window remade its entries).
        moved = self.lua.table_from({"C": "Building Class 2 Shuttle. 5 cycles left."})
        self.assertIsNone(self.M.new_build(before, moved))

    def test_not_building_says_build_with_costs(self):
        # Negative twin: no remaining text shown, the Build reading as before.
        self.assertEqual(self.text(kind="shuttle", costs="40 Duranium, 2 Dilithium", cycles="12"),
                         "Build shuttle. Costs 40 Duranium, 2 Dilithium. 12 cycles.")




REAL_TR = STUBS.split('package.preload["tr"]')[0] + r"""
function StaticFindObject()
    return { GetCurrentCulture = function() return { ToString = function() return CULTURE end } end }
end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ShuttleBuildTranslatedTests(unittest.TestCase):
    """Fable's re-review, 2026-12-13: "Build {s}" puts the name first in
    German and Japanese ("{s} bauen", "{s}を建設"), and ". Costs {s}" took
    the full stop that ended it: "Class 2 Shuttle. Kosten 40 Duranium
    bauen. 12 Zyklen." Runs the real rooms.lua and tr.lua with the shipped
    tables, then the line pass speech.say would run."""

    def said(self, culture):
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute(f'CULTURE = "{culture}"')
        lua.execute(REAL_TR)
        M = lua.execute("return (require('rooms'))")
        tr = lua.execute("return (require('tr'))")
        s = M.shuttle_build_text(lua.table_from({"kind": "Xyz", "costs": "40 Abc", "cycles": "12"}))
        return tr.apply(s)

    def test_german_build_stays_one_sentence(self):
        out = self.said("de")
        self.assertTrue(out.startswith("Xyz bauen. Kosten 40 Abc"), out)

    def test_japanese_build_stays_one_sentence(self):
        out = self.said("ja")
        self.assertTrue(out.startswith("Xyzを建設"), out)

    def test_english_unchanged(self):
        self.assertEqual(self.said("en"), "Build Xyz. Costs 40 Abc. 12 cycles.")

    def label_said(self, culture, locale=None):
        """The real shuttle_label for a Build button whose entry has no
        shuttle name and no tag, so the fallback word is used."""
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute(f'CULTURE = "{culture}"')
        lua.execute(REAL_TR)
        if locale:
            lua.execute(f'os.setlocale("{locale}")')
        lua.execute(r"""
            package.loaded["text"] = { prep = function(s) return s or "" end }
            local culture_obj = { GetCurrentCulture = function() return { ToString = function() return CULTURE end } end }
            function StaticFindObject(p)
                if p == "Entry" then return { IsValid = function() return true end } end
                return culture_obj
            end
        """)
        M = lua.execute("return (require('rooms'))")
        lua.execute("local M = require('rooms'); M.parts_of = function() return {} end")
        tr = lua.execute("return (require('tr'))")
        b = lua.eval("{ GetIsEnabled = function() return true end }")
        s = M.shuttle_label(b, "Entry.WidgetTree_1.BuildButton")
        return tr.apply(s)

    def test_unnamed_shuttle_word_translated(self):
        """GPT's final review, 2026-12-13: the English fallback "shuttle"
        went into tr.fill's slot untranslated: "shuttleを建設" under a
        .1252 locale (it was "シャトルを建設" before the tr.fill change)."""
        for locale in (None, ".1252"):
            with self.subTest(locale=locale):
                if locale and not lupa.LuaRuntime().eval(f'os.setlocale("{locale}")'):
                    self.skipTest("no .1252 locale")
                out = self.label_said("ja", locale)
                self.assertTrue(out.startswith("シャトルを建設"), out)

    def test_unnamed_shuttle_english(self):
        self.assertTrue(self.label_said("en").startswith("Build shuttle"), self.label_said("en"))


CONFIGS = r"""
local function fname(s) return { ToString = function() return s end } end
local function cfg(name, tag)
    return { IsValid = function() return true end, Name = fname(name), Tag = { TagName = fname(tag) } }
end
function FindAllOf(cls)
    if cls == "STVShuttleConfig" then
        return { cfg("Delta Flyer", "Ship.Shuttle.DeltaFlyer"), cfg("Class 2 Shuttle", "Ship.Shuttle.Standard") }
    end
    return {}
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ShuttleKindTests(unittest.TestCase):
    """Casey's play, 2026-12-05: his level 3 Shuttle bay's Delta Flyer entry
    was read "Build shuttle, 3 of 3" beside "Build shuttle, 2 of 3" (the
    Class 2 Shuttle), and he could not find the Delta Flyer. A build entry's
    Text_ShuttleType is empty; a sighted player tells them apart by the
    picture. Each build entry has BuildItemTag (probe in his game:
    Ship.Shuttle.DeltaFlyer), and STVShuttleConfig has Name and Tag."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(CONFIGS)
        self.M = self.lua.execute("return (require('rooms'))")

    def test_empty_type_named_from_tag(self):
        self.assertEqual(self.M.shuttle_kind("", "Ship.Shuttle.DeltaFlyer"), "Delta Flyer")
        self.assertEqual(self.M.shuttle_kind("", "Ship.Shuttle.Standard"), "Class 2 Shuttle")

    def test_shown_type_text_wins(self):
        self.assertEqual(self.M.shuttle_kind("Class 2 Shuttle", "Ship.Shuttle.DeltaFlyer"), "Class 2 Shuttle")

    def test_unknown_or_no_tag_gives_nil(self):
        self.assertIsNone(self.M.shuttle_kind("", "None"))
        self.assertIsNone(self.M.shuttle_kind("#placeholder", "Ship.Shuttle.Other"))


if __name__ == "__main__":
    unittest.main()
