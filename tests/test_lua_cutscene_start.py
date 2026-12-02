"""dialogue.lua: a cutscene that starts after Enter is said once.

Casey's play, 2026-12-01: four times an Enter on a conversation's last line
(or a choice) went into a cutscene and nothing was said; he guessed
Shift+Enter once. focus.lua said "Cutscene. Shift+Enter skips it." only on
an Enter pressed during the cutscene. Runs the real dialogue.lua under lupa
with the input subsystem stubbed.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
said = {}
delayed = {}
package.preload["tr"] = function()
    return { line = function(s) return s end, word = function(s) return s end, fill = function(s) return s end }
end
package.preload["speech"] = function()
    local function add(t) said[#said + 1] = t end
    return setmetatable({ say = add, say_story = add, say_long = add },
        { __index = function() return function() end end })
end
package.preload["keys"] = function() return { key_count = 0 } end
package.preload["text"] = function() return { prep = function(s) return s end } end
package.preload["screen"] = function() return { shown = function() return false end } end
package.preload["crumb"] = function() return setmetatable({}, { __index = function() return function() end end }) end
cutscene = false
ctx = { GetFName = function() return { ToString = function() return "IMC_Cutscene" end } end }
sub = { IsValid = function() return true end,
        GetFullName = function() return "EnhancedInputLocalPlayerSubsystem /Engine/Transient.X" end,
        HasMappingContext = function() return cutscene end }
function FindAllOf(cls)
    if cls == "InputMappingContext" then return { ctx } end
    if cls == "EnhancedInputLocalPlayerSubsystem" then return { sub } end
    return {}
end
function FindFirstOf(cls) if cls == "EnhancedInputLocalPlayerSubsystem" then return sub end end
function StaticFindObject() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = fn end
function LoopAsync() end
function step()
    local d = delayed
    delayed = {}
    for _, fn in ipairs(d) do fn() end
    return #d
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class CutsceneStartTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('dialogue'))")
        self.lua.execute("require('dialogue').active = function() return nil end")

    def said(self):
        return list(self.lua.eval("said").values())

    def test_cutscene_after_enter_is_said_once(self):
        self.M.watch_cutscene()
        self.lua.execute("step()")          # 0.5 s: not yet
        self.assertEqual(self.said(), [])
        self.lua.execute("cutscene = true")
        for _ in range(12):
            self.lua.execute("step()")
        self.assertEqual(self.said(), ["Cutscene. Shift+Enter skips it."])

    def test_no_cutscene_says_nothing_and_stops(self):
        # Negative twin: no cutscene within the watch, nothing said, and the
        # watch ends on its own (no look left after its budget).
        self.M.watch_cutscene()
        n = 0
        while self.lua.eval("step()") > 0 and n < 50:
            n += 1
        self.assertEqual(self.said(), [])
        self.assertLess(n, 50)

    def run_looks(self, n=12):
        for _ in range(n):
            self.lua.execute("step()")

    def test_another_key_does_not_end_the_watch(self):
        # Reviews, 2026-12-01: an arrow or R pressed while waiting for the
        # cutscene (the Kazon one began about 4 s after the choice) made it
        # silent again. Only a newer Enter replaces the watch.
        self.M.watch_cutscene()
        self.lua.execute("require('keys').key_count = 1; cutscene = true")
        self.run_looks()
        self.assertEqual(self.said(), ["Cutscene. Shift+Enter skips it."])

    def test_newer_enter_replaces_the_watch(self):
        self.M.watch_cutscene()
        self.M.watch_cutscene()
        self.lua.execute("cutscene = true")
        self.run_looks()
        self.assertEqual(self.said(), ["Cutscene. Shift+Enter skips it."])

    def test_not_over_a_conversation(self):
        self.lua.execute("require('dialogue').active = function() return {} end; cutscene = true")
        self.M.watch_cutscene()
        self.run_looks()
        self.assertEqual(self.said(), [])

    def test_already_playing_at_enter_not_said_by_the_watch(self):
        # An Enter during a cutscene, or with the cutscene input left over
        # from one: focus.lua's own line covers the first; the second is
        # not a new cutscene (Fable review, 2026-12-01).
        self.lua.execute("cutscene = true")
        self.M.watch_cutscene()
        self.run_looks()
        self.assertEqual(self.said(), [])

    def test_a_blip_is_not_a_cutscene(self):
        # Two looks in a row are needed: one look with the input applied
        # and then gone says nothing.
        self.M.watch_cutscene()
        self.lua.execute("step(); cutscene = true; step(); cutscene = false")
        self.run_looks()
        self.assertEqual(self.said(), [])

    def test_a_failed_look_does_not_end_the_watch(self):
        # GPT review, 2026-12-01: one error in a look ended the whole watch.
        self.lua.execute("""
            local real = sub.HasMappingContext
            local fails = 1
            sub.HasMappingContext = function(...)
                if fails > 0 then fails = fails - 1; error("lookup failed") end
                return real(...)
            end
            cutscene = true
        """)
        self.lua.execute("cutscene = false")
        self.M.watch_cutscene()
        self.lua.execute("step(); cutscene = true")
        self.run_looks()
        self.assertEqual(self.said(), ["Cutscene. Shift+Enter skips it."])

    def test_second_cutscene_soon_after_is_said(self):
        # Fable review, 2026-12-01: a 10 s rule silenced a second cutscene.
        self.M.watch_cutscene()
        self.lua.execute("cutscene = true")
        self.run_looks()
        self.lua.execute("cutscene = false")
        self.M.watch_cutscene()
        self.lua.execute("step(); cutscene = true")
        self.run_looks()
        self.assertEqual(self.said(), ["Cutscene. Shift+Enter skips it."] * 2)

    def test_recently_said_for_the_enter_line(self):
        self.assertFalse(self.M.cutscene_recently_said())
        self.M.watch_cutscene()
        self.lua.execute("cutscene = true")
        self.run_looks()
        self.assertTrue(self.M.cutscene_recently_said())

if __name__ == "__main__":
    unittest.main()
