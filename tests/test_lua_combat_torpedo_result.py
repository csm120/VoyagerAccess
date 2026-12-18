"""combat.lua: what a torpedo did when its flight ended.

Casey's battle of 2026-12-17: "there was a thud, does that mean the torp
missed, absorbed by shields?" The mod said only "Torpedo fired". The game's
torpedo ends its flight with PresentationOnEndOfFlight(bHitTarget,
SectionHit, ...) and picks its impact sound with
PlayTorpedoAudioImpact(HitTarget, IsShieldActive). torpedo_result decodes
those values (refusing what the header does not promise) and torpedo_lines
turns the results that ended together into one line each. GPT and Opus
reviews: "shields" or "hull" only from the game's IsShieldActive, never
from the shield gauge. Runs the real combat.lua under lupa with the stubs of
test_lua_combat_pause.
"""
import unittest

from tests.test_lua_combat_pause import SCRIPTS, STUBS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class TorpedoResultTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        # tr.fill that fills its slots, as the real one does in English.
        self.lua.execute(
            'package.preload["tr"] = function() return { word = function(w) return w end, '
            'fill = function(t, ...) local a = { ... } local i = 0 '
            'return (t:gsub("{[sn]}", function() i = i + 1 return tostring(a[i]) end)) end } end')
        self.M = self.lua.execute("return (require('combat'))")

    def lines(self, *results):
        t = self.lua.table_from([self.lua.table_from(r) for r in results])
        return self.M.torpedo_lines(t)

    def test_own_hit_on_shields(self):
        self.assertEqual(self.lines({"own": True, "hit": True, "section": 3, "shield": True}),
                         "Torpedo hit, port shields")

    def test_own_hit_on_hull(self):
        # Negative twin of the shields line: the game said the shield was not up.
        self.assertEqual(self.lines({"own": True, "hit": True, "section": 3, "shield": False}),
                         "Torpedo hit, port hull")

    def test_own_miss(self):
        self.assertEqual(self.lines({"own": True, "hit": False, "section": 0}), "Torpedo missed")

    def test_shield_unknown_names_the_side_only(self):
        self.assertEqual(self.lines({"own": True, "hit": True, "section": 1}), "Torpedo hit, starboard")

    def test_middle_without_impact_call_names_no_place(self):
        # GPT re-review: "hull" for the middle with no impact call was a guess.
        self.assertEqual(self.lines({"own": True, "hit": True, "section": 4}), "Torpedo hit")

    def test_middle_with_impact_call_says_shields(self):
        self.assertEqual(self.lines({"own": True, "hit": True, "section": 4, "shield": True}),
                         "Torpedo hit, shields")

    def test_nothing_known_but_the_hit(self):
        self.assertEqual(self.lines({"own": True, "hit": True}), "Torpedo hit")

    def test_enemy_volley_grouped(self):
        self.assertEqual(self.lines(
            {"own": False, "hit": True, "section": 2, "shield": True},
            {"own": False, "hit": True, "section": 2, "shield": True},
            {"own": False, "hit": False, "section": 2}),
            "2 enemy torpedoes hit, aft shields. Enemy torpedo missed")

    def test_nothing_says_nothing(self):
        self.assertIsNone(self.lines())

    # torpedo_result: the decoding of the end event's raw values.
    def result(self, *args):
        r = self.M.torpedo_result(*args)
        return None if r is None else dict(r)

    def test_decodes_a_hit_with_shield(self):
        self.assertEqual(self.result(True, False, True, 3, True),
                         {"own": True, "hit": True, "section": 3, "shield": True})

    def test_hit_flag_not_boolean_says_nothing(self):
        # GPT review: a nil hit flag was said as "Torpedo missed".
        self.assertIsNone(self.result(True, False, None, 3, None))

    def test_sentinel_section_drops_the_place(self):
        # GPT review: section 5 (the enum's NUM) was said as "hull".
        self.assertEqual(self.result(True, False, True, 5, None),
                         {"own": True, "hit": True})

    def test_neither_ship_is_voyager(self):
        self.assertIsNone(self.result(False, False, True, 1, True))

    def test_miss_drops_the_shield(self):
        self.assertEqual(self.result(False, True, False, 2, True),
                         {"own": False, "hit": False, "section": 2})


