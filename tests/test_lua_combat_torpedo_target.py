"""combat.lua: "torpedo incoming" names the subsystem it targets.

The game's IncomingTorpedoWidget (USTVTorpedoWidget: TorpedoTargetText,
TorpedoImpactDurationText) shows which subsystem an enemy torpedo targets
and its time to impact; the mod said only "torpedo incoming" (unheard
readers check, 2026-11-25). Runs the real combat.lua under lupa.
"""
import unittest

from tests.test_lua_combat_abilities import SCRIPTS, STUBS, lupa

MORE = r"""
package.loaded["screen"] = nil
package.preload["screen"] = function() return { shown = function(w) return w.visible ~= false end } end
local function txt(s, visible)
    return { visible = visible, IsValid = function() return true end,
             GetText = function() return { ToString = function() return s end } end }
end
function torpedo(visible, target, time)
    return { visible = visible, IsValid = function() return true end,
             TorpedoTargetText = txt(target, true), TorpedoImpactDurationText = txt(time, true) }
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class TorpedoTargetTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + MORE)
        self.M = self.lua.execute("return (require('combat'))")

    def test_target_and_time_when_shown(self):
        w = self.lua.eval("{ IncomingTorpedoWidget = torpedo(true, 'Shields', '6s') }")
        self.assertEqual(self.M.torpedo_details(w), "Shields, 6s")

    def test_nothing_when_the_panel_is_hidden(self):
        # Negative twin: the panel is not on screen, so nothing is added.
        w = self.lua.eval("{ IncomingTorpedoWidget = torpedo(false, 'Shields', '6s') }")
        self.assertIsNone(self.M.torpedo_details(w))


TRACK = r"""
clock = 100
os.clock = function() return clock end
package.loaded["tr"] = nil
package.preload["tr"] = function() return { word = function(w) return w end,
    fill = function(t, ...) local a = { ... }; local k = 0
        return (t:gsub("{[ns]}", function() k = k + 1; return tostring(a[k]) end)) end } end
