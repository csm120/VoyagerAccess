"""tr.fill: a word the mod puts in a slot is said in the game's language.

GPT's review of 0.4.25 (2026-12-13): tr.fill's slots are filled as they
are, so an English fallback or a mod-made phrase put there stayed English
in Japanese and Chinese ("skillなし", "bonus fuelを使用", "Tech treeタブ",
"This room开启", "位于Asteroid Field内"), and "paused, 40%" was said
"一時停止中, 40%" because the lone "paused" sorted ahead of
"paused, {n}%".

Runs the real tr.lua and the shipped tables in the C locale, which is the
game's (probed in the VM, 2026-12-13: os.setlocale() is "C" inside the
game). Python itself leaves Lua's LC_CTYPE on .1252, so these tests set C.
"""

import re
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

LATIN = re.compile(r"[A-Za-z]")


def runtime(culture, locale="C"):
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(f'os.setlocale("{locale}", "ctype")')
    lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
    lua.execute(
        'StaticFindObject = function() return { GetCurrentCulture = function() '
        'return { ToString = function() return "%s" end } end } end' % culture)
    lua.execute("print = function() end")
    return lua.execute("return (require('tr'))")


CASES = [
    ("no {s}", "skill"),                       # awaymission.lua hero line
    ("Use {s}", "bonus fuel"),                 # popups.lua bonus_fuel_label
    ("{s} tab", "Tech tree"),                  # techtree.lua tab_name fallback
    ("Research, {s}", "in progress, 74%"),     # techtree.lua opening, bar words
    ("Research, {s}", "paused, 40%"),
    ("{s} on", "This room"),                   # rooms.lua power toggle
    ("{s} off", "This room"),
    ("inside {s}", "Asteroid Field"),          # system.lua phenomenon fallback
    ("inside {s}", "Ion Storm"),
]


@unittest.skipIf(lupa is None, "lupa not installed")
class FillSlotTranslatedTests(unittest.TestCase):
    def test_mod_words_in_slots_are_translated(self):
        for culture in ("ja", "zh-Hans"):
          for locale in ("C", ".1252"):
            tr = runtime(culture, locale)
            for template, arg in CASES:
                with self.subTest(culture=culture, locale=locale, template=template, arg=arg):
                    # system.lua looks the phenomenon names up by tr.word.
                    if template == "inside {s}":
                        arg = tr.word(arg)
                    out = tr.apply(tr.fill(template, arg))
                    self.assertIsNone(LATIN.search(out), out)

    def test_paused_with_its_number(self):
        tr = runtime("ja")
        self.assertEqual(tr.apply("paused, 40%"), "一時停止中、40%")

    def test_game_text_in_a_slot_is_kept(self):
        """The game's own text in a slot is not changed (a hero's name)."""
        tr = runtime("ja")
        self.assertEqual(tr.fill("no {s}", "Xyz"), "Xyzなし")

    def test_polish_game_system_left_alone(self):
        """The game's own Polish "system" (9 texts, "system podtrzymywania
        życia") was turned into the mod's "układ" by "system {s}"."""
        tr = runtime("pl")
        text = "Uszkodzony system podtrzymywania życia."
        self.assertEqual(tr.apply(text), text)

    def test_polish_away_header_system(self):
        """The away mission header's own "system {s}" still says układ."""
        src = (SCRIPTS / "popups.lua").read_text(encoding="utf-8")
        self.assertTrue('fill("system {s}"' in src, "popups.lua builds it by tr.fill")
        tr = runtime("pl")
        self.assertEqual(tr.apply(tr.fill("system {s}", "8 0 1 6")), "układ 8 0 1 6")

    def test_no_full_stop_after_ideographic_full_stop(self):
        """The game's Japanese and Chinese text ends in "。" and the mod's
        sentence adds ".": the battle hero list said "...。." (VM, 2026-12-13);
        braille shows both."""
        for culture in ("ja", "zh-Hans"):
            tr = runtime(culture)
            self.assertEqual(tr.apply("能力です。. 次。"), "能力です。 次。")
            self.assertEqual(tr.apply("能力です。."), "能力です。")

    def test_slot_first_not_split_by_a_full_stop_template(self):
        """A translation with its slot first ("{s} bauen", "{s}を建設") took
        the next sentence when that sentence was a template starting with a
        full stop: "Xyz. Kosten 40 Abc bauen" (Fable, 2026-12-13). Through
        the line pass alone, as any caller gets it."""
        de = runtime("de")
        self.assertTrue(de.apply("Build Xyz. Costs 40 Abc. 12 cycles.").startswith("Xyz bauen. Kosten 40 Abc"),
                        de.apply("Build Xyz. Costs 40 Abc. 12 cycles."))
        ja = runtime("ja")
        self.assertTrue(ja.apply("Build Xyz. Costs 40 Abc.").startswith("Xyzを建設"), ja.apply("Build Xyz. Costs 40 Abc."))

    def test_german_game_second_sekunden(self):
        """The game's German Arturis ability says "25 second Sekunden
        Abklingzeit", and "{n} second" made it "25 Sekunde Sekunden"."""
        de = runtime("de")
        out = de.apply("Vollständige Schildanalyse: ... umgehen. 25 second Sekunden Abklingzeit.")
        self.assertTrue(out.endswith("umgehen. 25 Sekunden Abklingzeit."), out)

    def test_count_of_one_stays_singular(self):
        """GPT's second look, 2026-12-13: number templates first made
        "1 injured" plural ("1 heridos", "1 blessés") and "1 of 2, 1 locked"
        end "1 bloqueadas"."""
        es, fr = runtime("es"), runtime("fr")
        self.assertEqual(es.apply("1 injured"), "1 herido")
        self.assertEqual(fr.apply("1 injured"), "1 blessé")
        self.assertTrue(es.apply("1 of 2, 1 locked").endswith("1 bloqueada"), es.apply("1 of 2, 1 locked"))

    def test_game_place_with_a_phenomenon_word_left_alone(self):
        """GPT: the Spanish game's own place "Proto Nebula" became "Proto
        Nebulosa" once "Nebula" was in the line pass."""
        es = runtime("es")
        self.assertEqual(es.apply("Proto Nebula"), "Proto Nebula")
        self.assertEqual(es.word("Nebula"), "Nebulosa")

    def test_no_double_ideographic_full_stop(self):
        """Fable, 2026-12-13: a piece starting with a full stop after the
        game's "。" gave "。。" ("能力です。。選択できません。")."""
        ja = runtime("ja")
        self.assertEqual(ja.apply("能力です。. Not available."), "能力です。選択できません。")

    def test_full_stop_starting_a_word_kept(self):
        """GPT: a Japanese engine string has "。.wav"."""
        ja = runtime("ja")
        self.assertEqual(ja.apply("ファイル。.wav"), "ファイル。.wav")

    def test_english_unchanged(self):
        tr = runtime("en")
        self.assertEqual(tr.apply(tr.fill("no {s}", "skill")), "no skill")
