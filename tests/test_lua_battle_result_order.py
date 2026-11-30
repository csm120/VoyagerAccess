"""popups.lua: the battle result says what to act on first.

Casey's play, 2026-11-29: the result was 430 characters with 14 injured
crew names before what was gained and the 7 damaged rooms. Casey chose the
order: result and hull, gained, damaged rooms, then injuries with heroes by
name and the rest as a count, and the crew names last. Heroes and crew are
told apart by the game's own boxes (VerticalBox_InjuredHeroes,
VerticalBox_InjuredCrew in WBP_BattleResultLCARS). Runs the real popups.lua
under lupa on a fake widget tree laid out as the game's (injuries first).
"""
import unittest

from tests.test_lua_event_repeat import SCRIPTS, STUBS, lupa

TREE = r"""
local W, PANEL, BTN = { tag = "W" }, { tag = "PANEL" }, { tag = "BTN" }
local function node(name, kind, kids, text)
    local n = { kids = kids or {} }
    function n:IsValid() return true end
    function n:IsA(c) return c.tag == kind end
    function n:GetFName() return { ToString = function() return name end } end
    function n:GetChildrenCount() return #self.kids end
    function n:GetChildAt(i) return self.kids[i + 1] end
    if text then function n:GetText() return { ToString = function() return text end } end end
    return n
end
local function txt(name, t) return node(name, "TEXT", nil, t) end
local function item(t) return node("BattleResultListViewItem", "PANEL", { txt("ItemText", t) }) end
function make_window(heroes, crew, crew_first)
    local hk, ck = {}, {}
    for _, h in ipairs(heroes) do hk[#hk + 1] = item(h) end
    for _, c in ipairs(crew) do ck[#ck + 1] = item(c) end
    return node("Root", "PANEL", {
        txt("Win_Text", "Surrendered"),
        txt("HullStatus_Percent", "44"),
        txt("injured_headline", "Injuries"),
        node("jured_scrollbox", "PANEL", crew_first and {
            node("VerticalBox_InjuredCrew", "PANEL", ck),
            node("VerticalBox_InjuredHeroes", "PANEL", hk),
        } or {
            node("VerticalBox_InjuredHeroes", "PANEL", hk),
            node("VerticalBox_InjuredCrew", "PANEL", ck),
        }),
        txt("Headline_Text", "Gained"),
        txt("ResourceAmountTextBlock", "220"), txt("ResourceNameTextBlock", "Deuterium"),
        txt("ResourceAmountTextBlock", "50"), txt("ResourceNameTextBlock", "Morale"),
        txt("injured_headline_1", "Damaged rooms"),
        node("VerticalBox_Rooms", "PANEL", { item("Life Support"), item("Battery Compartment") }),
    })
end
function StaticFindObject(path)
    if path == "/Script/UMG.UserWidget" then return W end
    if path == "/Script/UMG.PanelWidget" then return PANEL end
    if path == "/Script/CommonUI.CommonButtonBase" then return BTN end
    if path == "window" then return current end
    if path:find("SetDamageSummary", 1, true) then return {} end
    if path:find("KismetInternationalizationLibrary", 1, true) and culture then
        return { GetCurrentCulture = function() return { ToString = function() return culture end } end }
    end
    return nil
end
function RegisterHook(_, fn) damage_hook = fn end
-- The game's SetDamageSummary call, with how many heroes and crew it names.
function send_damage(h, c)
    local hs, cs = {}, {}
    for i = 1, h do hs[i] = i end
    for i = 1, c do cs[i] = i end
    damage_hook(nil, { get = function() return { InjuredHeroes = hs, InjuredCrewMembers = cs, DamagedRooms = { 1, 2 } } end })
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class BattleResultOrderTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(TREE)
        self.M = self.lua.execute("return (require('popups'))")

    def read(self, heroes, crew, crew_first=False, damage=True, placeholder=None):
        g = self.lua.globals()
        if damage:
            self.M.ensure_damage_hook()
            g.send_damage(len(heroes), len(crew))
        if placeholder and not crew:
            crew = [placeholder]     # the game's own item in an empty crew box
        g.current = g.make_window(self.lua.table_from(heroes), self.lua.table_from(crew), crew_first)
        return self.M.battle_result(None, "window")

    def test_heroes_named_crew_counted_names_last(self):
        self.assertEqual(
            self.read(["Neelix", "Joe Carey"], ["Megan White", "Jacob Baker", "Malon S'Nor"]),
            "Combat result: victory, surrendered. Hull status 44%. Gained: 220 Deuterium, 50 Morale. "
            "Damaged rooms, 2: Life Support, Battery Compartment. "
            "Injuries, 5: Neelix, Joe Carey and 3 crew. Crew: Megan White, Jacob Baker, Malon S'Nor.")

    def test_only_heroes_injured(self):
        self.assertEqual(
            self.read(["Kes"], []),
            "Combat result: victory, surrendered. Hull status 44%. Gained: 220 Deuterium, 50 Morale. "
            "Damaged rooms, 2: Life Support, Battery Compartment. Injuries, 1: Kes.")

    def test_only_crew_injured(self):
        self.assertEqual(
            self.read([], ["Megan White", "Jacob Baker"]),
            "Combat result: victory, surrendered. Hull status 44%. Gained: 220 Deuterium, 50 Morale. "
            "Damaged rooms, 2: Life Support, Battery Compartment. Injuries, 2 crew: Megan White, Jacob Baker.")

    def test_crew_box_first_still_names_heroes(self):
        # The heroes box resets the crew flag, and leaving the crew box puts
        # it back (Fable review: the first tests passed without either).
        self.assertEqual(
            self.read(["Neelix"], ["Megan White", "Jacob Baker"], crew_first=True),
            "Combat result: victory, surrendered. Hull status 44%. Gained: 220 Deuterium, 50 Morale. "
            "Damaged rooms, 2: Life Support, Battery Compartment. "
            "Injuries, 3: Neelix and 2 crew. Crew: Megan White, Jacob Baker.")

    def test_heroes_only_with_the_games_none_in_the_crew_box(self):
        # GPT review: ShowInjuredCrew adds a "None" item to an empty crew
        # box, which read "Kes and 1 crew. Crew: None".
        out = self.read(["Kes"], [], placeholder="None")
        self.assertTrue(out.endswith("Injuries, 1: Kes."), out)

    def test_a_full_stop_in_a_hero_name_is_still_translated(self):
        # GPT review: "Dr. Forra Gegen" cut the {s} slot at "Dr." and left
        # "and 1 crew" in English.
        self.lua.globals().culture = "de"
        out = self.read(["Dr. Forra Gegen"], ["Megan White"])
        self.assertIn("Dr. Forra Gegen und 1 Crew", out)

    def test_french_crew_label(self):
        self.lua.globals().culture = "fr"
        out = self.read(["Kes"], ["Megan White"])
        self.assertIn("Équipage : Megan White", out)

    def test_lone_none_item_is_not_a_crew_name(self):
        # Another language's "None" ("K/A"), before the damage summary came
        # and before its word was learned: the old form, not "1 crew: K/A".
        out = self.read([], ["K/A"], damage=False)
        self.assertTrue(out.endswith("Injuries, 1: K/A."), out)

    def test_counts_that_disagree_keep_the_name_list(self):
        g = self.lua.globals()
        self.M.ensure_damage_hook()
        g.send_damage(0, 7)
        g.current = g.make_window(self.lua.table_from(["Kes"]), self.lua.table_from(["Megan White"]), False)
        out = self.M.battle_result(None, "window")
        self.assertTrue(out.endswith("Injuries, 2: Kes, Megan White."), out)


@unittest.skipIf(lupa is None, "lupa not installed")
class BattleResultTranslatedTests(unittest.TestCase):
    """The new injury lines through the real tr.lua and tables."""

    def apply(self, culture, english):
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute('''
            print = function() end
            function StaticFindObject()
                return { GetCurrentCulture = function() return { ToString = function() return culture end } end,
                         IsValid = function() return true end }
            end
        ''')
        lua.globals().culture = culture
        return lua.execute("return (require('tr')).apply(...)", english)

    def test_german_heroes_and_crew(self):
        s = self.apply("de", "Injuries, 5: Neelix, Joe Carey and 3 crew. Crew: Megan White, Jacob Baker, Malon S'Nor.")
        self.assertEqual(s, "Verletzungen, 5: Neelix, Joe Carey und 3 Crew. Crew: Megan White, Jacob Baker, Malon S'Nor.")

    def test_french_crew_only(self):
        s = self.apply("fr", "Injuries, 2 crew: Megan White, Jacob Baker.")
        self.assertEqual(s, "Blessures, 2 de l'équipage : Megan White, Jacob Baker.")

    def test_one_crew_member_reads_right(self):
        # "et 1 membres d'équipage", "y 1 tripulantes" (Fable review).
        self.assertEqual(self.apply("es", "Injuries, 2: Kes and 1 crew."), "Heridas, 2: Kes y 1 de la tripulación.")
        self.assertEqual(self.apply("pl", "Injuries, 2: Kes and 1 crew."), "Ranni, 2: Kes i 1 z załogi.")

    def test_russian_moves_the_count(self):
        self.assertEqual(self.apply("ru", "Injuries, 4: Kes and 3 crew."), "Ранения, 4: Kes и членов экипажа: 3.")


if __name__ == "__main__":
    unittest.main()
