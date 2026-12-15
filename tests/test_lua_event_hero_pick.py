"""events.lua: Left and Right choose a point-of-interest hero even when the
game does not move its own selection.

Casey's play, 2026-12-14 (Q Trials, Class E Planet, Patch 2.3): every
option's CurrentSelectedHero stayed 0 (No hero) with free, selectable
heroes; Right and Left each said "No hero, 1 of 3" and the event went with
no hero, so no XP. The game's DoCustomNavigation moved nothing (its
portraits are drawn only on hover). Runs the real events.lua under lupa with
the game stubbed: the game here never moves its selection, as in his game.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
said = {}
clicked = {}
package.preload["tr"] = function()
    return { line = function(s) return s end, word = function(s) return s end, fill = function(a, s) return (a:gsub("{s}", s)) end }
end
package.preload["speech"] = function()
    return { say = function(s) said[#said + 1] = s end }
end
for _, m in ipairs({ "screen", "crumb", "keys", "popups", "dialogue", "hints", "text", "help", "system", "rooms", "ship" }) do
    package.preload[m] = function() return setmetatable({ prep = function(s) return s end, text = function() return "" end },
        { __index = function() return function() end end }) end
end
PATH = "/Engine/Transient.GameEngine.Option_1"
package.preload["focus"] = function()
    return setmetatable({ current_path = function() return PATH end }, { __index = function() return function() end end })
end
function FindAllOf() return {} end
function FindFirstOf() return nil end
hooks = {}
function RegisterHook(path, fn) hooks[path] = fn return 1, 2 end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay(_, fn) fn() end
function LoopAsync() end
function FName(s) return s end
local function txt(s)
    return { IsValid = function() return true end, GetText = function() return { ToString = function() return s end } end }
end
local function hero(id, none)
    local h = { isNoHero = none, isFatigued = false, bHeroSelectable = true,
        CurrentHeroId = { ToString = function() return id end }, AbilityValue_TXT = txt("30"),
        IsValid = function() return true end }
    h.HandleButtonClicked = function() clicked[#clicked + 1] = id end
    return h
end
local heroes = { hero("None", true), hero("Char_Maxwell_Burke", false), hero("Char_Marla_Gilmore", false) }
local cls = { IsValid = function() return true end, ForEachProperty = function() end, GetSuperStruct = function() return nil end,
    GetFName = function() return { ToString = function() return "WBP_POISelectableOption_C" end } end }
option = { IsValid = function() return true end, CurrentSelectedHero = 0, NumUsedButtons = 3,
    ChoiceButton_Text = txt("Use a precise phaser beam"),
    GetFullName = function() return "WBP_POISelectableOption_C " .. PATH end,
    GetClass = function() return cls end,
    GetParent = function() return nil end,
    HeroButtons = { ForEach = function(self, fn)
        for i, h in ipairs(heroes) do fn(i, { get = function() return h end }) end
    end } }
NAV = "/Script/STVoyager.STVPOIEventSelectableOptionButton:NavigateHeroes"
function StaticFindObject(p) if p == PATH then return option end if p == NAV then return {} end return nil end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class HeroPickTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('events'))")
        self.g = self.lua.globals()
        self.path = self.g.PATH

    def said(self):
        return [self.g.said[i] for i in range(1, len(self.g.said) + 1)]

    def clicked(self):
        return [self.g.clicked[i] for i in range(1, len(self.g.clicked) + 1)]

    def test_right_names_a_hero_and_enter_sends_it(self):
        self.assertTrue(self.M.hero_step(self.path, 1))
        last = self.said()[-1]
        self.assertTrue(last.startswith("Maxwell Burke"), self.said())
        self.assertIn("2 of 3", last)
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), ["Char_Maxwell_Burke"])

    def test_right_twice_then_left(self):
        self.M.hero_step(self.path, 1)
        self.M.hero_step(self.path, 1)
        self.assertTrue(self.said()[-1].startswith("Marla Gilmore"), self.said())
        self.M.hero_step(self.path, -1)
        self.assertTrue(self.said()[-1].startswith("Maxwell Burke"), self.said())
        self.M.enter(self.g.option, self.path)
        self.assertEqual(self.clicked(), ["Char_Maxwell_Burke"])

    def test_games_own_move_says_nothing_before_the_key(self):
        # VM and Casey's play, 2026-12-14: the game's NavigateHeroes came
        # before the mod's key, and "No hero, 1 of 6" was said, then cut off
        # by "Kes, 2 of 6". With heroes to choose, the key's own step speaks.
        self.M.install()
        self.lua.execute("hooks[NAV]({ get = function() return option end })")
        self.assertEqual(self.said(), [])
        self.M.hero_step(self.path, 1)
        self.assertEqual(len(self.said()), 1)
        self.assertTrue(self.said()[0].startswith("Maxwell Burke"), self.said())

    def test_first_line_chances_are_for_the_games_selection(self):
        # VM, 2026-12-14 (Looted Wreckage): the line said "No hero" with
        # Harry Kim's chances (the game's bar, best hero), while Enter sends
        # no hero (30% good, not 40%). Before any key, the chances follow
        # the selection Enter will send.
        self.lua.execute("""
            local function up(fn, name, seen)
                seen = seen or {}
                if seen[fn] then return nil end
                seen[fn] = true
                for i = 1, 255 do
                    local n, v = debug.getupvalue(fn, i)
                    if n == nil then break end
                    if n == name then return v end
                    if type(v) == "function" then local a = up(v, name, seen) if a then return a end end
                end
            end
            for _, f in pairs(require('events')) do
                if type(f) == 'function' then chosen_hero = chosen_hero or up(f, 'chosen_hero') end
            end
        """)
        h = self.g.chosen_hero(self.g.option)
        self.assertIsNotNone(h)
        self.assertEqual(h.skill, 0)

    def test_option_line_names_the_picked_hero(self):
        self.M.hero_step(self.path, 1)
        label = self.M.option_label(self.g.option)
        self.assertIn("Hero: Maxwell Burke", label)

    def test_pick_does_not_expire(self):
        # GPT and Fable review, 2026-12-14: after 120 s the line still said
        # Maxwell Burke and Enter sent the game's No hero.
        self.M.hero_step(self.path, 1)
        self.lua.execute("local c = os.clock; os.clock = function() return c() + 130 end")
        self.assertIn("Hero: Maxwell Burke", self.M.option_label(self.g.option))
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), ["Char_Maxwell_Burke"])

    def test_picked_hero_fatigued_at_enter_is_said_not_swapped(self):
        # GPT and Fable review: a pick that can no longer go fell through to
        # the option's own click, sending the game's selection unsaid.
        self.M.hero_step(self.path, 1)
        self.lua.execute("for _, h in ipairs({}) do end; local hb = {}; option.HeroButtons:ForEach(function(i, r) hb[i] = r:get() end); hb[2].isFatigued = true")
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), [])
        self.assertEqual(self.said()[-2], "Maxwell Burke is not available for this")

    def test_failed_portrait_press_is_said_not_swapped(self):
        self.M.hero_step(self.path, 1)
        self.lua.execute("local hb = {}; option.HeroButtons:ForEach(function(i, r) hb[i] = r:get() end); hb[2].HandleButtonClicked = function() error('no') end")
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.said()[-2], "Maxwell Burke is not available for this")
        # Fable re-review, 2026-12-14: a second Enter sent the game's
        # selection with nothing said; the refusal names who goes now.
        self.assertEqual(self.said()[-1], "No hero")

    def test_dropped_selection_is_no_hero(self):
        # GPT review: CurrentSelectedHero -1 gave the best hero's chances
        # under "No hero".
        self.g.option.CurrentSelectedHero = -1
        self.assertIn("No hero", self.M.option_label(self.g.option))
        self.test_first_line_chances_are_for_the_games_selection()

    def test_game_move_before_the_first_key_does_not_skip_a_hero(self):
        # GPT review: the game's NavigateHeroes moving No hero to Maxwell
        # before the mod's Right made the Right go on to Marla.
        self.assertIn("No hero", self.M.option_label(self.g.option))
        self.g.option.CurrentSelectedHero = 1
        self.M.hero_step(self.path, 1)
        self.assertTrue(self.said()[-1].startswith("Maxwell Burke"), self.said())

    def test_no_hero_over_the_games_hero_presses_no_hero(self):
        # The game chose Maxwell; Left picks No hero; Enter presses the No
        # hero portrait (Fable review: this branch had no test).
        self.g.option.CurrentSelectedHero = 1
        self.assertIn("Hero: Maxwell Burke", self.M.option_label(self.g.option))
        self.M.hero_step(self.path, -1)
        self.assertTrue(self.said()[-1].startswith("No hero"), self.said())
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), ["None"])

    def test_pick_with_the_row_shrunk_is_said_not_swapped(self):
        # GPT re-review, 2026-12-14: the row down to one button returned
        # false before the pick was looked at, so the option's own click
        # sent the game's selection after "Hero: Maxwell Burke".
        self.M.hero_step(self.path, 1)
        self.g.option.NumUsedButtons = 1
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), [])
        self.assertEqual(self.said()[-2], "Maxwell Burke is not available for this")

    def test_games_own_hero_fatigued_is_said(self):
        # GPT re-review: the game's own selection fatigued (still marked
        # selectable) went through the game's click unsaid.
        self.g.option.CurrentSelectedHero = 1
        self.assertIn("Hero: Maxwell Burke", self.M.option_label(self.g.option))
        self.lua.execute("local hb = {}; option.HeroButtons:ForEach(function(i, r) hb[i] = r:get() end); hb[2].isFatigued = true")
        self.assertTrue(self.M.enter(self.g.option, self.path))
        # The game's own hero is still the one Enter would send: no second line.
        self.assertEqual(self.said(), ["Maxwell Burke is not available for this"])

    def test_a_pick_gone_from_the_row_is_replaced_by_what_was_said(self):
        # GPT re-review: Marla picked, her portrait gone, the option said
        # "No hero"; her portrait back, Enter still pressed Marla.
        self.M.hero_step(self.path, 1)
        self.M.hero_step(self.path, 1)
        self.g.option.NumUsedButtons = 2
        self.assertIn("No hero", self.M.option_label(self.g.option))
        self.g.option.NumUsedButtons = 3
        self.M.enter(self.g.option, self.path)
        self.assertNotIn("Char_Marla_Gilmore", self.clicked())

    def tire(self, *idx):
        self.lua.execute("local hb = {}; option.HeroButtons:ForEach(function(i, r) hb[i] = r:get() end); "
                         + " ".join("hb[%d].isFatigued = true" % i for i in idx))

    def test_no_free_hero_step_records_no_hero(self):
        # GPT third review, 2026-12-14: with no hero free, Left said "No
        # hero" but kept the Burke pick; Burke back, Enter sent him.
        self.M.hero_step(self.path, 1)
        self.tire(2, 3)
        self.M.hero_step(self.path, -1)
        self.assertEqual(self.said()[-1], "No hero")
        self.lua.execute("local hb = {}; option.HeroButtons:ForEach(function(i, r) hb[i] = r:get() end); hb[2].isFatigued = false; hb[3].isFatigued = false")
        self.M.enter(self.g.option, self.path)
        self.assertNotIn("Char_Maxwell_Burke", self.clicked())

    def test_refusal_without_a_replacement_keeps_refusing(self):
        # GPT third review: Burke refused while also the game's selection;
        # the game then moved to Marla and a second Enter sent her unsaid.
        self.g.option.CurrentSelectedHero = 1
        self.M.option_label(self.g.option)
        self.tire(2)
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.g.option.CurrentSelectedHero = 2
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.said()[-1], "Hero: Marla Gilmore")

    def test_failing_no_hero_press_says_one_line(self):
        # GPT and Fable third review: -1 and a failing No hero press said
        # "No hero is not available for this" then "No hero" every Enter.
        self.g.option.CurrentSelectedHero = 1
        self.M.option_label(self.g.option)
        self.M.hero_step(self.path, -1)
        self.lua.execute("local hb = {}; option.HeroButtons:ForEach(function(i, r) hb[i] = r:get() end); hb[1].HandleButtonClicked = function() error('no') end")
        self.g.option.CurrentSelectedHero = -1
        n = len(self.said())
        self.assertTrue(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.said()[n:], ["No hero is not available for this"])

    def test_shrunk_row_refuses_once_then_is_the_games(self):
        # GPT and Fable fourth review, 2026-12-14: Burke picked, the row down
        # to the No hero portrait with the selection at -1 (or to nothing):
        # every Enter refused Burke and no key could change it.
        for used in (1, 0):
            with self.subTest(used=used):
                self.setUp()
                self.M.hero_step(self.path, 1)
                self.g.option.NumUsedButtons = used
                self.g.option.CurrentSelectedHero = -1
                self.assertTrue(self.M.enter(self.g.option, self.path))
                self.assertEqual(self.said()[-2:], ["Maxwell Burke is not available for this", "No hero"])
                self.assertFalse(self.M.enter(self.g.option, self.path))
                # GPT sixth review: Left and Right on the short row said
                # nothing; they say No hero.
                for d in (1, -1):
                    n = len(self.said())
                    self.assertTrue(self.M.hero_step(self.path, d))
                    self.assertEqual(self.said()[n:], ["No hero"])
                # GPT fifth review: the row back with Marla selected, the
                # next Enter sent her unsaid; No hero was said, so No hero.
                self.g.option.NumUsedButtons = 3
                self.g.option.CurrentSelectedHero = 2
                self.assertTrue(self.M.enter(self.g.option, self.path))
                self.assertEqual(self.clicked(), ["None"])

    def test_short_row_arrow_before_enter_records_no_hero(self):
        # GPT seventh review, 2026-12-14: Burke picked, the row shrunk, an
        # arrow said nothing, the row back, and Enter sent Burke.
        for used in (1, 0):
            for d in (1, -1):
                with self.subTest(used=used, d=d):
                    self.setUp()
                    self.M.hero_step(self.path, 1)
                    self.g.option.NumUsedButtons = used
                    n = len(self.said())
                    self.assertTrue(self.M.hero_step(self.path, d))
                    self.assertEqual(self.said()[n:], ["No hero"])
                    # GPT and Fable eighth reviews: a fix that only cleared
                    # Burke's pick also passed "Burke not sent". With Marla
                    # selected, No hero is pressed; with the game already on
                    # No hero, Enter is the game's own.
                    self.g.option.NumUsedButtons = 3
                    self.g.option.CurrentSelectedHero = 2
                    self.assertTrue(self.M.enter(self.g.option, self.path))
                    self.assertEqual(self.clicked(), ["None"])
                    self.g.option.CurrentSelectedHero = -1
                    n = len(self.clicked())
                    self.assertFalse(self.M.enter(self.g.option, self.path))
                    self.assertEqual(self.clicked()[n:], [])

    def test_short_row_arrow_without_pick_is_the_games(self):
        # Negative twin: no pick on a short row, the arrow is the game's.
        self.g.option.NumUsedButtons = 1
        self.assertFalse(self.M.hero_step(self.path, 1))

    def test_no_keys_enter_is_the_games_own(self):
        # Negative twin: with no Left or Right, Enter leaves the game's own
        # selection (No hero) alone and presses no portrait.
        self.assertFalse(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), [])

    def test_back_to_no_hero_presses_nothing(self):
        # Right then Left: No hero again, which is the game's own selection,
        # so Enter is the game's own and no hero is sent.
        self.M.hero_step(self.path, 1)
        self.M.hero_step(self.path, -1)
        self.assertTrue(self.said()[-1].startswith("No hero"), self.said())
        self.assertFalse(self.M.enter(self.g.option, self.path))
        self.assertEqual(self.clicked(), [])


if __name__ == "__main__":
    unittest.main()
