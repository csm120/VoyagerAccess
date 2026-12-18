"""focus.lua: battle setup slots wait for "Prepare for combat", once per opening.

Casey's play, 2026-12-17: the battle setup was silent; the slot hold waited
again every 2 s. Now one 2 s wait per setup, then the slot is said (the
"waiver"). GPT re-review (2026-12-17): losing focus entirely returned before
the waiver was cleared, so a later setup with the same widget path spoke its
slot before its introduction, and a wait started in one opening could fire
in the next. M.prep_gate is the decision the focus poll makes. Runs the real
focus.lua under lupa.
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

SETUP = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_1.WBP_SpaceCombat_C_1.WidgetTree_1.HeroLoadout"
SLOT = SETUP + ".WidgetTree_2.Slot_1"

FLOW = r"""
pending = true
list_open = false
package.preload["hotkeys"] = function() return setmetatable({ open = function() return list_open end },
    { __index = function() return function() end end }) end
for _, m in ipairs({ "whatsnew", "resources", "credits", "ship", "techtree" }) do
    package.preload[m] = function() return setmetatable({ open = function() return false end, list_open = function() return false end },
        { __index = function() return function() end end }) end
end
package.preload["awaymission"] = function()
    return setmetatable({ combat_prep_pending = function() return pending end },
        { __index = function() return function() end end })
end
timers = {}
function ExecuteInGameThreadWithDelay(ms, fn) timers[#timers + 1] = fn end
function fire() local t = timers timers = {} for _, f in ipairs(t) do f() end end
focused = nil
reannounced = 0
function get_focus() return focused end
function reannounce() reannounced = reannounced + 1 end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class PrepHoldTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(FLOW)
        self.lua.execute("print = function() end")
        self.M = self.lua.execute("return (require('focus'))")
        self.g = self.lua.globals()

    def gate(self, path):
        self.g.focused = path
        return self.M.prep_gate(path, self.g.get_focus, self.g.reannounce)

    def test_slot_held_then_said_after_the_wait(self):
        self.assertTrue(self.gate(SLOT))
        self.lua.execute("fire()")
        self.assertEqual(self.g.reannounced, 1)
        self.assertFalse(self.gate(SLOT))     # waived for this opening

    def test_left_the_setup_before_the_wait_says_nothing(self):
        self.assertTrue(self.gate(SLOT))
        self.gate("/Engine/Transient.Other.Button")
        self.lua.execute("fire()")
        self.assertEqual(self.g.reannounced, 0)

    def test_focus_lost_then_a_new_setup_is_held_again(self):
        # GPT re-review: with no focus at all the waiver was kept.
        self.gate(SLOT)
        self.lua.execute("fire()")
        self.gate(None)
        self.assertTrue(self.gate(SLOT))

    def test_old_wait_does_not_fire_in_the_next_opening(self):
        # GPT re-review: the first opening's timer said the second's slot
        # at once, before its introduction had 2 s.
        self.gate(SLOT)
        old = self.lua.execute("local t = timers timers = {} return t")
        self.gate(None)
        self.assertTrue(self.gate(SLOT))      # the next opening starts its own wait
        self.lua.execute("local old = ... for _, f in ipairs(old) do f() end", old)
        self.assertEqual(self.g.reannounced, 0)
        self.lua.execute("fire()")
        self.assertEqual(self.g.reannounced, 1)

    def test_key_list_open_when_the_wait_ends_still_forgets_the_slot(self):
        # Opus round 5: with Ctrl+F1's list open at the wait's end, the
        # opening is waived and current cleared (reannounce), so the list's
        # close restores focus and says the slot; reannounce's own look
        # returns at the poll's mod list check and says nothing over it.
        self.assertTrue(self.gate(SLOT))
        self.g.list_open = True
        self.lua.execute("fire()")
        self.assertEqual(self.g.reannounced, 1)
        self.assertFalse(self.gate(SLOT))   # waived: the slot is not held again

    def test_reading_said_nothing_held(self):
        self.g.pending = False
        self.assertFalse(self.gate(SLOT))


if __name__ == "__main__":
    unittest.main()
