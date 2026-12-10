"""popups.lua: a personal log's text is read when the game plays no recording.

Since 2026-10-15 the mod read only a log's header and tab, because the game
plays the officer reading the log (Casey: "the personal log has audio").
Patch 2.3's Year of Hell logs have no recordings (7 log data assets added,
no PersonalLogs waves), and Captain Annorax's log was heard as its title only
(VM, 2026-12-09). Casey (2026-12-09): read the text when no recording plays.
The game starts one through the log widget's StartVoiceOver (a Blueprint
event, hooked); log_voice_state decides from when the log (or its tab) was
shown and when a recording last started for it. Runs the real popups.lua
under lupa.
"""
import unittest

from tests.test_lua_crew_loss_rooms import SCRIPTS, STUBS, lupa


@unittest.skipIf(lupa is None, "lupa not installed")
class LogVoiceTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('popups'))")

    def state(self, shown, voiced, now, hooked=True):
        return self.M.log_voice_state(shown, voiced, now, hooked)

    def test_no_recording_after_the_wait_is_silent(self):
        self.assertEqual(self.state(10.0, None, 11.5), "silent")

    def test_recording_started_with_the_log_is_voiced(self):
        # Negative twin: a recording started just before or after the log
        # was read keeps the text unsaid.
        self.assertEqual(self.state(10.0, 10.2, 11.5), "voiced")
        self.assertEqual(self.state(10.0, 9.6, 11.5), "voiced")

    def test_unknown_before_the_wait(self):
        self.assertIsNone(self.state(10.0, None, 10.3))

    def test_old_recording_of_a_reused_window_does_not_count(self):
        self.assertEqual(self.state(100.0, 20.0, 101.5), "silent")

    # VM, 2026-12-09: the Annorax log's text starts with its header, so
    # "Captain Annorax, personal log." was said twice.
    def test_body_drops_a_leading_header(self):
        self.assertEqual(self.M.log_body_text("Captain Annorax, personal log.",
                                              "Captain Annorax, personal log. Day 73,036."), "Day 73,036.")

    def test_body_without_the_header_is_kept(self):
        # Negative twin.
        self.assertEqual(self.M.log_body_text("Personal Log, Tuvok", "The crew adapts."), "The crew adapts.")

    def test_without_the_hook_the_old_rule_stays(self):
        # The game's event could not be hooked: nothing can tell, so the
        # text stays unsaid as before.
        self.assertEqual(self.state(10.0, None, 11.5, False), "voiced")


if __name__ == "__main__":
    unittest.main()
