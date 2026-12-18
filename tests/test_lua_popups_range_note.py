"""popups.lua: "Out of Range" names the target and distance of each refusal.

The game reuses one error toast for every refusal. GPT re-review
(2026-12-17): an UpdateText on the still-open toast (a second refusal after
Tab moved the target from A to B) kept A's note, and the unchanged text could
then hide B's refusal. The note is kept for rereads of one showing and worked
out again when the game shows or updates the toast (M.error_toast_seq moved).
Runs the real popups.lua under lupa with combat.out_of_range_note stubbed.
"""
import unittest

from tests.test_lua_event_repeat import SCRIPTS, STUBS, lupa

COMBAT = r"""
target = "A"
capture_fails = false
package.preload["combat"] = function() return {
    range_snapshot = function()
        if capture_fails then error("lookup failed") end
        return { name = target, words = "3000 away" }
    end,
    out_of_range_note = function(text, snap)
        if not text:find("Out of Range", 1, true) then return nil end
        if snap then return snap.name .. ", " .. snap.words end
        return target .. ", 3000 away"
    end } end
"""

TOAST = "/Engine/Transient.GameEngine.Widget WBP_Toast_Error_C_2"


@unittest.skipIf(lupa is None, "lupa not installed")
class RangeNoteTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(COMBAT)
        self.M = self.lua.execute("return (require('popups'))")
        self.g = self.lua.globals()

    def note(self, text="Out of Range"):
        return self.M.with_range_note(TOAST, text)

    def test_first_refusal_names_the_target(self):
        self.M.error_toast_seq = 1
        self.assertEqual(self.note(), "Out of Range. A, 3000 away")

    def test_reread_of_one_showing_keeps_its_words(self):
        # Negative twin: within one showing the note does not follow Tab.
        self.M.error_toast_seq = 1
        self.note()
        self.g.target = "B"
        self.assertEqual(self.note(), "Out of Range. A, 3000 away")

    def test_update_of_the_open_toast_names_the_new_target(self):
        self.M.error_toast_seq = 1
        self.note()
        self.g.target = "B"
        self.M.error_toast_shown(TOAST)   # the game's UpdateText on the same toast
        self.assertEqual(self.note(), "Out of Range. B, 3000 away")

    def test_refusal_names_the_target_when_the_game_showed_it(self):
        # GPT round 3: a second refusal against B on the reused toast, then
        # Tab to C during the 400 ms before the read: "C, 3000 away" was said.
        self.M.error_toast_seq = 1
        self.note()
        self.g.target = "B"
        self.M.error_toast_shown(TOAST)      # the game's UpdateText, target B
        self.g.target = "C"                  # Tab before the read
        self.assertEqual(self.note(), "Out of Range. B, 3000 away")

    def test_another_error_toast_does_not_lose_the_snapshot(self):
        # GPT round 4: a different error toast updating moved the global
        # count, B's snapshot was discarded and the live read named C.
        self.g.target = "B"
        self.M.error_toast_shown(TOAST)
        self.M.error_toast_shown("/Engine/Transient.GameEngine.Widget WBP_Toast_Error_C_7")
        self.g.target = "C"
        self.assertEqual(self.note(), "Out of Range. B, 3000 away")

    def test_failed_capture_says_only_out_of_range(self):
        # GPT round 4: no snapshot, then a live read after Tab named C.
        self.g.target = "B"
        self.g.capture_fails = True
        self.M.error_toast_shown(TOAST)
        self.g.target = "C"
        self.assertEqual(self.note(), "Out of Range")

    def test_closed_toast_does_not_keep_its_snapshot(self):
        # GPT round 5: a refusal against A, the toast closed, Tab to B, and
        # a new showing at the same path with no hooked event said "A".
        self.g.target = "A"
        self.M.error_toast_shown(TOAST)
        self.note()
        self.M.range_toast_closed(TOAST)     # what the close handler calls
        self.g.target = "B"
        self.assertEqual(self.note(), "Out of Range. B, 3000 away")

    def test_other_toasts_unchanged(self):
        self.assertEqual(self.M.with_range_note("/Engine/Transient.X WBP_Toast_Receive_C_1", "Out of Range"),
                         "Out of Range")


if __name__ == "__main__":
    unittest.main()
