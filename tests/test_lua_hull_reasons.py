"""resources.lua: the hull's reasons do not repeat the total.

Casey's play, 2026-11-29: "Hull 321, max 450, plus 6 per cycle: repairs plus
6" says the 6 twice. With one reason worth the whole change, only its name is
said ("plus 6 per cycle: repairs"); with two or more, each keeps its figure.
Runs the real resources.lua under lupa (resources.hull_why).
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
for _, m in ipairs({ "speech", "crumb", "keys", "focus", "help", "tr", "text", "hints", "screen", "popups",
        "ship", "combat", "view", "system", "construction" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
end
package.preload["tr"] = function() return { word = function(s) return s end } end
function FindFirstOf() return nil end
function FindAllOf() return {} end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class HullReasonTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('resources'))")

    def why(self, total, *pairs):
        t = self.lua.eval("{}")
        for i, (name, n) in enumerate(pairs, 1):
            t[i] = self.lua.table_from({"name": name, "n": n})
        return self.M.hull_why(t, total)

    def test_one_reason_worth_the_total_is_its_name(self):
        self.assertEqual(self.why(6, ("repairs", 6)), "repairs")

    def test_one_reason_not_the_whole_change_keeps_its_figure(self):
        # Negative twin: a reason that is not the whole change keeps its number.
        self.assertEqual(self.why(4, ("repairs", 6)), "repairs plus 6")

    def test_two_reasons_keep_their_figures(self):
        self.assertEqual(self.why(-12, ("deflector offline", -15), ("repairs", 3)),
                         "deflector offline minus 15 and repairs plus 3")

    def test_three_reasons_join_the_last_with_and(self):
        self.assertEqual(self.why(-11, ("deflector offline", -15), ("rooms", -2), ("repairs", 6)),
                         "deflector offline minus 15, rooms minus 2 and repairs plus 6")


@unittest.skipIf(lupa is None, "lupa not installed")
class TranslatedHullLineTests(unittest.TestCase):
    """The hull line through the real tr.lua and tables (Fable review,
    2026-11-29: French " et" had no trailing space, so two reasons came out
    "etrepairs plus 3", glued and the last reason left in English)."""

    def line(self, culture, *pairs):
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute(STUBS.replace('"tr", ', "").replace('package.preload["tr"]', "local _unused_tr"))
        lua.execute('''
            print = function() end
            function StaticFindObject()
                return { GetCurrentCulture = function() return { ToString = function() return culture end } end,
                         IsValid = function() return true end }
            end
        ''')
        lua.globals().culture = culture
        M = lua.execute("return (require('resources'))")
        t = lua.eval("{}")
        total = 0
        for i, (name, n) in enumerate(pairs, 1):
            t[i] = lua.table_from({"name": name, "n": n})
            total += n
        sign = "plus" if total > 0 else "minus"
        english = "Hull 321, max 450, %s %d per cycle from %s" % (sign, abs(total), M.hull_why(t, total))
        return lua.execute("return (require('tr')).apply(...)", english)

    def test_french_two_reasons(self):
        s = self.line("fr", ("deflector offline", -15), ("repairs", 3))
        self.assertIn("déflecteur hors ligne moins 15 et réparations plus 3", s)
        self.assertNotIn("repairs", s)

    def test_german_two_reasons(self):
        s = self.line("de", ("deflector offline", -15), ("repairs", 3))
        self.assertIn("Deflektor ausgefallen minus 15 und Reparaturen plus 3", s)

    def test_chinese_two_reasons(self):
        s = self.line("zh-Hans", ("deflector offline", -15), ("repairs", 3))
        self.assertNotIn("repairs", s)

    def test_russian_reason_needs_no_case_ending(self):
        # "за счёт" needs the genitive ("ремонта"); the table's reasons are
        # nominative, so the line names them after a colon (GPT review).
        s = self.line("ru", ("repairs", 6))
        self.assertNotIn("за счёт", s)
        # Positive: the colon form with the reason in the nominative.
        self.assertIn("плюс 6 за цикл, источник: ремонт", s)

    def test_no_comma_before_the_conjunction(self):
        # A comma before "and" is English only; the code no longer adds one.
        s = self.line("ja", ("deflector offline", -15), ("rooms", -2), ("repairs", 6))
        self.assertNotIn(",と", s)
        self.assertNotIn(", と", s)
        # Positive: the last reason after the conjunction, translated.
        self.assertIn(" と ", s)
        self.assertNotIn("repairs", s)


if __name__ == "__main__":
    unittest.main()