FLOW = r"""
timers = {}
function ExecuteInGameThreadWithDelay(ms, fn) timers[#timers + 1] = { due = T + ms / 1000, fn = fn } end
function run_until(t)
    while true do
        local best
        for i, x in ipairs(timers) do
            if x.due <= t and (not best or x.due < timers[best].due) then best = i end
        end
        if not best then break end
        local x = table.remove(timers, best)
        T = x.due
        x.fn()
    end
    T = t
end
local function ship(kind) return { IsValid = function() return true end, CombatantType = kind } end
function torp(path, own)
    local t = { GetFullName = function() return path end,
        OwningCombatant = { Get = function() return ship(own and 1 or 2) end },
        Target = { Combatant = ship(own and 2 or 1) } }
    return { get = function() return t end }
end
function v(x) return { get = function() return x end } end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class TorpedoFlowTests(unittest.TestCase):
    """The end event and the impact call through the real hooks' handlers,
    with time moving (GPT re-review, 2026-12-17)."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(
            'package.preload["tr"] = function() return { word = function(w) return w end, '
            'fill = function(t, ...) local a = { ... } local i = 0 '
            'return (t:gsub("{[sn]}", function() i = i + 1 return tostring(a[i]) end)) end } end')
        self.lua.execute(FLOW)
        self.lua.execute("print = function() end")
        self.M = self.lua.execute("return (require('combat'))")
        self.g = self.lua.globals()

    def at(self, t, code):
        self.lua.execute(f"run_until({t})")
        self.lua.execute(code)

    def said(self):
        self.lua.execute("run_until(T + 5)")
        return list(self.g.said.values())

    def test_end_then_impact_says_shields(self):
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(3))')
        self.at(0.05, 'M.torpedo_sound(torp("A", true), v(true), v(true))')
        self.assertEqual(self.said(), ["Torpedo hit, port shields"])

    def test_impact_that_missed_gives_no_shield_word(self):
        # GPT re-review: HitTarget false with IsShieldActive true became "port shields".
        self.at(0, 'M=require("combat"); M.torpedo_sound(torp("A", true), v(false), v(true))')
        self.at(0.05, 'M.torpedo_end(torp("A", true), v(true), v(3))')
        self.assertEqual(self.said(), ["Torpedo hit, port"])

    def test_old_impact_is_not_taken_by_a_later_flight(self):
        # GPT re-review: a shield impact, ten seconds, then a flight on the
        # same pooled actor ending with no impact of its own said "port shields".
        self.at(0, 'M=require("combat"); M.torpedo_sound(torp("A", true), v(true), v(true))')
        self.at(10, 'M.torpedo_end(torp("A", true), v(true), v(3))')
        self.assertEqual(self.said(), ["Torpedo hit, port"])

    def test_another_flights_flush_keeps_a_late_pair(self):
        # GPT re-review: A's flush at 400 ms threw away B's impact at 410 ms.
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(0))')
        self.at(0.39, 'M.torpedo_end(torp("B", true), v(true), v(3))')
        self.at(0.41, 'M.torpedo_sound(torp("B", true), v(true), v(true))')
        self.assertEqual(self.said(), ["Torpedo hit, bow", "Torpedo hit, port shields"])

    def test_another_flights_flush_keeps_a_late_pair_impact_first(self):
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(0))')
        self.at(0.39, 'M.torpedo_sound(torp("B", true), v(true), v(false))')
        self.at(0.41, 'M.torpedo_end(torp("B", true), v(true), v(3))')
        self.assertEqual(self.said(), ["Torpedo hit, bow", "Torpedo hit, port hull"])

    def test_volley_ending_together_is_one_line(self):
        # Pins the grouping the per-flight wait must keep.
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", false), v(true), v(2))')
        self.at(0, 'M.torpedo_sound(torp("A", false), v(true), v(true))')
        self.at(0.1, 'M.torpedo_end(torp("B", false), v(true), v(2))')
        self.at(0.1, 'M.torpedo_sound(torp("B", false), v(true), v(true))')
        self.assertEqual(self.said(), ["2 enemy torpedoes hit, aft shields"])

    def test_next_flights_impact_on_the_same_actor_is_not_taken(self):
        # GPT round 3: flight A ended with no impact; the pooled actor flew
        # again as B, whose shield impact came just before B's end. A was
        # said as "bow shields" and B as "port".
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("P", true), v(true), v(0))')
        self.at(0.2, 'M.torpedo_launch(torp("P", true))')
        self.at(0.3, 'M.torpedo_sound(torp("P", true), v(true), v(true))')
        self.at(0.32, 'M.torpedo_end(torp("P", true), v(true), v(3))')
        # Both done by A's flush: one line, each flight with its own place.
        self.assertEqual(self.said(), ["Torpedo hit, bow. Torpedo hit, port shields"])

    def test_impact_after_the_flights_own_wait_is_not_paired(self):
        # GPT round 3: whether a late impact paired depended on another
        # flight's flush. Past the flight's own wait it is never paired.
        # B's impact 398 ms after B's end is inside B's own wait, but A's
        # flush at 400 ms took B early and dropped it.
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(0))')
        self.at(0.005, 'M.torpedo_end(torp("B", true), v(true), v(2))')
        self.at(0.403, 'M.torpedo_sound(torp("B", true), v(true), v(true))')
        self.assertEqual(self.said(), ["Torpedo hit, bow", "Torpedo hit, aft shields"])

    def test_impact_past_the_flights_own_wait_is_dropped(self):
        # Negative twin: past its own 400 ms the flight is said without it.
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("B", true), v(true), v(2))')
        self.lua.execute("run_until(0.45)")
        self.at(0.45, 'M.torpedo_sound(torp("B", true), v(true), v(true))')
        self.assertEqual(self.said(), ["Torpedo hit, aft"])

    def test_impact_before_a_launch_is_not_kept_for_the_new_flight(self):
        self.at(0, 'M=require("combat"); M.torpedo_sound(torp("P", true), v(true), v(true))')
        self.at(0.3, 'M.torpedo_launch(torp("P", true))')
        self.at(0.6, 'M.torpedo_end(torp("P", true), v(true), v(3))')
        self.assertEqual(self.said(), ["Torpedo hit, port"])

    def test_impact_just_inside_the_wait_after_anothers_flush(self):
        # GPT round 5: B ended 2 ms after A and its shield impact came when
        # B was 399 ms old; the 2 ms slack let A's flush take B first.
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(0))')
        self.at(0.002, 'M.torpedo_end(torp("B", true), v(true), v(2))')
        self.at(0.401, 'M.torpedo_sound(torp("B", true), v(true), v(true))')
        self.assertEqual(self.said(), ["Torpedo hit, bow", "Torpedo hit, aft shields"])

    def test_second_flight_said_at_its_own_deadline(self):
        # GPT round 4: two unpaired hits 5 ms apart; the second waited for
        # a full new 400 ms (said at 800 ms, ready at 405).
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(0))')
        self.at(0.005, 'M.torpedo_end(torp("B", true), v(true), v(2))')
        self.lua.execute("run_until(0.45)")
        self.assertEqual(list(self.g.said.values()), ["Torpedo hit, bow", "Torpedo hit, aft"])

    def test_unpaired_hit_is_said_after_its_wait(self):
        self.at(0, 'M=require("combat"); M.torpedo_end(torp("A", true), v(true), v(1))')
        self.lua.execute("run_until(0.3)")
        self.assertEqual(list(self.g.said.values()), [])
        self.assertEqual(self.said(), ["Torpedo hit, starboard"])


