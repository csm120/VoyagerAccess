"""A Voyager subsystem toast is said once, not again as a battle banner.

VM, 2026-11-28 (Kazon Swarm, Q Trial slot 1): one knocked-out engine said
"Subsystem Destroyed: Voyager's Engine" (popups.lua, which adds the owner)
and 0.7 s later "Subsystem Destroyed: Engine" (combat.lua's banner reader on
the same WBP_Toast_Receive_C). The banner reader skips what popups already
said by comparing with popups.last_read, but popups records the text with
the owner added, so the game's own text never matched. popups now also
keeps the game's raw text (last_raw), and the banner reader checks it when
the banner is seen and again when it would be said.

Runs the real popups.lua and the real combat.lua under lupa.
"""
import unittest

from tests.test_lua_combat_abilities import SCRIPTS, STUBS as COMBAT_STUBS, lupa
from tests.test_lua_event_repeat import STUBS as POPUP_STUBS

RAW = "Subsystem Destroyed: Engine"
OWNED = "Subsystem Destroyed: Voyager's Engine"
TOAST = "/Engine/Transient.GameEngine_1.WBP_HUD_C_1.WBP_Toast_Notification_2"

FIND_UP = r"""
function find_up(M, name)
    local seen = {}
    local function up(fn)
        if seen[fn] then return nil end
        seen[fn] = true
        for i = 1, 255 do
            local n, v = debug.getupvalue(fn, i)
            if n == nil then break end
            if n == name then return v end
            if type(v) == "function" then local r = up(v) if r then return r end end
        end
    end
    for _, f in pairs(M) do
        if type(f) == "function" then local r = up(f) if r then return r end end
    end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class PopupsKeepsRawToastTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(POPUP_STUBS + FIND_UP + r"""
            package.preload["speech"] = function() return setmetatable({}, {
                __index = function() return function() end end }) end
            package.preload["combat"] = function() return {
                destroyed_owner = function(sys) if sys == "Engine" then return "Voyager" end end } end
            package.preload["tr"] = function() return { word = function(w) return w end,
                fill = function(t, a, b) local i = 0
                    return (t:gsub("{s}", function() i = i + 1 return i == 1 and a or b end)) end } end
        """)
        self.M = self.lua.execute("return (require('popups'))")
        self.lua.execute(f"local M = ... M.text_under = function() return {RAW!r} end", self.M)

    def test_owner_said_and_raw_kept(self):
        read = self.lua.eval("find_up")(self.M, "read_window")
        self.assertIsNotNone(read)
        read(TOAST)
        self.assertEqual(self.M.last_read(TOAST), OWNED)
        self.assertEqual(self.M.last_raw(TOAST), RAW)

    def test_side_raw_kept(self):
        # Same VM run: "Voyager Shield Down: bow" from popups, then the
        # banner reader's "Voyager Shield Down: Front".
        self.lua.execute("local M = ... M.text_under = function() return 'Voyager Shield Down: Front' end", self.M)
        self.lua.eval("find_up")(self.M, "read_window")(TOAST)
        self.assertEqual(self.M.last_read(TOAST), "Voyager Shield Down: bow")
        self.assertEqual(self.M.last_raw(TOAST), "Voyager Shield Down: Front")

    def test_raw_text_expires(self):
        # A close popups never heard must not hide the same banner later.
        self.lua.execute("now = 100 os.clock = function() return now end")
        self.lua.eval("find_up")(self.M, "read_window")(TOAST)
        self.lua.execute("now = 102.5")
        self.assertEqual(self.M.last_raw(TOAST), RAW)
        self.lua.execute("now = 103.5")
        self.assertIsNone(self.M.last_raw(TOAST))


@unittest.skipIf(lupa is None, "lupa not installed")
class BannerSkipsSaidToastTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(COMBAT_STUBS + FIND_UP + r"""
            raw_said = nil
            package.loaded["popups"] = nil
            package.preload["popups"] = function() return {
                text_under = function() return banner_text end,
                last_read = function() return raw_said and "Subsystem Destroyed: Voyager's Engine" or nil end,
                last_raw = function() return raw_said end } end
            delayed = {}
            function ExecuteInGameThreadWithDelay(_, fn) delayed[#delayed + 1] = fn end
            function run_delayed() local d = delayed delayed = {} for _, fn in ipairs(d) do fn() end end
            toast = { IsValid = function() return true end,
                      GetFullName = function() return "WBP_Toast_Receive_C " .. toast_path end }
            local find = FindAllOf
            function FindAllOf(cls) if cls == "WBP_Toast_Receive_C" then return { toast } end return find(cls) end
        """)
        self.lua.execute(f"toast_path = {TOAST!r}")
        self.M = self.lua.execute("return (require('combat'))")
        self.poll = self.lua.eval("find_up")(self.M, "alert_poll")
        self.assertIsNotNone(self.poll)

    def said(self):
        return list(self.lua.globals().said.values())

    def test_toast_popups_said_is_not_a_banner(self):
        self.lua.execute(f"banner_text = {RAW!r} raw_said = {RAW!r}")
        self.poll(None)
        self.lua.eval("run_delayed")()
        self.assertEqual(self.said(), [])

    def test_popups_reading_it_after_the_banner_look(self):
        # The banner seen first, popups reading the toast before the 700 ms
        # delay is up: still said once, by popups.
        self.lua.execute(f"banner_text = {RAW!r} raw_said = nil")
        self.poll(None)
        self.lua.execute(f"raw_said = {RAW!r}")
        self.lua.eval("run_delayed")()
        self.assertEqual(self.said(), [])

    def test_a_banner_popups_did_not_say_is_said(self):
        # Negative twin: the reused toast's later banners (popups hears only
        # the first showing) are still said.
        self.lua.execute(f"banner_text = 'An enemy ship has fled combat, Captain.' raw_said = {RAW!r}")
        self.poll(None)
        self.lua.eval("run_delayed")()
        self.assertEqual(self.said(), ["An enemy ship has fled combat, Captain."])


SET_UP = r"""
function set_up(M, name, value)
    local seen = {}
    local function up(fn)
        if seen[fn] then return false end
        seen[fn] = true
        for i = 1, 255 do
            local n, v = debug.getupvalue(fn, i)
            if n == nil then break end
            if n == name then debug.setupvalue(fn, i, value) return true end
            if type(v) == "function" and up(v) then return true end
        end
        return false
    end
    for _, f in pairs(M) do
        if type(f) == "function" and up(f) then return true end
    end
    return false
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ShieldRuleOnlyForShieldBannerTests(unittest.TestCase):
    """VM, 2026-12-08 (Jabin's fleet): the Kazon Carrier surrendered 1 s
    after "Kazon Carrier, shield down: starboard", and the game's "An enemy
    ship has surrendered, Captain." was left out by the 2.5 s shield rule,
    which is meant only for "Enemy shields destroyed, Captain." (the shield
    line already says the ship and side). Nothing said the surrender."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(COMBAT_STUBS + FIND_UP + SET_UP + r"""
            package.loaded["popups"] = nil
            package.preload["popups"] = function() return {
                text_under = function() return banner_text end,
                last_read = function() return nil end,
                last_raw = function() return nil end } end
            delayed = {}
            function ExecuteInGameThreadWithDelay(_, fn) delayed[#delayed + 1] = fn end
            function run_delayed() local d = delayed delayed = {} for _, fn in ipairs(d) do fn() end end
            now = 100 os.clock = function() return now end
            toast = { IsValid = function() return true end,
                      GetFullName = function() return "WBP_Toast_Receive_C " .. toast_path end }
            local find = FindAllOf
            function FindAllOf(cls) if cls == "WBP_Toast_Receive_C" then return { toast } end return find(cls) end
        """)
        self.lua.execute(f"toast_path = {TOAST!r}")
        self.M = self.lua.execute("return (require('combat'))")
        self.poll = self.lua.eval("find_up")(self.M, "alert_poll")
        self.assertIsNotNone(self.poll)
        # A shield line said a second ago.
        self.assertTrue(self.lua.eval("set_up")(self.M, "shield_said_at", 99))

    def banner(self, text):
        self.lua.execute(f"banner_text = {text!r}")
        self.poll(None)
        self.lua.eval("run_delayed")()
        return list(self.lua.globals().said.values())

    def test_surrender_after_a_shield_line_is_said(self):
        self.assertEqual(self.banner("An enemy ship has surrendered, Captain."),
                         ["An enemy ship has surrendered, Captain."])

    def test_fled_after_a_shield_line_is_said(self):
        self.assertEqual(self.banner("An enemy ship has fled combat, Captain."),
                         ["An enemy ship has fled combat, Captain."])

    def test_shields_banner_after_a_shield_line_left_out(self):
        # Negative twin: the rule still drops the banner it is for.
        self.assertEqual(self.banner("Enemy shields destroyed, Captain."), [])

    def test_shields_banner_with_no_shield_line_said(self):
        self.lua.eval("set_up")(self.M, "shield_said_at", -100)
        self.assertEqual(self.banner("Enemy shields destroyed, Captain."),
                         ["Enemy shields destroyed, Captain."])


@unittest.skipIf(lupa is None, "lupa not installed")
class OwnSystemToastLeftToTheModTests(unittest.TestCase):
    """Casey, 2026-11-28: one line, not two, and the more informative one.
    The mod's "Voyager, Engines, aft disabled" (combat.lua's systems watch)
    names the side; the game's "Subsystem Destroyed: Voyager's Engine" toast
    does not. While the watch is following Voyager's systems, that toast is
    not said. Only Voyager's own and only "destroyed": the enemy's toasts and
    "Subsystem HP low" have no mod line."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(POPUP_STUBS + FIND_UP + r"""
            spoken = {}
            package.loaded["speech"] = nil
            local function keep(t) if t and t ~= "" then spoken[#spoken + 1] = t end end
            package.preload["speech"] = function() return setmetatable({
                say = keep, say_long = keep, say_protected = keep,
                recent_lines = function() return {} end }, {
                __index = function() return function() end end }) end
            owner, watch_said = "Voyager", true
            package.preload["combat"] = function() return {
                destroyed_owner = function(sys) return owner end,
                own_knockout_said = function(sys) return watch_said end } end
            package.preload["tr"] = function() return { word = function(w) return w end,
                fill = function(t, a, b) local i = 0
                    return (t:gsub("{s}", function() i = i + 1 return i == 1 and a or b end)) end } end
        """)
        self.M = self.lua.execute("return (require('popups'))")
        self.read = self.lua.eval("find_up")(self.M, "read_window")
        self.assertIsNotNone(self.read)

    def toast(self, text):
        self.lua.execute(f"local M = ... M.text_under = function() return {text!r} end", self.M)
        self.read(TOAST)
        return [t for t in self.lua.globals().spoken.values()]

    def test_own_destroyed_toast_not_said_while_watched(self):
        self.assertEqual(self.toast(RAW), [])
        # Still recorded, so the banner reader does not say it either.
        self.assertEqual(self.M.last_raw(TOAST), RAW)

    def test_said_when_the_watch_did_not_say_it(self):
        # Negative twin: no mod line said, so the game's toast is the news.
        self.lua.execute("watch_said = false")
        self.assertEqual(self.toast(RAW), [OWNED])

    def test_enemy_destroyed_toast_still_said(self):
        self.lua.execute("owner, watch_said = 'Kazon Raider', false")
        self.assertEqual(self.toast(RAW), ["Subsystem Destroyed: Kazon Raider's Engine"])

    def test_own_hp_low_toast_still_said(self):
        self.assertEqual(self.toast("Subsystem HP low: Engine"), ["Subsystem HP low: Voyager's Engine"])


@unittest.skipIf(lupa is None, "lupa not installed")
class OwnKnockoutSaidTests(unittest.TestCase):
    """combat.own_knockout_said: true only for a Voyager knock-out the watch
    really said while that system is still out (Fable review, 2026-11-28: a system already
    out, or an enemy's, must leave the toast to be said)."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(COMBAT_STUBS + FIND_UP + r"""
            now = 100 os.clock = function() return now end
            function sub(name, hp)
                return { IsValid = function() return true end, HitPointsCurrent = hp, HitPointsMax = 40,
                         Status = hp > 0 and 3 or 1, SectionLocation = 2,
                         Name = { ToString = function() return name end },
                         GetOwnUniqueID = function() return name end }
            end
            ship = { GetFName = function() return { ToString = function() return "Voyager_1" end } end }
        """)
        self.M = self.lua.execute("return (require('combat'))")
        self.look = self.lua.eval("find_up")(self.M, "look_system")
        self.assertIsNotNone(self.look)
        self.lua.execute("local M = ... M.active = function() return false end", self.M)

    def knock_out(self, own):
        g = self.lua.globals()
        self.look("Voyager", g.ship, g.sub("Engines", 30), False, False, own)
        self.look("Voyager", g.ship, g.sub("Engines", 0), False, False, own)

    def test_said_knockout_counts(self):
        self.knock_out(True)
        # The stubbed tr.fill returns the template: one "disabled" line said.
        self.assertEqual(list(self.lua.globals().said.values()), ["{s} disabled"])
        self.assertTrue(self.M.own_knockout_said("Engine"))

    def test_not_for_another_system(self):
        self.knock_out(True)
        self.assertFalse(self.M.own_knockout_said("Shields"))

    def test_not_for_the_target_watch(self):
        # The same look for an enemy target (own not set): not Voyager's.
        self.knock_out(None)
        self.assertFalse(self.M.own_knockout_said("Engine"))

    def test_toast_held_back_still_matches(self):
        # VM, 2026-11-28: the game holds its toasts while the battle is paused
        # and queues one behind another; "Subsystem Destroyed: Voyager's
        # Engine" came 15 s after "Voyager, Engines, aft disabled" and was said.
        self.knock_out(True)
        self.lua.execute("now = 115")
        self.assertTrue(self.M.own_knockout_said("Engine"))

    def test_held_toast_after_a_quick_repair_still_left_out(self):
        # Fable review, 2026-11-28: the game holds toasts during a pause; a
        # repair finished first must not let the held toast through after
        # "working again".
        g = self.lua.globals()
        self.knock_out(True)
        self.look("Voyager", g.ship, g.sub("Engines", 20), False, False, True)
        self.lua.execute("now = 115")
        self.assertTrue(self.M.own_knockout_said("Engine"))

    def test_counts_no_more_20_seconds_after_the_repair(self):
        g = self.lua.globals()
        self.knock_out(True)
        self.look("Voyager", g.ship, g.sub("Engines", 20), False, False, True)
        self.lua.execute("now = 121")
        self.assertFalse(self.M.own_knockout_said("Engine"))

    def test_another_ships_toast_is_not_left_out(self):
        # Fable review: the drop checks whose toast it is, when known.
        self.knock_out(True)
        self.assertFalse(self.M.own_knockout_said("Engine", "Kazon Raider"))
        self.assertTrue(self.M.own_knockout_said("Engine", "Voyager"))

    def test_a_system_with_no_name_hides_nothing(self):
        g = self.lua.globals()
        self.look("Voyager", g.ship, g.sub("", 30), False, False, True)
        self.look("Voyager", g.ship, g.sub("", 0), False, False, True)
        self.assertFalse(self.M.own_knockout_said("Engine"))

    def test_already_out_says_nothing_and_counts_nothing(self):
        # First look at 0 (no baseline): no line, so the toast must be said.
        g = self.lua.globals()
        self.look("Voyager", g.ship, g.sub("Engines", 0), False, False, True)
        self.assertFalse(self.M.own_knockout_said("Engine"))


if __name__ == "__main__":
    unittest.main()
