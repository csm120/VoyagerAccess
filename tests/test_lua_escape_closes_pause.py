"""focus.lua: an Escape the game took to close the pause menu still says the view.

Casey's play, 2026-12-01 17:12:47: Escape closed the pause menu about a
second after it opened, and nothing was said; view_after_pause left no log
line at all, so the Escape handler never asked for it. The game closes the
menu before the mod reads the key, and the focus look after that input had
already moved focus off the menu: neither "menu up" nor "focus on its
button" was true. Runs the real focus.lua under lupa (escape_closes_pause,
the decision only).
"""
import unittest

from tests.test_lua_pause_fallback import SCRIPTS, STUBS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class EscapeClosesPauseTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")

    def decide(self, **s):
        t = self.lua.table_from(s)
        return self.M.escape_closes_pause(t)

    def test_menu_up(self):
        self.assertTrue(self.decide(up=True))

    def test_focus_on_its_button(self):
        self.assertTrue(self.decide(current_on_pause=True))

    def test_focus_just_moved_off_the_menu(self):
        # The 17:12:47 case: menu gone, focus already moved off it.
        self.assertTrue(self.decide(moved_from_pause=True, moved_age=0.2))

    def test_old_move_off_the_menu_does_not_count(self):
        # Negative twin: the menu closed long ago; this Escape opens it.
        self.assertFalse(self.decide(moved_from_pause=True, moved_age=5))

    def test_move_already_answered_by_the_last_key(self):
        # Reviews, 2026-12-01: Enter on Resume said the view; Escape within a
        # second (closing a room, or opening the menu again) must not say it
        # again from the same move.
        self.assertFalse(self.decide(moved_from_pause=True, moved_age=0.4, handled=True))

    def test_menu_up_wins_over_handled(self):
        self.assertTrue(self.decide(up=True, handled=True))

    def test_nothing_to_do_with_the_menu(self):
        self.assertFalse(self.decide())


if __name__ == "__main__":
    unittest.main()