@unittest.skipIf(lupa is None, "lupa not installed")
class TorpedoLineLanguageTests(unittest.TestCase):
    """The side comes before or after "shields" as each language has it."""

    def line_in(self, culture, result):
        lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua.execute('os.setlocale("C", "ctype")')
        lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        lua.execute(STUBS)
        lua.execute(
            'local real = StaticFindObject; StaticFindObject = function(p) '
            'if tostring(p):find("KismetInternationalizationLibrary") then return { GetCurrentCulture = function() '
            'return { ToString = function() return "%s" end } end } end return real and real(p) end' % culture)
        lua.execute('package.preload["tr"] = nil; package.loaded["tr"] = nil; print = function() end')
        M = lua.execute("return (require('combat'))")
        tr = lua.execute("return (require('tr'))")
        t = lua.table_from([lua.table_from(result)])
        return tr.apply(M.torpedo_lines(t))

    def test_french_puts_shields_first(self):
        self.assertEqual(self.line_in("fr", {"own": True, "hit": True, "section": 3, "shield": True}),
                         "Torpille au but, boucliers bâbord")

    def test_japanese_keeps_its_comma(self):
        # GPT re-review: the bare "Torpedo hit" template matched first and
        # left the English ", " in Japanese and Chinese.
        for culture in ("ja", "zh-Hans"):
            line = self.line_in(culture, {"own": True, "hit": True, "section": 3, "shield": True})
            self.assertNotIn(", ", line, culture)
            self.assertNotIn("Torpedo", line, culture)

    def test_english_unchanged(self):
        self.assertEqual(self.line_in("en", {"own": True, "hit": True, "section": 3, "shield": True}),
                         "Torpedo hit, port shields")


if __name__ == "__main__":
    unittest.main()
