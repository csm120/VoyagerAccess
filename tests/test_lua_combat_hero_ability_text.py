"""A battle's hero list says each hero's combat ability in full.

Casey's play, 2026-12-11: the hero tab gives a hero's ship combat ability
with its description, and he asked whether the battle's hero choice gives it
too. It does: each hero card in the battle setup (WBP_CombatHeroPlaque,
AbilityText) and a filled combat slot's card (WBP_CombatHeroSelctionPlaque,
AbilityTextBlock) show "Nanoprobe Torpedo: Fires a special torpedo ...
18 second cooldown." (widget dump, build 27110630). The mod said only
"Ability: <name>" from the stat sheet. Runs the real awaymission.lua under
lupa (plaque_text, through hero_label's upvalues).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
package.preload["screen"] = function() return { shown = function(w) return w and w.shown ~= false end } end
package.preload["text"] = function() return { prep = function(s) return s end } end
tr_code = "en"
package.preload["tr"] = function() return { lower = function(s) return s:lower() end, line = function(s) return s end,
    code = function() return tr_code end } end
-- The card's parts come through its widget tree (rooms.parts_of), never as
-- plaque.Field: reading AbilityText or AbilityTextBlock off the plaque errors.
package.preload["rooms"] = function() return { skills_of = function() return "" end,
    parts_of = function(p) return rawget(p, "_parts") or {} end } end
for _, m in ipairs({ "speech", "crumb", "keys", "focus", "popups", "combat", "hints" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
function FindAllOf() return {} end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
local function tb(s, shown)
    return { shown = shown, IsValid = function() return true end,
             GetText = function() return { ToString = function() return s end } end }
end
function plaque(path, field, desc, desc_shown, manager_desc)
    local p = { IsValid = function() return true end,
        MyHero = { id = "hero" },
        HeroManager = { IsValid = function() return true end,
            GetHeroAbilityDescription = function(self, hero)
                manager_called = true
                if manager_desc == nil then error("no such function") end
                return { ToString = function() return manager_desc end }
            end },
        GetFullName = function() return "WBP_X_C " .. path end,
        HeroNameText = tb("Seven of Nine"),
        HeroStatSheet = { IsValid = function() return true end, AbilityName = tb("Nanoprobe Torpedo", false) } }
    p._parts = {}
    if field then p._parts[field] = tb(desc, desc_shown) end
    return setmetatable(p, { __index = function(_, k)
        if k == "AbilityText" or k == "AbilityTextBlock" then error("Blueprint field read: " .. k) end
    end })
end
function getlocal(fn, name)
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then return v end
    end
end
"""

DESC = ("Nanoprobe Torpedo: Fires a special torpedo infused with Borg nanoprobes, dealing splash "
        "damage to adjacent systems. 18 second cooldown.")
MANAGER = "Fires a special torpedo infused with Borg nanoprobes. 18 second cooldown."
LIST = "/Engine/Transient.G:BP_I.WBP_CombatHeroSelectionButton_C_5.WidgetTree_6.HeroPlaque"
SLOT = "/Engine/Transient.G:BP_I.WBP_CombatMainWidget_C_1.WidgetTree_2.HeroLoadout.WidgetTree_3.HeroPicker1.WidgetTree_4.HeroPlaque"


