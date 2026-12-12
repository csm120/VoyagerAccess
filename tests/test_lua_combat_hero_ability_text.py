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
package.preload["tr"] = function() return { lower = function(s) return s:lower() end, line = function(s) return s end } end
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

    # Negative twins.
    def test_no_description_keeps_the_name(self):
        self.assertIn("Ability: Nanoprobe Torpedo.", self.read(LIST, None))

    def test_design_placeholder_is_not_read(self):
        out = self.read(LIST, "AbilityText", "Text Block Text Block ", False)
        self.assertIn("Ability: Nanoprobe Torpedo.", out)
        self.assertNotIn("Text Block", out)


if __name__ == "__main__":
    unittest.main()
