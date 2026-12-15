"""A mod window list not said yet neither presses nor keeps the arrows.

GPT review of 0.4.29, 2026-12-15:
1. A conversation's options as a mod window list, the first one still
   waiting to be said: Enter clicked it with no speech. Enter now says it.
2. Trial Results (WBP_SandboxSectorResult_C) waiting for the game's own
   focus: once the game had focused a hero, Down still stepped the list
   ("Borg nanites 0", then the hero) and Enter clicked the resource entry.
   The list is dropped as soon as real focus is there.
Runs the real focus.lua under lupa (virtual_enter, virtual_active).
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
said = {}
clicked = {}
local nop = setmetatable({}, { __index = function() return function() end end })
for _, m in ipairs({ "crumb", "keys", "ship", "construction", "text", "hints", "tr" }) do
    package.preload[m] = function() return nop end
end
package.preload["speech"] = function()
    return setmetatable({ say = function(t) said[#said + 1] = t end }, { __index = function() return function() end end })
end
package.preload["screen"] = function()
    return setmetatable({ shown = function() return true end }, { __index = function() return function() end end })
end
package.preload["popups"] = function()
    return setmetatable({ SAVE_WARNINGS = {}, ROOM_WARNINGS = {} }, { __index = function() return function() end end })
end
package.preload["dialogue"] = function()
    return setmetatable({ is_choice = function() return false end, active = function() return false end }, { __index = function() return function() end end })
end
button = setmetatable({}, { __index = function(_, k)
    if k == "IsValid" then return function() return true end end
    return function() clicked[#clicked + 1] = k end
end })
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return button end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""

G = "/Engine/Transient.GameEngine_1:BP_STVGameInstance_C_2."
CHOICE_WINDOW = G + "WBP_MultipleChoiceWidget_C_3"
CHOICE = CHOICE_WINDOW + ".WidgetTree_4.WBP_MultipleChoice_Button_C_5"
RESULT = G + "WBP_SandboxSectorResult_C_7"
NANITES = RESULT + ".WidgetTree_8.ResourceButton"


@unittest.skipIf(lupa is None, "lupa not installed")
class VirtualUnsaidTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('focus'))")
        self.set = self.lua.eval("""function(fn, name, value)
            local i = 1
            while true do
                local n = debug.getupvalue(fn, i)
                if n == nil then error(name .. " not found") end
                if n == name then debug.setupvalue(fn, i, value) return end
                i = i + 1
            end
        end""")

    def virtual(self, window, path, unsaid, wait):
        v = self.lua.eval("function(w, p, u, t) return { window = w, buttons = { p }, index = 1, unsaid = u, wait_until = t } end")(window, path, unsaid, wait)
        self.set(self.M.virtual_active, "virtual", v)
        return v

    def test_enter_on_an_unsaid_choice_says_it(self):
        self.virtual(CHOICE_WINDOW, CHOICE, True, None)
        say_virtual = self.lua.eval("""function(fn)
            local i = 1
            while true do
                local n, v = debug.getupvalue(fn, i)
                if n == nil then error("say_virtual not found") end
                if n == "say_virtual" then return v end
                i = i + 1
            end
        end""")(self.M.virtual_enter)
        self.set(say_virtual, "label_for", self.lua.eval('function() return "Accept the mission" end'))
        self.M.virtual_enter()
        # GetClass is a read (the look after it); nothing else was called.
        calls = list(self.lua.eval("clicked").values())
        self.assertEqual([c for c in calls if c != "GetClass"], [])
        said = " ".join(str(v) for v in self.lua.eval("said").values())
        self.assertIn("Accept the mission", said)

    def test_focus_found_after_an_early_enter_drops_the_list(self):
        # GPT review round 3: an early Enter said the list's item (unsaid
        # cleared), then the game focused a hero; the list kept the keys.
        self.virtual(RESULT, NANITES, None, 999.0)
        self.set(self.M.virtual_active, "focused_button", self.lua.eval("function() return button end"))
        self.assertFalse(self.M.virtual_active())
        self.assertIsNotNone(self.M.focus_found_key)

    def test_enter_inside_the_wait_says_nothing_yet(self):
        # GPT final review: Enter in Trial Results' wait said "Borg nanites
        # 0" and then the hero.
        self.virtual(RESULT, NANITES, True, self.lua.eval("os.clock()") + 5)
        self.M.virtual_enter()
        self.assertEqual(len(self.lua.eval("said")), 0)
        self.assertEqual(len(self.lua.eval("clicked")), 0)

    def test_enter_after_the_wait_says_the_list(self):
        # Negative twin: past the wait with no focus from the game.
        self.virtual(RESULT, NANITES, True, self.lua.eval("os.clock()") - 1)
        say_virtual = self.lua.eval("""function(fn)
            local i = 1
            while true do
                local n, v = debug.getupvalue(fn, i)
                if n == nil then error("say_virtual not found") end
                if n == "say_virtual" then return v end
                i = i + 1
            end
        end""")(self.M.virtual_enter)
        self.set(say_virtual, "label_for", self.lua.eval('function() return "Borg nanites 0" end'))
        self.M.virtual_enter()
        said = " ".join(str(v) for v in self.lua.eval("said").values())
        self.assertIn("Borg nanites 0", said)

    def test_enter_on_a_said_choice_clicks(self):
        # Negative twin.
        self.virtual(CHOICE_WINDOW, CHOICE, None, None)
        self.M.virtual_enter()
        self.assertGreater(len(self.lua.eval("clicked")), 0)

    def test_real_focus_during_the_wait_drops_the_list(self):
        self.virtual(RESULT, NANITES, True, 999.0)
        self.set(self.M.virtual_active, "focused_button", self.lua.eval("function() return button end"))
        self.assertFalse(self.M.virtual_active())

    def test_no_real_focus_keeps_the_list(self):
        # Negative twin.
        self.virtual(RESULT, NANITES, True, 999.0)
        self.set(self.M.virtual_active, "focused_button", self.lua.eval("function() return nil end"))
        self.assertTrue(self.M.virtual_active())


if __name__ == "__main__":
    unittest.main()