delayed = {}
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = fn end
function ExecuteInGameThread(fn) fn() end
function run_delayed() local d = delayed; delayed = {}; for _, fn in ipairs(d) do fn() end end
function param(v) return { get = function() return v end } end
bad_param = { get = function() error("unreadable") end }
function ftext(s) return param({ ToString = function() return s end }) end
hud = { incomingTorpedo = true, Torp_Incoming = { IsValid = function() return true end } }
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class TorpedoTrackingTests(unittest.TestCase):
    """The game's own event names the target: BeginNewTracking(FText
    TargetedSubsystemName, bool bLaunchedByPlayer), a Blueprint event run on
    WBP_Torpedo_C. The live widget has no TorpedoTargetText (VM, 2026-11-28).
    Casey, 2026-12-05: add it unheard (no enemy has fired one at him, and the
    VM's Kazon would not fire). GPT and Fable reviews, 2026-12-05: a failed
    flag read stays silent, a volley at different systems names each, and the
    screen's plain line waits so the named one wins."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + MORE + TRACK)
        self.M = self.lua.execute("return (require('combat'))")
        self.lua.execute("require('combat').active = function() return true end")
        self.incoming_poll = self.lua.execute("""
            local M = ...
            local seen = {}
            local function up(fn)
                if seen[fn] then return nil end
                seen[fn] = true
                for i = 1, 255 do
                    local n, v = debug.getupvalue(fn, i)
                    if n == nil then break end
                    if n == "incoming_poll" then return v end
                    if type(v) == "function" then local r = up(v) if r then return r end end
                end
            end
            for _, f in pairs(M) do
                if type(f) == "function" then local r = up(f) if r then return r end end
            end
        """, self.M)

    def said(self):
        return list(self.lua.globals().said.values())

    def event(self, name, player=False):
        self.lua.execute("require('combat').torpedo_event(ftext(%r), param(%s))" % (name, "true" if player else "false"))

    def test_enemy_torpedo_names_its_target(self):
        self.event("Weapons")
        self.assertEqual(self.said(), ["Torpedo incoming, Weapons"])

    def test_no_target_name_says_the_plain_line(self):
        self.event("")
        self.assertEqual(self.said(), ["Torpedo incoming"])

    def test_volley_at_two_systems_names_both(self):
        self.event("Weapons")
        self.lua.execute("clock = 101")
        self.event("Shields")
        self.assertEqual(self.said(), ["Torpedo incoming, Weapons", "Torpedo incoming, Shields"])

    def test_second_torpedo_later_is_said(self):
        self.event("Weapons")
        self.lua.execute("clock = 110")
        self.event("Weapons")
        self.assertEqual(self.said(), ["Torpedo incoming, Weapons", "Torpedo incoming, Weapons"])

    def test_screen_line_waits_and_gives_way_to_the_event(self):
        self.incoming_poll(self.lua.globals().hud)
        self.assertEqual(self.said(), [])
        self.event("Weapons")
        self.lua.execute("run_delayed()")
        self.assertEqual(self.said(), ["Torpedo incoming, Weapons"])

    def test_screen_line_alone_is_said(self):
        # The fallback: no event came (the hook missing after a patch).
        self.incoming_poll(self.lua.globals().hud)
        self.lua.execute("run_delayed()")
        self.assertEqual(self.said(), ["Torpedo incoming"])

    # Negative twins.
    def test_same_target_twice_at_once_said_once(self):
        self.event("Weapons")
        self.lua.execute("clock = 101")
        self.event("Weapons")
        self.assertEqual(self.said(), ["Torpedo incoming, Weapons"])

    def test_screen_line_after_the_event_is_not_said(self):
        self.event("Weapons")
        self.incoming_poll(self.lua.globals().hud)
        self.lua.execute("run_delayed()")
        self.assertEqual(self.said(), ["Torpedo incoming, Weapons"])

    def test_own_torpedo_says_nothing(self):
        self.event("Engines", player=True)
        self.assertEqual(self.said(), [])

    def test_unreadable_flag_says_nothing(self):
        self.lua.execute("require('combat').torpedo_event(ftext('Weapons'), bad_param)")
        self.assertEqual(self.said(), [])

    def test_screen_line_not_said_after_the_battle_ended(self):
        # Fable re-review: the battle ending within the 600 ms wait.
        self.incoming_poll(self.lua.globals().hud)
        self.lua.execute("require('combat').active = function() return false end")
        self.lua.execute("run_delayed()")
        self.assertEqual(self.said(), [])

    def test_failed_hook_is_tried_a_few_times_only(self):
        # Fable re-review: a failing registration retried every poll filled
        # the log. Found by its real path through the poll's helper.
        ensure = self.lua.execute("""
            local M = ...
            local seen = {}
            local function up(fn)
                if seen[fn] then return nil end
                seen[fn] = true
                for i = 1, 255 do
                    local n, v = debug.getupvalue(fn, i)
                    if n == nil then break end
                    if n == "ensure_torpedo_hook" then return v end
                    if type(v) == "function" then local r = up(v) if r then return r end end
                end
            end
            for _, f in pairs(M) do
                if type(f) == "function" then local r = up(f) if r then return r end end
            end
        """, self.M)
        self.assertIsNotNone(ensure)
        self.lua.execute("""
            tries = 0
            RegisterHook = function(path) tries = tries + 1; hooked_path = path; error("no such function") end
            local cls = { GetFullName = function() return "WidgetBlueprintGeneratedClass /Game/CombatPrototype/Blueprints/UI/ResponsiveBodyWidgets/WBP_Torpedo.WBP_Torpedo_C" end }
            local wt = { IsValid = function() return true end, GetClass = function() return cls end }
            FindAllOf = function(c) if c == "WBP_Torpedo_C" then return { wt } end return {} end
        """)
        for _ in range(20):
            ensure()
        g = self.lua.globals()
        self.assertEqual(g.hooked_path, "/Game/CombatPrototype/Blueprints/UI/ResponsiveBodyWidgets/WBP_Torpedo.WBP_Torpedo_C:BeginNewTracking")
        self.assertLessEqual(g.tries, 5)
        self.assertGreaterEqual(g.tries, 2)

    def test_outside_a_battle_says_nothing(self):
        self.lua.execute("require('combat').active = function() return false end")
        self.event("Weapons")
        self.assertEqual(self.said(), [])


if __name__ == "__main__":
    unittest.main()