@unittest.skipIf(lupa is None, "lupa not installed")
class CombatHeroAbilityTextTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('awaymission'))")
        import re
        src = (SCRIPTS / "awaymission.lua").read_text(encoding="utf-8")
        names = re.findall(r'"(\w+)"', re.search(r"local ABILITY_CLASSES = \{(.*?)\}", src, re.S).group(1))
        self.lua.globals().ability_class_names = self.lua.table_from(names)
        self.text = self.lua.globals().getlocal(self.M.hero_label, "plaque_text")
        self.assertIsNotNone(self.text)

    def read(self, path, field, desc=DESC, shown=None, manager=None):
        return self.text(self.lua.globals().plaque(path, field, desc, shown, manager))

    # VM, 2026-12-12: STVHeroManager.GetHeroAbilityDescription(MyHero), a
    # 0x260-byte FSTVDialogCharacter passed from Lua, crashed the game the
    # moment the battle hero list opened. Never called.
    def test_battle_list_never_calls_the_games_description_function(self):
        out = self.read(LIST, "AbilityText", "Nanoprobe Torpedo", False, MANAGER)
        self.assertFalse(self.lua.globals().manager_called)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)

    def test_battle_list_without_the_function_says_the_name(self):
        out = self.read(LIST, "AbilityText", "Nanoprobe Torpedo", False, None)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)

    def test_on_the_team_after_a_name_with_a_period(self):
        with_team = self.lua.globals().getlocal(self.M.hero_label, "with_team")
        self.assertIsNotNone(with_team)
        self.assertEqual(with_team("Dr. Forra Gegen, rank 10. Ability: Ship Hibernation", "Dr. Forra Gegen"),
                         "Dr. Forra Gegen, on the team, rank 10. Ability: Ship Hibernation")

    def test_on_the_team_after_a_plain_name(self):
        with_team = self.lua.globals().getlocal(self.M.hero_label, "with_team")
        self.assertIsNotNone(with_team)
        self.assertEqual(with_team("Kes, rank 10. Ability: Telepathic Attack", "Kes"),
                         "Kes, on the team, rank 10. Ability: Telepathic Attack")

    def test_battle_list_says_the_description(self):
        # The card's text counts as hidden in the list, as AbilityName does.
        self.assertIn("Ability: " + DESC.rstrip("."), self.read(LIST, "AbilityText", shown=False))

    def test_filled_slot_says_the_description(self):
        self.assertIn("Ability: " + DESC.rstrip("."), self.read(SLOT, "AbilityTextBlock"))

    # GPT review, 2026-12-12: a standalone combat loadout's slot.
    def test_standalone_combat_loadout_slot_says_the_description(self):
        standalone = "/Engine/Transient.G:BP_I.WBP_CombatHeroLoadout_C_3.WidgetTree_4.HeroPicker1.WidgetTree_5.HeroPlaque"
        self.assertIn("Ability: " + DESC.rstrip("."), self.read(standalone, "AbilityTextBlock"))

    # Fable review, 2026-12-12: "Dr, unavailable. Forra Gegen".
    def test_unavailable_after_a_name_with_a_period(self):
        after = self.lua.globals().getlocal(self.M.hero_label, "after_name")
        self.assertIsNotNone(after)
        self.assertEqual(after("Dr. Forra Gegen, rank 10.", "Dr. Forra Gegen", "unavailable: injured, 3 cycles"),
                         "Dr. Forra Gegen, unavailable: injured, 3 cycles, rank 10.")

    def test_condition_without_the_name_on_the_card(self):
        # Negative twin: a name not at the start falls back to the first part.
        after = self.lua.globals().getlocal(self.M.hero_label, "after_name")
        self.assertEqual(after("Kes, rank 10.", "", "injured, 100% done"), "Kes, injured, 100% done, rank 10.")

    # Casey's play, 2026-12-12: the list's card shows only the name, so the
    # list said "Ability: Inspection" and not what it does. The ability's
    # class default object (BP_ExtAbility*, STVSpaceCombatExtAbility) has
    # AbilityName and GetAbilityDescription(bool); all 33 were loaded and
    # answered on the battle hero list in his running game (probe, 17:23).
    # GPT review, 2026-12-12: real class names and full paths; SplashTorpedo
    # is "Nanoprobe Torpedo" in the game (so is SplashTorpedo_Borg).
    def ability_cdo(self, name, desc, cls="SplashTorpedo", reset=True):
        self.lua.execute("""
            return function(name, desc, cls, reset)
                if reset then
                    cdo_calls = 0; cdo_classes = {}
                    -- All 33 classes are loaded in the game (probe,
                    -- 2026-12-12): the others under their own names.
                    for _, k in ipairs(ability_class_names) do
                        cdo_classes["/Game/CombatPrototype/Blueprints/ExtAbilities/BP_ExtAbility" .. k
                            .. ".Default__BP_ExtAbility" .. k .. "_C"] = { IsValid = function() return true end,
                            AbilityName = { ToString = function() return "Other " .. k end },
                            GetAbilityDescription = function() return { ToString = function() return "Other text." end } end }
                    end
                end
                cdo_classes["/Game/CombatPrototype/Blueprints/ExtAbilities/BP_ExtAbility" .. cls
                    .. ".Default__BP_ExtAbility" .. cls .. "_C"] = { IsValid = function() return true end,
                    AbilityName = { ToString = function() return name end },
                    GetAbilityDescription = function(self, with_name)
                        cdo_calls = cdo_calls + 1
                        if with_name ~= false then error("asked with the name") end
                        return { ToString = function() return desc end }
                    end }
                StaticFindObject = function(p) return cdo_classes[p] end
            end
        """)(name, desc, cls, reset)

    # The hero manager's GetHeroAbility(FName) gives the hero's own ability
    # default object (VM, 2026-12-12: Char_Tuvok gave PhaserDoubleDamage;
    # an unknown id an invalid object).
    def hero_manager(self, heroes):
        self.lua.execute("""
            return function(heroes)
                FName = function(s) return { name = s } end
                hm_calls = 0
                FindFirstOf = function(c)
                    if c ~= "STVHeroManager" then return nil end
                    return { IsValid = function() return true end,
                        GetHeroAbility = function(self, f)
                            hm_calls = hm_calls + 1
                            local cls = heroes[f.name]
                            local o = cls and cdo_classes["/Game/CombatPrototype/Blueprints/ExtAbilities/BP_ExtAbility"
                                .. cls .. ".Default__BP_ExtAbility" .. cls .. "_C"]
                            return o or { IsValid = function() return false end }
                        end }
                end
            end
        """)(self.lua.table_from(heroes))

    def read_hero(self, path, hero_id):
        return self.text(self.lua.globals().plaque(path, None, DESC, None, None), hero_id)

    def test_same_name_two_texts_says_the_name_only(self):
        # GPT review: SplashTorpedo and SplashTorpedo_Borg are both
        # "Nanoprobe Torpedo"; the first one found was said for anyone.
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.ability_cdo("Nanoprobe Torpedo", "Eight second torpedo.", "SplashTorpedo_Borg", reset=False)
        out = self.read(LIST, None)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)
        self.assertNotIn("second torpedo", out)

    def test_hero_id_gives_that_heros_ability(self):
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.ability_cdo("Nanoprobe Torpedo", "Eight second torpedo.", "SplashTorpedo_Borg", reset=False)
        self.hero_manager({"Char_Seven": "SplashTorpedo_Borg"})
        out = self.read_hero(LIST, "Char_Seven")
        self.assertIn("Ability: Nanoprobe Torpedo: Eight second torpedo", out)

    def test_hero_route_asked_once_per_hero(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.hero_manager({"Char_Seven": "SplashTorpedo"})
        self.read_hero(LIST, "Char_Seven")
        self.read_hero(LIST, "Char_Seven")
        self.assertEqual(self.lua.globals().hm_calls, 1)
        self.assertEqual(self.lua.globals().cdo_calls, 1)

    def test_unknown_hero_falls_back_to_the_name(self):
        # Negative twin: an invalid object from the game, the unique name
        # still finds the description.
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.hero_manager({})
        out = self.read_hero(LIST, "Char_Nobody")
        self.assertIn("Ability: Nanoprobe Torpedo: " + MANAGER.rstrip("."), out)

    # GPT re-review, 2026-12-12.
    def test_an_error_on_one_class_does_not_settle_a_shared_name(self):
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.ability_cdo("Nanoprobe Torpedo", "Eight second torpedo.", "SplashTorpedo_Borg", reset=False)
        self.lua.execute("""
            local p = "/Game/CombatPrototype/Blueprints/ExtAbilities/BP_ExtAbilitySplashTorpedo_Borg.Default__BP_ExtAbilitySplashTorpedo_Borg_C"
            local real = cdo_classes[p].GetAbilityDescription
            borg_broken = true
            cdo_classes[p].GetAbilityDescription = function(self, b)
                if borg_broken then error("not now") end
                return real(self, b)
            end
        """)
        out = self.read(LIST, None)
        self.assertNotIn("second torpedo", out)
        # Once it answers (after the miss hold), the shared name still gives
        # the name only: nothing wrong was kept.
        self.lua.execute("borg_broken = false")
        self.lua.execute("local c = os.clock; os.clock = function() return c() + 60 end")
        self.assertNotIn("second torpedo", self.read(LIST, None))

    def test_hero_miss_is_asked_again_later(self):
        self.ability_cdo("Shield Overcharge", MANAGER, "MaxShieldCharge")
        self.hero_manager({})
        self.read_hero(LIST, "Char_Seven")
        self.lua.execute("local c = os.clock; os.clock = function() return c() + 60 end")
        self.read_hero(LIST, "Char_Seven")
        self.assertEqual(self.lua.globals().hm_calls, 2)

    def test_hero_cache_follows_the_language(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.hero_manager({"Char_Seven": "SplashTorpedo"})
        self.read_hero(LIST, "Char_Seven")
        self.lua.execute("tr_code = 'es'")
        self.read_hero(LIST, "Char_Seven")
        self.assertEqual(self.lua.globals().hm_calls, 2)

    def test_hero_placeholder_not_said(self):
        self.ability_cdo("Nanoprobe Torpedo", "Fires. {CooldownTime} second cooldown.")
        self.hero_manager({"Char_Seven": "SplashTorpedo"})
        self.assertNotIn("{", self.read_hero(LIST, "Char_Seven"))
        self.assertNotIn("Fires", self.read_hero(LIST, "Char_Seven"))

    def test_spanish_second_name_is_dropped(self):
        # The game's Spanish text: "Ataque Psíquico: ..." under the card's
        # "Ataque telepático" (GPT, from the installed game's strings).
        self.ability_cdo("Ataque telepático", "Ataque Psíquico: Asalta la mente del enemigo. 45 segundos de enfriamiento.")
        self.hero_manager({"Char_Kes": "SplashTorpedo"})
        self.lua.execute("""
            local f = plaque
            plaque = function(...) local p = f(...); p.HeroStatSheet.AbilityName = { shown = false,
                IsValid = function() return true end,
                GetText = function() return { ToString = function() return "Ataque telepático" end } end }; return p end
        """)
        out = self.read_hero(LIST, "Char_Kes")
        self.assertIn("Ataque telepático: Asalta la mente del enemigo", out)
        self.assertNotIn("Psíquico", out)

    def test_widget_text_with_a_placeholder_is_not_used(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        out = self.read(SLOT, "AbilityTextBlock", "Halts enemy. {CooldownTime} second cooldown.")
        self.assertNotIn("{", out)
        self.assertNotIn("Halts", out)
        self.assertIn("Ability: Nanoprobe Torpedo: " + MANAGER.rstrip("."), out)

    def test_hero_label_passes_the_buttons_hero(self):
        # Through the list's own entry point: two buttons sharing an ability
        # name each get their own hero's text.
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.ability_cdo("Nanoprobe Torpedo", "Eight second torpedo.", "SplashTorpedo_Borg", reset=False)
        self.hero_manager({"Char_A": "SplashTorpedo", "Char_B": "SplashTorpedo_Borg"})
        self.lua.execute("""
            require("combat").screens = function() return {} end
            buttons = {}
            local function button(n, hero)
                local path = "/Engine/Transient.G:BP_I.WBP_CombatHeroSelectionButton_C_" .. n
                buttons[path] = { IsValid = function() return true end,
                    CurrentCharacter = { ToString = function() return hero end },
                    HeroPlaque = plaque(path .. ".WidgetTree_6.HeroPlaque", nil, "", nil, nil) }
                return path
            end
            path_a, path_b = button(5, "Char_A"), button(6, "Char_B")
            local f = StaticFindObject
            StaticFindObject = function(p) return buttons[p] or f(p) end
        """)
        g = self.lua.globals()
        a, b = self.M.hero_label(g.path_a), self.M.hero_label(g.path_b)
        self.assertIn("Twenty second torpedo", a)
        self.assertIn("Eight second torpedo", b)

    # GPT second re-review, 2026-12-12.
    def clock(self, t):
        self.lua.execute("return function(t) os.clock = function() return t end end")(t)

    def test_a_missing_class_does_not_settle_a_shared_name(self):
        self.clock(100)
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.lua.execute('cdo_classes["/Game/CombatPrototype/Blueprints/ExtAbilities/BP_ExtAbilitySplashTorpedo_Borg'
                         '.Default__BP_ExtAbilitySplashTorpedo_Borg_C"] = nil')
        self.assertNotIn("second torpedo", self.read(LIST, None))
        # The Borg class loads: the shared name now gives the name only.
        self.ability_cdo("Nanoprobe Torpedo", "Eight second torpedo.", "SplashTorpedo_Borg", reset=False)
        self.clock(106)
        self.assertNotIn("second torpedo", self.read(LIST, None))

    def test_hero_miss_held_then_asked_at_five_seconds(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.hero_manager({})
        self.clock(100)
        self.read_hero(LIST, "Char_Seven")
        self.clock(104.9)
        self.read_hero(LIST, "Char_Seven")
        self.assertEqual(self.lua.globals().hm_calls, 1)
        self.clock(105)
        self.read_hero(LIST, "Char_Seven")
        self.assertEqual(self.lua.globals().hm_calls, 2)

    def test_hero_retry_that_succeeds_is_said(self):
        # The shared name gives the name only, so only the hero route can
        # give "Eight" (GPT third re-review).
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.ability_cdo("Nanoprobe Torpedo", "Eight second torpedo.", "SplashTorpedo_Borg", reset=False)
        self.hero_manager({})
        self.clock(100)
        self.assertNotIn("second torpedo", self.read_hero(LIST, "Char_Seven"))
        self.hero_manager({"Char_Seven": "SplashTorpedo_Borg"})
        self.clock(106)
        self.assertIn("Eight second torpedo", self.read_hero(LIST, "Char_Seven"))

    def test_invalid_class_object_does_not_settle_a_shared_name(self):
        self.clock(100)
        self.ability_cdo("Nanoprobe Torpedo", "Twenty second torpedo.", "SplashTorpedo")
        self.lua.execute('cdo_classes["/Game/CombatPrototype/Blueprints/ExtAbilities/BP_ExtAbilitySplashTorpedo_Borg'
                         '.Default__BP_ExtAbilitySplashTorpedo_Borg_C"] = { IsValid = function() return false end }')
        self.assertNotIn("second torpedo", self.read(LIST, None))

    def test_russian_lead_in_counted_in_letters(self):
        # 30 letters, 58 bytes: dropped by letters, kept if counted in bytes.
        lead = "Прототип устройства маскировки"
        self.ability_cdo("Прототип маскировки", lead + ": Скрывает корабль. 30 секунд.")
        self.hero_manager({"Char_X": "SplashTorpedo"})
        self.lua.execute("""
            local f = plaque
            plaque = function(...) local p = f(...); p.HeroStatSheet.AbilityName = { shown = false,
                IsValid = function() return true end,
                GetText = function() return { ToString = function() return "Прототип маскировки" end } end }; return p end
        """)
        out = self.read_hero(LIST, "Char_X")
        self.assertIn("Прототип маскировки: Скрывает корабль", out)
        self.assertNotIn("устройства", out)

    def test_sentence_before_a_full_width_colon_is_kept(self):
        text = "敵を混乱させる。効果：20秒。"
        self.ability_cdo("ホログラム攪乱", text)
        self.hero_manager({"Char_D": "SplashTorpedo"})
        out = self.read_hero(LIST, "Char_D")
        self.assertIn(text.rstrip("。"), out)

    def test_class_miss_asked_again_after_the_hold(self):
        self.clock(100)
        self.ability_cdo("Shield Overcharge", MANAGER, "MaxShieldCharge")
        self.read(LIST, None)
        self.ability_cdo("Nanoprobe Torpedo", MANAGER, "SplashTorpedo")
        self.clock(104.9)
        self.assertNotIn("Fires", self.read(LIST, None))
        self.clock(105)
        self.assertIn("Ability: Nanoprobe Torpedo: " + MANAGER.rstrip("."), self.read(LIST, None))

    def test_card_text_lead_in_is_left_as_the_game_shows_it(self):
        # A filled slot's own text is what a sighted player reads.
        text = "Sobrecarga del núcleo de curvatura: Ganancia Temporal de Energía: Obtén 1 Energía."
        out = self.read(SLOT, "AbilityTextBlock", text)
        self.assertIn(text.rstrip("."), out)

    def test_japanese_full_width_colon_lead_in_dropped(self):
        self.ability_cdo("完全シールド解析", "完全シールド分析：敵のシールドを解析する。20秒のクールダウン。")
        self.hero_manager({"Char_Arturis": "SplashTorpedo"})
        self.lua.execute("""
            local f = plaque
            plaque = function(...) local p = f(...); p.HeroStatSheet.AbilityName = { shown = false,
                IsValid = function() return true end,
                GetText = function() return { ToString = function() return "完全シールド解析" end } end }; return p end
        """)
        out = self.read_hero(LIST, "Char_Arturis")
        self.assertIn("敵のシールドを解析する", out)
        self.assertNotIn("分析", out)

    def test_hero_route_not_used_outside_a_battle(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.hero_manager({"Char_Seven": "SplashTorpedo"})
        away = "/Engine/Transient.G:BP_I.WBP_AwayMissionLoadout_C_1.WidgetTree_2.HeroPicker1.WidgetTree_3.HeroPlaque"
        self.read_hero(away, "Char_Seven")
        self.assertEqual(self.lua.globals().hm_calls, 0)

    def test_battle_list_says_what_the_ability_does_from_its_class(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        out = self.read(LIST, None)
        self.assertIn("Ability: Nanoprobe Torpedo: " + MANAGER.rstrip("."), out)

    def test_class_description_asked_once_per_ability(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.read(LIST, None)
        self.read(LIST, None)
        self.assertEqual(self.lua.globals().cdo_calls, 1)

    def test_other_abilitys_class_is_not_used(self):
        # Negative twin: no class with the card's ability name, name only.
        self.ability_cdo("Shield Overcharge", MANAGER)
        out = self.read(LIST, None)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)
        self.assertNotIn("Fires", out)

    def test_class_lookup_not_used_outside_a_battle(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        away = "/Engine/Transient.G:BP_I.WBP_AwayMissionLoadout_C_1.WidgetTree_2.HeroPicker1.WidgetTree_3.HeroPlaque"
        self.read(away, None)
        self.assertEqual(self.lua.globals().cdo_calls, 0)

    # Fable review, 2026-12-12: the game's strings are formats ("{CooldownTime}
    # second cooldown"); an unfilled one is not spoken or kept.
    def test_unfilled_placeholder_is_not_said(self):
        self.ability_cdo("Nanoprobe Torpedo", "Fires a torpedo. {CooldownTime} second cooldown.")
        out = self.read(LIST, None)
        self.assertNotIn("{", out)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)

    # Fable review: a name spelled the same in two languages kept the old
    # language's description.
    def test_language_change_asks_again(self):
        self.ability_cdo("Nanoprobe Torpedo", MANAGER)
        self.read(LIST, None)
        self.lua.execute("tr_code = 'fr'")
        self.read(LIST, None)
        self.assertEqual(self.lua.globals().cdo_calls, 2)

    # Fable review: a name with no class looked through all 33 classes on
    # every read (a slot reads every picker too).
    def test_a_miss_is_not_looked_up_again_at_once(self):
        self.ability_cdo("Shield Overcharge", MANAGER)
        self.lua.execute("""
            local f = StaticFindObject
            finds = 0
            StaticFindObject = function(p) finds = finds + 1; return f(p) end
        """)
        self.read(LIST, None)
        first = self.lua.globals().finds
        self.read(LIST, None)
        self.assertGreater(first, 0)
        self.assertEqual(self.lua.globals().finds, first)

    def test_description_starting_with_the_name_is_not_doubled(self):
        self.ability_cdo("Nanoprobe Torpedo", "Nanoprobe Torpedo: fires a torpedo.")
        out = self.read(LIST, None)
        self.assertEqual(out.count("Nanoprobe Torpedo"), 1)

    def test_name_mid_description_still_named_first(self):
        # Fable review: the name was left out when the description used it
        # anywhere.
        self.ability_cdo("Nanoprobe Torpedo", "Fires a Nanoprobe Torpedo at the enemy.")
        out = self.read(LIST, None)
        self.assertIn("Ability: Nanoprobe Torpedo: Fires a Nanoprobe Torpedo at the enemy", out)

    # Negative twins.
    def test_no_description_keeps_the_name(self):
        self.assertIn("Ability: Nanoprobe Torpedo.", self.read(LIST, None))

    def test_design_placeholder_is_not_read(self):
        out = self.read(LIST, "AbilityText", "Text Block Text Block ", False)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)
        self.assertNotIn("Text Block", out)


class AbilityClassListTests(unittest.TestCase):
    """Fable review, 2026-12-12: the fixed class list is checked against the
    game's asset list, so a patch that adds or renames an ability is caught
    (dumps\\assets.txt is regenerated after each patch; skipped without it)."""

    def test_class_list_matches_the_asset_list(self):
        import re
        from pathlib import Path
        assets = Path(__file__).resolve().parent.parent / "dumps" / "assets.txt"
        if not assets.exists():
            self.skipTest("no dumps/assets.txt")
        game = set(re.findall(r"/ExtAbilities/BP_ExtAbility(\w+)\s*$", assets.read_text(encoding="utf-8", errors="replace"), re.M))
        src = (SCRIPTS / "awaymission.lua").read_text(encoding="utf-8")
        block = re.search(r"local ABILITY_CLASSES = \{(.*?)\}", src, re.S)
        self.assertIsNotNone(block)
        mod = set(re.findall(r'"(\w+)"', block.group(1)))
        self.assertEqual(len(game), 33)
        self.assertEqual(mod, game)


if __name__ == "__main__":
    unittest.main()
