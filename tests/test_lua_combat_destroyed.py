"""combat.lua: an enemy ship destroyed is said, and I's list names it.

Casey's play, 2026-12-08: in a fight with two Borg ships the Borg Probe went
from "hull 10%" to gone without a word, and the target moved to the other
ship; nothing said why. The game's "An enemy ship has been destroyed,
Captain." banner never showed (none in UE4SS.log, never heard in any test).
The game's enemy list entry (WBP_TGT_ENTRY_C) runs its Blueprint event
setDestroyed then and sets its CROSS overlay's opacity to 1. Casey,
2026-12-08: build it; the ship stays in the count and is named "destroyed"
(parity: the list keeps the crossed-out ship).

GPT and Fable reviews, 2026-12-08: the I list reads the cross each time (not
the event), nothing is said outside a battle, two ships of one name are two
lines, and the game's own toast after a named line is left out once.
Runs the real combat.lua (and speech.lua for the same-line drop) under lupa.
"""
import unittest

from tests.test_lua_combat_abilities import SCRIPTS, STUBS, lupa

MORE = r"""
package.loaded["tr"] = nil
package.preload["tr"] = function() return { word = function(w) return w end,
    fill = function(t, ...) local a = { ... }; local k = 0
        return (t:gsub("{[ns]}", function() k = k + 1; return tostring(a[k]) end)) end } end
package.loaded["rooms"] = nil
package.preload["rooms"] = function() return { parts_of = function(e) return e.parts end } end
function ExecuteInGameThread(fn) fn() end
local function txt(s)
    return { IsValid = function() return true end,
             GetText = function() return { ToString = function() return s end } end }
end
function entry(id, name, targeted)
    local cross = { opacity = 0 }
    function cross:GetRenderOpacity() return self.opacity end
    local e = { parts = { TGT_Name = txt(name), selected_border = targeted and {} or nil, CROSS = cross,
        Flag = { GetRenderOpacity = function() return flag_opacity or 0 end } },
        }
    function e:IsValid() return true end
    function e:GetFullName() return "WBP_TGT_ENTRY_C /Engine/Transient.E" .. id end
    return e
end
entries = {}
local find = FindAllOf
function FindAllOf(cls) if cls == "WBP_TGT_ENTRY_C" then return entries end return find(cls) end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class DestroyedTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + MORE)
        self.M = self.lua.execute("return (require('combat'))")
        self.lua.execute("require('combat').active = function() return in_battle ~= false end")
        self.lua.execute("entries = { entry(1, 'Reinforced Borg Probe', true), entry(2, 'Borg Probe', false), "
                         "entry(3, 'Borg Probe', false) }")

    def said(self):
        return list(self.lua.eval("said").values())

    def kill(self, i):
        self.lua.execute(f"entries[{i}].parts.CROSS.opacity = 1")
        self.M.destroyed_event(self.lua.eval(f"entries[{i}]"))

    def test_destroyed_ship_is_said_by_name(self):
        self.kill(2)
        self.assertEqual(self.said(), ["Borg Probe destroyed"])

    def test_said_once_when_the_event_repeats(self):
        self.kill(2)
        self.kill(2)
        self.assertEqual(self.said(), ["Borg Probe destroyed"])

    def test_two_ships_of_one_name_are_two_lines(self):
        self.kill(2)
        self.kill(3)
        self.assertEqual(self.said(), ["Borg Probe destroyed", "Borg Probe destroyed"])

    def test_nothing_outside_a_battle(self):
        # Auto Resolve or the result window: the battle screen is not up.
        self.lua.execute("in_battle = false")
        self.kill(2)
        self.assertEqual(self.said(), [])

    def test_enemy_list_reads_the_cross(self):
        # The cross alone decides, even with no event heard (a kill before
        # the hook was in).
        self.lua.execute("entries[2].parts.CROSS.opacity = 1")
        self.assertEqual(self.M.enemies(),
                         "Enemies: Reinforced Borg Probe, targeted; Borg Probe, destroyed; Borg Probe")

    def test_enemy_list_without_a_destroyed_ship(self):
        # The negative twin: no cross, nothing said or added.
        self.assertEqual(self.M.enemies(), "Enemies: Reinforced Borg Probe, targeted; Borg Probe; Borg Probe")
        self.assertEqual(self.said(), [])

    def test_surrendered_flag_read_through_the_tree(self):
        # Flag through parts_of, not the Blueprint field (Fable re-review).
        self.lua.execute("flag_opacity = 1")
        self.assertIn("Borg Probe, surrendered", self.M.enemies())

    TOAST = "An enemy ship has been destroyed, Captain."

    def test_game_toast_left_out_once_after_a_named_line(self):
        toast = self.TOAST
        self.assertFalse(self.M.destroyed_toast(toast, "T1"))   # no named line yet: the toast is the fallback
        self.kill(2)
        self.assertFalse(self.M.destroyed_toast("Enemy shields destroyed, Captain.", "T2"))
        self.assertTrue(self.M.destroyed_toast(toast, "T3"))
        self.assertFalse(self.M.destroyed_toast(toast, "T4"))   # one per named kill

    def test_one_decision_per_toast_showing(self):
        # GPT re-review: a retried read of one showing spent two kills.
        self.kill(2)
        self.kill(3)
        self.assertTrue(self.M.destroyed_toast(self.TOAST, "T1"))
        self.assertTrue(self.M.destroyed_toast(self.TOAST, "T1"))   # the same showing, same answer
        self.assertTrue(self.M.destroyed_toast(self.TOAST, "T2"))   # the second kill's toast
        self.assertFalse(self.M.destroyed_toast(self.TOAST, "T3"))

    def test_final_kill_toast_left_out_after_the_battle_ends(self):
        # Fable final re-review: the result view ends the battle before the
        # toast is read; the kill's allowance must outlive that.
        self.kill(2)
        self.M.destroyed_reset()
        self.assertTrue(self.M.destroyed_toast(self.TOAST, "T1"))

    def test_a_cached_no_is_asked_again(self):
        # The toast seen a tick before setDestroyed: asked again later.
        self.assertFalse(self.M.destroyed_toast(self.TOAST, "T1"))
        self.kill(2)
        self.assertTrue(self.M.destroyed_toast(self.TOAST, "T1", True))

    def test_both_readers_share_the_answer(self):
        # popups reads the toast window, the banner reader its receive widget.
        self.kill(2)
        win = "/Engine/Transient.GameEngine_1:HUD_1.WidgetTree.WBP_Toast_Notification_1"
        self.assertTrue(self.M.destroyed_toast(self.TOAST, win + ".WidgetTree.WBP_Toast_Receive_C_7"))
        self.assertTrue(self.M.destroyed_toast(self.TOAST, win))
        self.M.destroyed_toast_gone(win + ".WidgetTree.WBP_Toast_Receive_C_7")
        self.assertFalse(self.M.destroyed_toast(self.TOAST, win))   # a new showing, no kill owed

    def test_each_kill_has_its_own_window(self):
        # GPT re-review: a kill at 1 s and one at 20 s left out two toasts at 20 s.
        self.lua.execute("clock = 1; os.clock = function() return clock end")
        self.kill(2)
        self.lua.execute("clock = 20")
        self.kill(3)
        self.assertTrue(self.M.destroyed_toast(self.TOAST, "T1"))
        self.assertFalse(self.M.destroyed_toast(self.TOAST, "T2"))

    def test_unreadable_entry_is_silent(self):
        self.M.destroyed_event(self.lua.eval("{ IsValid = function() return false end }"))
        self.assertEqual(self.said(), [])


@unittest.skipIf(lupa is None, "lupa not installed")
class FledSurrenderedTests(unittest.TestCase):
    """VM, Jabin's fleet, 2026-12-08: the Kazon Carrier fled and I's list
    said "surrendered"; setFled and setSurrender show the same flag (cooked
    Blueprint), so only the event says which. Casey, 2026-12-08: say them by
    name like destroyed, and "Enemy shields destroyed" once per ship."""

    FLED = "An enemy ship has fled combat, Captain."
    SURR = "An enemy ship has surrendered, Captain."
    SHIELDS = "Enemy shields destroyed, Captain."

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + MORE)
        self.M = self.lua.execute("return (require('combat'))")
        self.lua.execute("require('combat').active = function() return true end")
        self.lua.execute("entries = { entry(1, 'Kazon Carrier', true), entry(2, 'Kazon Support Vessel Alpha', false) }")

    def said(self):
        return list(self.lua.eval("said").values())

    def event(self, i, kind):
        self.M.destroyed_event(self.lua.eval(f"entries[{i}]"), kind)

    def test_fled_said_by_name_and_listed(self):
        self.event(1, "fled")
        self.lua.execute("flag_opacity = 1")
        self.assertEqual(self.said(), ["Kazon Carrier fled"])
        self.assertIn("Kazon Carrier, targeted, fled", self.M.enemies())

    def test_surrendered_said_by_name_and_listed(self):
        self.event(1, "surrendered")
        self.lua.execute("flag_opacity = 1")
        self.assertEqual(self.said(), ["Kazon Carrier surrendered"])
        self.assertIn("Kazon Carrier, targeted, surrendered", self.M.enemies())

    def test_flag_with_no_event_says_both(self):
        self.lua.execute("flag_opacity = 1")
        self.assertIn("Kazon Carrier, targeted, surrendered or fled", self.M.enemies())

    def test_no_flag_no_word(self):
        # Negative twin: a fighting ship gets neither word.
        self.event(1, "fled")
        self.lua.execute("flag_opacity = 0")
        self.assertNotIn("fled", self.M.enemies())

    def test_surrendered_then_destroyed_both_said(self):
        # Alpha in the first VM fight: surrendered, then destroyed 7 s later.
        self.event(2, "surrendered")
        self.event(2, "destroyed")
        self.assertEqual(self.said(), ["Kazon Support Vessel Alpha surrendered", "Kazon Support Vessel Alpha destroyed"])

    def test_second_flee_after_shields_on_reused_toast_said(self):
        # GPT review, 2026-12-09: named flee, shields banner, then an unnamed
        # flee on the same reused toast kept the first flee's "leave it out".
        self.lua.execute("require('combat').enemy_view_id = 'E1'")
        self.event(1, "fled")
        self.assertTrue(self.M.destroyed_toast(self.FLED, "T1"))
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))
        self.assertFalse(self.M.destroyed_toast(self.FLED, "T1"))

    def test_same_showing_still_left_out(self):
        # Negative twin: a retried read of the same showing keeps its answer.
        self.event(1, "fled")
        self.assertTrue(self.M.destroyed_toast(self.FLED, "T1"))
        self.assertTrue(self.M.destroyed_toast(self.FLED, "T1"))

    def test_banner_after_its_named_line_left_out(self):
        self.event(1, "fled")
        self.assertTrue(self.M.destroyed_toast(self.FLED, "T1"))

    def test_banner_of_another_kind_still_said(self):
        # A fled line does not swallow a surrender banner.
        self.event(1, "fled")
        self.assertFalse(self.M.destroyed_toast(self.SURR, "T1"))

    def test_unknown_kind_is_silent(self):
        self.event(1, "exploded")
        self.assertEqual(self.said(), [])

    def test_shields_banner_once_per_ship(self):
        self.lua.execute("now = 100 os.clock = function() return now end")
        self.lua.execute("require('combat').enemy_view_id = 'Carrier_1'")
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))
        self.lua.execute("now = 100.8")
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))   # the same showing, other reader
        self.lua.execute("now = 125")
        self.assertTrue(self.M.destroyed_toast(self.SHIELDS, "T1"))    # a later showing, same ship
        self.lua.execute("require('combat').enemy_view_id = 'Alpha_1'")
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))   # another ship

    def test_shields_later_showing_not_seen_closing(self):
        # VM, 2026-12-08: Alpha's banner said at 19:31:55 and again at
        # 19:32:19; the toast was never seen leaving, so the second showing
        # got the first one's cached answer.
        self.lua.execute("now = 100 os.clock = function() return now end")
        self.lua.execute("require('combat').enemy_view_id = 'Alpha_1'")
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "Toast_Notification_1"))
        self.lua.execute("now = 123.3")
        self.assertTrue(self.M.destroyed_toast(self.SHIELDS, "Toast_Notification_1"))

    def test_shields_banner_with_no_target_known_is_said(self):
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))
        self.M.destroyed_toast_gone("T1")
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))

    def test_shields_once_starts_again_next_battle(self):
        self.lua.execute("require('combat').enemy_view_id = 'Carrier_1'")
        self.M.destroyed_toast(self.SHIELDS, "T1")
        self.M.destroyed_reset()
        self.M.destroyed_toast_gone("T1")
        self.assertFalse(self.M.destroyed_toast(self.SHIELDS, "T1"))


HULL = r"""
local function txt(s)
    return { IsValid = function() return true end,
             GetText = function() return { ToString = function() return s end } end }
