"""rooms.lua: a room window's description is said after its focused button.

Casey's play, 2026-12-04: opening the damaged Observation Lounge said the
name, the whole description ("A social hub for the crew ... Reduces maximum
HULL by -30.") and only then "Repair, 1 of 3. Not possible: missing
resources." He chose (option 1, every room): name, level and state, then the
button, then the description, so any key cuts the description off. R still
reads the whole window. Runs the real rooms.lua under lupa with speech and
keys stubbed; the window reading itself needs the game (VM).
"""
import unittest

from tests.test_lua_shuttle_building import SCRIPTS, STUBS, lupa

SPEECH = r"""
said = {}
key_n = 0
delayed = {}
package.preload["speech"] = function()
    return { say = function(t, i) said[#said + 1] = (i and "I|" or "Q|") .. t end }
end
package.preload["keys"] = function()
    return setmetatable({}, { __index = function(_, k) if k == "key_count" then return key_n end end })
end
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = fn end
"""

DESC = "A social hub for the crew. Raises MORALE by +6 per CYCLE."
PATH = "/Engine/Transient.GameEngine.WBP_RoomManagementV2_C_1"


@unittest.skipIf(lupa is None, "lupa not installed")
class DescriptionLastTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(SPEECH)
        self.M = self.lua.execute("return (require('rooms'))")
        self.g = self.lua.globals()

    def said(self):
        return list(self.g.said.values())

    def test_description_follows_the_button(self):
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.assertEqual(self.said(), [])          # nothing before the button
        self.M.say_held_description()              # focus said the button
        self.assertEqual(self.said(), ["Q|" + DESC])
        self.M.say_held_description()              # the next button: not again
        self.assertEqual(self.said(), ["Q|" + DESC])

    def test_a_key_before_the_button_drops_it(self):
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.g.key_n = 1
        self.M.say_held_description()
        self.assertEqual(self.said(), [])

    def test_fallback_says_it_when_no_button_is_said(self):
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        for fn in self.g.delayed.values():
            fn()
        self.assertEqual(self.said(), ["Q|" + DESC])
        self.M.say_held_description()
        self.assertEqual(self.said(), ["Q|" + DESC])

    def test_fallback_waits_past_focus_backstop(self):
        # Casey's play, 2026-12-04 16:43:09: the Repair button was found
        # only by focus.lua's 1.5 s backstop (1.67 s after the room opened),
        # and a 1.5 s fallback said the description just before it.
        self.lua.execute("delay_ms = {} function ExecuteInGameThreadWithDelay(ms, fn) delay_ms[#delay_ms + 1] = ms end")
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.assertGreaterEqual(self.g.delay_ms[1], 3000)

    def test_a_game_key_before_the_button_drops_it(self):
        # Fable review, 2026-12-04: E, T and other game keys reach keys.lua
        # as "press" lines, which do not move key_count.
        self.lua.execute("press_n = 0")
        self.lua.execute('package.loaded["keys"] = setmetatable({}, { __index = function(_, k) '
                         'if k == "key_count" then return key_n elseif k == "press_count" then return press_n end end })')
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.g.press_n = 1
        self.M.say_held_description()
        self.assertEqual(self.said(), [])

    def test_a_reading_without_a_description_clears_an_old_one(self):
        # Fable review, 2026-12-04: the window's path is reused; an unspoken
        # reread left the Observation Lounge's description waiting, and the
        # next room opened off its power tab said it.
        self.M.found_description(PATH, DESC)
        self.M.found_description(PATH, None)        # the next reading found none
        self.M.hold_description(PATH)
        self.M.say_held_description()
        self.assertEqual(self.said(), [])

    def test_closing_the_room_drops_it(self):
        # GPT review, 2026-12-04: the 3 s timer said it after the room closed.
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.M.room_closed(PATH)
        for fn in self.g.delayed.values():
            fn()
        self.M.say_held_description()
        self.assertEqual(self.said(), [])

    def test_once_per_opening(self):
        # GPT review: a later read whose header changed (damaged to
        # repairing) held the same description again in one opening.
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.M.say_held_description()
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.M.say_held_description()
        self.assertEqual(self.said(), ["Q|" + DESC])
        self.assertEqual(self.M.description_of(PATH), DESC)   # R's history
        # Negative twin: after the room closes, the next opening says it.
        self.M.room_closed(PATH)
        self.assertIsNone(self.M.description_of(PATH))
        self.M.found_description(PATH, DESC)
        self.M.hold_description(PATH)
        self.M.say_held_description()
        self.assertEqual(self.said(), ["Q|" + DESC, "Q|" + DESC])

    def test_held_only_when_the_window_was_spoken(self):
        # A reread that said nothing must not leave a description waiting.
        self.M.say_held_description()
        self.assertEqual(self.said(), [])
        self.M.hold_description(PATH)               # nothing found for it
        self.M.say_held_description()
        self.assertEqual(self.said(), [])


if __name__ == "__main__":
    unittest.main()
