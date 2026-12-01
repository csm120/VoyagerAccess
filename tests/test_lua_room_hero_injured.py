"""rooms.lua: an injured hero in a room's hero list is said so in any language.

Fable review, 2026-11-10 (mod finding 6): the status over the portrait was
added only when its text contained the English letters "injur", so in the
other seven languages ("Verletzt", "Blessé", "Ранение", "負傷") an injured
hero sounded fit. The hero manager's own condition (as awaymission.lua uses
it) now decides. Runs the real rooms.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
package.preload["tr"] = function()
    return { line = function(s) return s end, word = function(s) return s end, fill = function(s) return s end,
             lower = function(s) return s:lower() end }
end
package.preload["screen"] = function() return { shown = function() return true end } end
package.preload["text"] = function() return { prep = function(s) return s end } end
for _, m in ipairs({ "speech", "crumb", "keys", "popups", "focus", "dialogue", "hints", "help", "ship" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
local function txt(s)
    return { IsValid = function() return true end, IsVisible = function() return true end,
             GetText = function() return { ToString = function() return s end } end }
end
status = "Verletzt"
conditions = {}
local plaque = { HeroNameText = txt("Tom Paris") }
plaque.HeroRoomText = setmetatable({}, { __index = function(_, k) return txt(status)[k] end })
button = { HeroPlaque = plaque, CurrentCharacter = { id = 7 } }
function button:IsValid() return true end
function button:GetParent() error("no list") end
local manager = { IsValid = function() return true end,
    DoesHeroHaveCondition = function(self, id, c) return conditions[c] == true end,
    GetHeroRemainingRecoveryCycles = function() return 5 end }
function FindFirstOf(cls) if cls == "STVHeroManager" then return manager end end
function FindAllOf() return {} end
function StaticFindObject() return button end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
card_texts = {}
function no_texts(M)
    for i = 1, 255 do
        local n = debug.getupvalue(M.hero_label, i)
        if n == nil then break end
        if n == "texts_under" then debug.setupvalue(M.hero_label, i, function() return card_texts end) end
    end
end
"""

PATH = "/Engine/Transient.X:WBP_RoomWindow_C_1.WidgetTree_1.WBP_RoomHeroSelectionButton_C_2"


@unittest.skipIf(lupa is None, "lupa not installed")
class RoomHeroInjuredTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('rooms'))")
        self.M.skills_of = lambda sheet: ""
        # The card's parts by name (rooms.parts_of walks a real widget tree):
        # the stub card's own fields stand in for its parts.
        self.lua.execute("local r = require('rooms'); r.parts_of = function(o) return o or {} end")
        self.lua.globals().no_texts(self.M)

    def test_german_injured_hero_is_said_injured(self):
        self.lua.execute("conditions[3] = true")
        self.assertTrue(self.M.hero_label(PATH).startswith("Tom Paris, verletzt"), self.M.hero_label(PATH))

    def test_room_the_hero_works_in_is_said(self):
        # The plaque's ShowRoom puts the room a fit hero is assigned to in the
        # same field; a sighted player sees it, and choosing that hero takes
        # them out of it (Casey, 2026-11-25). It was left out.
        self.lua.execute('status = "Krankenstation"')
        self.assertEqual(self.M.hero_label(PATH), "Tom Paris, assigned to Krankenstation.")

    def test_bonus_without_a_percent_is_said(self):
        # The Mess Hall card's "+6 MORALE per CYCLE" (VM, 2026-11-25): only
        # a bonus with "%" was read, so a morale bonus was never said.
        self.lua.execute('status = "#Hero Room asd"; card_texts = { HeroImpactPreviewRichText = "+6 MORALE per CYCLE." }')
        self.assertEqual(self.M.hero_label(PATH), "Tom Paris. Plus 6 MORALE per CYCLE.")

    def test_percent_bonus_said_once(self):
        # Negative twin: a "%" bonus is still said, and only once.
        # Both preview fields hold it, as the card has both (GPT review: the
        # old loop then said it twice, and the test could tell).
        self.lua.execute('status = "#Hero Room asd"; card_texts = { HeroImpactPreviewText = "+11% warp core repair rate.", '
                         'HeroImpactPreviewRichText = "+11% warp core repair rate." }')
        self.assertEqual(self.M.hero_label(PATH), "Tom Paris. Plus 11% warp core repair rate.")

    def test_no_manager_says_the_card_text_alone(self):
        # GPT review, 2026-11-25: with the hero manager missing, German
        # "Verletzt" came out as "assigned to Verletzt".
        self.lua.execute('status = "Verletzt"; FindFirstOf = function() return nil end')
        self.assertEqual(self.M.hero_label(PATH), "Tom Paris, Verletzt.")

    def test_unassigned_hero_has_no_room(self):
        # Negative twin: the field holds the designer stand-in, nothing said.
        self.lua.execute('status = "#Hero Room asd"')
        self.assertEqual(self.M.hero_label(PATH), "Tom Paris.")


if __name__ == "__main__":
    unittest.main()
