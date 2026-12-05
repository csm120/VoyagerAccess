"""focus.lua path_before_key: quick Downs no longer say an item twice.

Casey's play, 2026-12-05 07:52: on the main menu, quick Downs said "LOAD
MANUAL SAVE, 3 of 5" twice, both interrupting, a tick apart; 0.4.17's
pause menu did the same on three quick Downs. The game moved focus for the
second Down before the mod read that key. The move came within 0.5 s of the
first Down, so path_before_key took it for the first Down's move (by_prev),
said "focus was not moved", and the look after the key said the item again.
When the first Down had already had its own move (one after it was read, or
one it claimed), the new move belongs to the new key.
GPT and Fable reviews, 2026-12-05: a first fix looked back 0.15 s before the
previous key, so on three presses 0.12 s apart the first key's move counted
as the second's and the third Down claimed the second's move (a silent list
end). Moves go through note_move, as poll records them.
Runs the real focus.lua under lupa.
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

SETUP = r"""
clock = 100
os.clock = function() return clock end
keys_stub = { key_count = 0, key_at = -100, prev_key_at = -100, on = function() end }
package.loaded["keys"] = keys_stub
function key(t) clock = t; keys_stub.prev_key_at, keys_stub.key_at = keys_stub.key_at, t; keys_stub.key_count = keys_stub.key_count + 1 end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class QuickDownTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(SETUP)
        self.M = self.lua.execute("return (require('focus'))")
        self.find = self.lua.execute("""
            local M = ...
            return function(name)
                local seen, found = {}, nil
                local function scan(f)
                    if seen[f] or found then return end
                    seen[f] = true
                    for i = 1, 255 do
                        local n, v = debug.getupvalue(f, i)
                        if n == nil then break end
                        if n == name and type(v) == "function" then found = v return end
                        if type(v) == "function" then scan(v) end
                    end
                end
                for _, f in pairs(M) do if type(f) == "function" then scan(f) end end
                return found
            end
        """, self.M)
        self.note_move = self.find("note_move")
        self.assertIsNotNone(self.note_move)

    def move(self, t, frm, to, by_input=True):
        self.lua.execute(f"clock = {t}")
        self.note_move(frm, to, by_input)

    def key(self, t):
        self.lua.execute(f"key({t})")
        return self.M.path_before_key()

    def test_second_quick_down_is_its_own_move(self):
        # Down 1 read at 100.0 moved AUTOSAVE -> MANUAL at 100.02. The game
        # moved MANUAL -> RESTART at 100.29 for Down 2, read at 100.30.
        self.key(100.0)
        self.move(100.02, "AUTOSAVE", "MANUAL")
        self.move(100.29, "MANUAL", "RESTART")
        self.assertEqual(self.key(100.30), "MANUAL")

    # Negative twins.
    def test_previous_key_without_its_move_keeps_it(self):
        # Down 1's move came late, found only by the look after the next
        # input: it is Down 1's, as before (Fable review, 2026-11-29).
        self.move(99.0, "CONTINUE", "AUTOSAVE")
        self.key(100.0)
        self.move(100.29, "AUTOSAVE", "MANUAL")
        self.assertEqual(self.key(100.30), "MANUAL")

    def test_three_fast_presses_third_does_not_take_the_second_move(self):
        # GPT and Fable: keys 0.12 s apart, each move after its own key.
        self.key(100.0)
        self.move(100.02, "A", "B")
        self.assertEqual(self.key(100.12), "B")
        self.move(100.20, "B", "C")
        self.assertEqual(self.key(100.24), "C")

    def test_enter_that_moved_twice_keeps_down_at_the_end(self):
        # Fable re-review: Enter (no arrow, never asks) moved focus to X,
        # then the game moved it on to Y; Down read 0.01 s later at the list
        # end. The second move is Enter's, and Down found focus on Y.
        self.lua.execute("key(100.0)")   # Enter: path_before_key not asked
        self.move(100.02, "W", "X")
        self.move(100.29, "X", "Y")
        self.assertEqual(self.key(100.30), "Y")

    def test_same_key_asking_twice_gets_one_answer(self):
        # Down asks for the briefing step, the choice step and say_if_alone.
        self.key(100.0)
        self.move(100.02, "AUTOSAVE", "MANUAL")
        self.move(100.29, "MANUAL", "RESTART")
        self.assertEqual(self.key(100.30), "MANUAL")
        self.assertEqual(self.M.path_before_key(), "MANUAL")
        self.assertEqual(self.M.path_before_key(), "MANUAL")

    def test_early_move_claimed_by_its_key_counts(self):
        # Down 1's own move came 0.01 s before it was read, and Down 1 took
        # it; Down 2's early move is then Down 2's.
        self.move(99.99, "AUTOSAVE", "MANUAL", by_input=False)
        self.assertEqual(self.key(100.0), "AUTOSAVE")
        self.move(100.29, "MANUAL", "RESTART")
        self.assertEqual(self.key(100.30), "MANUAL")
        # Asked again by the same Down (the owner kept on the move).
        self.assertEqual(self.M.path_before_key(), "MANUAL")


if __name__ == "__main__":
    unittest.main()