end
function hull_view(name, hull, who)
    return { IsValid = function() return true end, ShipNameText = txt(name), T_HullIntegrity = txt(hull),
             MyCombatant = { IsValid = function() return true end,
                             GetFName = function() return { ToString = function() return who end } end } }
end
function find_local(M, name)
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
    for _, f in pairs(M) do if type(f) == "function" then local r = up(f) if r then return r end end end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class HullZeroAfterDestroyedTests(unittest.TestCase):
    """VM, Jabin's fleet, 2026-12-08: "Kazon Support Vessel Beta destroyed"
    then "Kazon Support Vessel Beta, hull 0%". The hull line says nothing
    the destroyed line did not, after it; left out for that ship."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + MORE + HULL)
        self.M = self.lua.execute("return (require('combat'))")
        self.lua.execute("require('combat').active = function() return true end")
        self.lua.execute("entries = { entry(1, 'Kazon Support Vessel Beta', true) }")
        self.poll = self.lua.eval("find_local")(self.M, "milestones_poll")
        self.assertIsNotNone(self.poll)

    def hull(self, name, text, who="Beta_1"):
        self.poll(self.lua.eval("function(n, h, w) return { EnemyView = hull_view(n, h, w) } end")(name, text, who))

    def said(self):
        return list(self.lua.eval("said").values())

    def test_hull_zero_after_destroyed_is_left_out(self):
        self.hull("Kazon Support Vessel Beta", "5 / 18")
        self.lua.execute("entries[1].parts.CROSS.opacity = 1")
        self.M.destroyed_event(self.lua.eval("entries[1]"))
        self.hull("Kazon Support Vessel Beta", "0 / 18")
        self.assertEqual(self.said(), ["Kazon Support Vessel Beta destroyed"])

    def test_hull_zero_with_no_destroyed_line_is_said(self):
        # Negative twin: with no destroyed line, hull 0% is the only word.
        self.hull("Kazon Support Vessel Beta", "5 / 18")
        self.hull("Kazon Support Vessel Beta", "0 / 18")
        self.assertEqual(self.said(), ["Kazon Support Vessel Beta, hull 0%"])

    def test_another_ships_hull_zero_is_said(self):
        self.lua.execute("entries[1].parts.CROSS.opacity = 1")
        self.M.destroyed_event(self.lua.eval("entries[1]"))
        self.hull("Kazon Carrier", "30 / 122", "Carrier_1")
        self.hull("Kazon Carrier", "0 / 122", "Carrier_1")
        self.assertEqual(self.said(), ["Kazon Support Vessel Beta destroyed", "Kazon Carrier, hull 0%"])


@unittest.skipIf(lupa is None, "lupa not installed")
class ForgetLastTests(unittest.TestCase):
    """speech.forget_last lets the same queued line through again; without
    it the same line within 2 s is dropped (the negative twin)."""

    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute('''
            written = {}
            print = function() end
            package.preload["tr"] = function()
                return { line = function(s) return s end, word = function(s) return s end,
                         fill = function(s) return s end }
            end
            io.open = function(p, m)
                return { write = function(self, ...) for _, s in ipairs({...}) do written[#written + 1] = s end return self end,
                         close = function() end, flush = function() end, seek = function() return 0 end,
                         read = function() return nil end, lines = function() return function() return nil end end }
            end
        ''')
        self.S = self.lua.execute("return (require('speech'))")

    def count(self):
        return "".join(self.lua.globals().written.values()).count("Borg Probe destroyed")

    def test_same_line_dropped_without_forget(self):
        self.S.say("Borg Probe destroyed", False)
        self.S.say("Borg Probe destroyed", False)
        self.assertEqual(self.count(), 1)

    def test_forget_works_when_speech_rewrites_the_line(self):
        # Fable re-review: French "vaisseau détruit : X" loses the space
        # before the colon, and "Species 8472" becomes "Species 8 4 7 2",
        # so the stored line differs from the one combat built.
        for line in ["vaisseau détruit : Borg Probe", "Species 8472 Bio-Ship destroyed"]:
            with self.subTest(line=line):
                self.setUp()
                self.S.say(line, False)
                self.S.forget_last(line)
                self.S.say(line, False)
                written = "".join(self.lua.globals().written.values())
                self.assertEqual(written.count("Borg Probe") + written.count("Bio-Ship"), 2)

    def test_forget_lets_a_line_through_after_a_longer_one(self):
        # GPT re-review: "Borg Probe destroyed" after "Reinforced Borg Probe
        # destroyed" is the end of the line before, and was dropped.
        self.S.say("Reinforced Borg Probe destroyed", False)
        self.S.forget_last("Borg Probe destroyed")
        self.S.say("Borg Probe destroyed", False)
        self.assertEqual(self.count(), 2)

    def test_same_line_said_after_forget(self):
        self.S.say("Borg Probe destroyed", False)
        self.S.forget_last("Borg Probe destroyed")
        self.S.say("Borg Probe destroyed", False)
        self.assertEqual(self.count(), 2)


if __name__ == "__main__":
    unittest.main()
