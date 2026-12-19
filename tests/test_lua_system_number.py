"""system.lua: a star system's number digit by digit in every language.

VM language round, 2026-12-18: French, Polish and Russian games group the
thousands with a no-break space (U+202F or U+00A0), and "Système 7 104.0
Territoire inoccupé" was said "Système 7, 104.0 Territoire inoccupé" (the
number match stopped at the space). The Japanese game puts the number first
("7,104.0 未領有領域星系"), with no word before it, and the name was said
as the game wrote it. Runs the real system.lua under lupa.
"""
import unittest

from tests.test_lua_travel_status import SCRIPTS, STUBS, lupa

EXTRA = r"""
english = false
package.loaded["language"] = nil
package.preload["language"] = function() return { english = function() return english end } end
package.loaded["tr"] = nil
package.preload["tr"] = function() return { word = function(s) return s end, fill = function(s) return s end,
    line = function(s) return s end } end
local function up(fn, name, seen)
    seen = seen or {}
    if seen[fn] then return nil end
    seen[fn] = true
    for i = 1, 255 do
        local k, v = debug.getupvalue(fn, i)
        if k == nil then break end
        if k == name then return v end
        if type(v) == "function" then
            local a = up(v, name, seen)
            if a then return a end
        end
    end
end
function find(M, name)
    for _, f in pairs(M) do
        if type(f) == "function" then
            local v = up(f, name)
            if v then return v end
        end
    end
end
function system(tip)
    return { GetClass = function() return { GetFName = function() return { ToString = function() return "BP_STVSolarSystem_C" end } end } end,
        GetTooltipWidgetText = function() return { ToString = function() return tip end } end,
        SystemWarning = { ToString = function() return "" end },
        IsValid = function() return true end, K2_GetActorLocation = function() return { X = 0, Y = 0 } end,
        GetFullName = function() return "BP_STVSolarSystem_C /Game/M.M:PersistentLevel.S_1" end }
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class SystemNumberTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(EXTRA)
        self.M = self.lua.execute("return (require('system'))")
        self.g = self.lua.globals()

    def test_grouped_with_a_narrow_no_break_space(self):
        self.assertEqual(self.M.spoken_number("7\u202f104.0 Territoire inoccupé"), "7 1 0 4, Territoire inoccupé")

    def test_grouped_with_a_no_break_space(self):
        self.assertEqual(self.M.spoken_number("7\u00a0104.0 Ziemia niczyja"), "7 1 0 4, Ziemia niczyja")

    def test_grouped_with_a_comma_and_with_a_point(self):
        # Negative twins: the groupings that already worked still do.
        self.assertEqual(self.M.spoken_number("7,104.0 Unclaimed Territory"), "7 1 0 4, Unclaimed Territory")
        self.assertEqual(self.M.spoken_number("8.240.2 Krowtonanisches Zivilsystem"),
                         "8 2 4 0 point 2, Krowtonanisches Zivilsystem")

    def test_only_the_leading_number_is_joined(self):
        # GPT fourth review: "Sector 1 234" lost its space.
        self.assertEqual(self.M.spoken_number("Sector 1\u00a0234"), "Sector 1\u00a0234")
        self.assertEqual(self.M.spoken_number("7\u202f104.0 Sector 1\u00a0234"), "7 1 0 4, Sector 1\u00a0234")

    def test_english_says_oh(self):
        self.g.english = True
        self.assertEqual(self.M.spoken_number("7,104.0"), "7 1 oh 4")

    def test_japanese_number_first(self):
        name_of = self.g.find(self.M, "name_of")
        self.assertIsNotNone(name_of)
        self.assertEqual(name_of(self.g.system("7,104.0 未領有領域星系")), "7 1 0 4, 未領有領域星系")

    def test_french_name(self):
        name_of = self.g.find(self.M, "name_of")
        self.assertEqual(name_of(self.g.system("Système 7\u202f104.0 Territoire inoccupé")),
                         "Système 7 1 0 4, Territoire inoccupé")


if __name__ == "__main__":
    unittest.main()
