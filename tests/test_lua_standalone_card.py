"""dialogue.lua: a story card on its own is read when focus reaches its Continue.

Casey's play, 2026-12-14: after the ending's Admiral's Log the game shows one
card per crew member (WBP_Dialogue_Popup_C made by the sequential story, not
inside a conversation window), and the mod said only "CONTINUE", card after
card, so Enter on Continue seemed to do nothing. focus.lua handed only a
card inside a window (".WBP_Dialogue_Popup.WidgetTree_N.ContinueButtonStory")
to dialogue.card_focused. Runs the real dialogue.lua under lupa.
"""
import unittest

from tests.test_lua_repeat_result import SCRIPTS, lupa

STUBS = r"""
print = function() end
said = {}
modes = {}
package.preload["tr"] = function()
    return { line = function(s) return s end, word = function(s) return s end, fill = function(s) return s end }
end
package.preload["speech"] = function()
    local function add(t, i) said[#said + 1] = t modes[#modes + 1] = i and "interrupt" or "queued" end
    local function story(t) said[#said + 1] = t modes[#modes + 1] = "interrupt" end
    return setmetatable({ say = add, say_story = story, say_long = add },
        { __index = function() return function() end end })
end
package.preload["keys"] = function() return { key_count = 0 } end
package.preload["text"] = function() return { prep = function(s) return s end } end
package.preload["screen"] = function() return { shown = function() return true end } end
package.preload["rooms"] = function()
    -- By name through the widget tree; a field read on the card is refused.
    return { parts_of = function(o) return o.parts or {} end }
end
package.preload["crumb"] = function() return setmetatable({}, { __index = function() return function() end end }) end
local function tb(s) return { GetText = function() return { ToString = function() return s end } end } end
function card(title, body)
    local parts = { PopUpTitleText = tb(title), PopupText = tb(body) }
    local c c = setmetatable({ IsValid = function() return true end, IsInViewport = function() return c.shown ~= false end }, { __index = function(_, k)
        if k == "parts" then return parts end
        if k == "shown" then return rawget(c, "_shown") end
        error("field read on a card: " .. tostring(k)) end,
        __newindex = function(_, k, v) if k == "shown" then rawset(c, "_shown", v) end end })
    return c
end
function set_shown(p, on) cards[p].shown = on end
function set_body(p, body) cards[p].parts.PopupText = tb(body) end
cards = {
    ["/Engine/Transient.GI.WBP_Dialogue_Popup_C_1"] = card("Captain of the <italic>Protostar</>",
        "With the Maquis pardoned, Chakotay was promoted to Captain, commanding the experimental <italic>U.S.S. Protostar</>."),
    ["/Engine/Transient.GI.WBP_Dialogue_Popup_C_2"] = card("A Taste of Home", "Neelix opened a restaurant."),
}
function StaticFindObject(p) return cards[p] end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function RegisterHook() end
function NotifyOnNewObject() end
function ExecuteInGameThread(fn) fn() end
delayed = {}
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = fn end
function step() local d = delayed delayed = {} for _, fn in ipairs(d) do fn() end return #d end
function LoopAsync() end
"""

C1 = "/Engine/Transient.GI.WBP_Dialogue_Popup_C_1.WidgetTree_9.ContinueButtonStory"
C2 = "/Engine/Transient.GI.WBP_Dialogue_Popup_C_2.WidgetTree_9.ContinueButtonStory"


@unittest.skipIf(lupa is None, "lupa not installed")
class StandaloneCardTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('dialogue'))")

    def said(self):
        return list(self.lua.eval("said").values())

    def test_card_read_then_continue(self):
        self.M.card_focused(C1)
        self.assertEqual(self.said(), [
            "Captain of the Protostar. With the Maquis pardoned, Chakotay was promoted to Captain, commanding the experimental U.S.S. Protostar.",
            "Continue",
        ])

    def test_next_card_read_in_turn(self):
        self.M.card_focused(C1)
        self.M.card_focused(C2)
        self.assertEqual(self.said()[2:], ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_same_card_again_says_only_continue(self):
        # Up or Down on the one button: the card is not read over again.
        self.M.card_focused(C1)
        self.M.card_focused(C1)
        self.assertEqual(self.said()[2:], ["Continue"])

    def test_a_growing_card_says_only_the_added_part(self):
        # Casey's play, 2026-12-14: the Chakotay card went from one sentence
        # to five while it was up; the whole card again would repeat it.
        self.M.card_focused(C2)
        self.lua.execute("""
            set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant. It was a hit.")
            step()
        """)
        self.assertEqual(self.said(), ["A Taste of Home. Neelix opened a restaurant.", "Continue",
                                       "It was a hit.", "Continue"])

    def test_the_watch_ends_with_the_card(self):
        self.M.card_focused(C2)
        self.lua.execute("cards['/Engine/Transient.GI.WBP_Dialogue_Popup_C_2'] = nil")
        n = 0
        while self.lua.eval("step()") > 0 and n < 20:
            n += 1
        self.assertLess(n, 20)
        self.assertEqual(self.said(), ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_refocus_after_growth_says_only_the_added_part(self):
        # GPT review: Continue focused again before the next look read the
        # whole card again.
        self.M.card_focused(C2)
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant. It was a hit.")')
        self.M.card_focused(C2)
        self.assertEqual(self.said()[2:], ["It was a hit.", "Continue"])

    def test_a_new_card_with_the_same_text_is_read(self):
        # GPT review: the last card's text survived it and a new card with
        # the same words said only "Continue".
        self.M.card_focused(C2)
        self.lua.execute("""cards["/Engine/Transient.GI.WBP_Dialogue_Popup_C_3"] = card("A Taste of Home", "Neelix opened a restaurant.")""")
        self.M.card_focused("/Engine/Transient.GI.WBP_Dialogue_Popup_C_3.WidgetTree_9.ContinueButtonStory")
        self.assertEqual(self.said()[2:], ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_added_part_is_queued_after_the_card(self):
        # Fable review: said as a story it interrupted the card's start.
        self.M.card_focused(C2)
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant. It was a hit.") step()')
        self.assertEqual(list(self.lua.eval("modes").values()), ["interrupt", "queued", "queued", "queued"])

    def test_a_card_empty_at_focus_says_continue_once(self):
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "")')
        self.M.card_focused(C2)
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant.") step()')
        self.assertEqual(self.said(), ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_one_hidden_look_does_not_end_the_watch(self):
        self.M.card_focused(C2)
        self.lua.execute('set_shown("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", false) step()')
        self.lua.execute('set_shown("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", true)')
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant. It was a hit.") step()')
        self.assertEqual(self.said()[2:], ["It was a hit.", "Continue"])

    def test_the_watch_judges_the_card_by_screen_shown(self):
        # Fable re-review: IsInViewport is unproven for a lone card (and
        # false for some of this game's windows); screen.shown is what the
        # first version used.
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "")')
        self.M.card_focused(C2)
        self.lua.execute('set_shown("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", false)')
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant.") step()')
        self.assertEqual(self.said(), ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_a_card_that_never_gets_text_still_says_continue(self):
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "")')
        self.M.card_focused(C2)
        for _ in range(6):
            self.lua.execute("step()")
        self.assertEqual(self.said(), ["Continue"])

    def test_back_to_a_grown_card_says_only_its_added_part(self):
        # GPT re-review: only the last card was remembered.
        self.M.card_focused(C1)
        self.M.card_focused(C2)
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_1", "With the Maquis pardoned, Chakotay was promoted to Captain, commanding the experimental <italic>U.S.S. Protostar</>. He returned.")')
        self.M.card_focused(C1)
        self.assertEqual(self.said()[4:], ["He returned.", "Continue"])

    def test_a_card_made_again_after_it_was_gone_is_read(self):
        self.M.card_focused(C2)
        self.lua.execute("""
            local keep = cards["/Engine/Transient.GI.WBP_Dialogue_Popup_C_2"]
            cards["/Engine/Transient.GI.WBP_Dialogue_Popup_C_2"] = nil
            step()
            cards["/Engine/Transient.GI.WBP_Dialogue_Popup_C_2"] = keep
        """)
        self.M.card_focused(C2)
        self.assertEqual(self.said()[2:], ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_continue_after_the_fallback_is_not_said_again(self):
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "")')
        self.M.card_focused(C2)
        for _ in range(3):
            self.lua.execute("step()")
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant.") step()')
        self.assertEqual(self.said(), ["Continue", "A Taste of Home. Neelix opened a restaurant."])

    def test_a_card_not_shown_stays_quiet(self):
        # Negative twin of the screen.shown test (Fable final pass).
        self.M.card_focused(C2)
        self.lua.execute("""
            package.loaded["screen"].shown = function() return false end
            set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant. It was a hit.")
            step() step()
        """)
        self.assertEqual(self.said(), ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_a_dropped_fallback_continue_is_said_after_the_text(self):
        # GPT final review: speech drops "Continue" said again within 2 s, so
        # the fallback could be lost and the card's text then had none.
        self.lua.execute("""
            local sp = require("speech")
            sp.recent = {}
            local keep = sp.say
            sp.say = function(t, i)
                if t == "Continue" and drop_next then drop_next = false return end
                sp.recent[#sp.recent + 1] = { text = t, at = os.clock() }
                keep(t, i)
            end
            drop_next = true
        """)
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "")')
        self.M.card_focused(C2)
        for _ in range(3):
            self.lua.execute("step()")
        self.lua.execute('set_body("/Engine/Transient.GI.WBP_Dialogue_Popup_C_2", "Neelix opened a restaurant.") step()')
        self.assertEqual(self.said(), ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_a_new_card_object_at_an_old_path_is_read(self):
        # GPT final review: memory by path alone; a new object there kept
        # the old card's memory. Keyed by the object too.
        self.lua.execute("""
            local n = 0
            for p, c in pairs(cards) do rawset(c, "GetAddress", function() return 100 end) end
        """)
        self.M.card_focused(C2)
        self.M.card_focused(C1)
        self.lua.execute("""
            cards["/Engine/Transient.GI.WBP_Dialogue_Popup_C_2"] = card("A Taste of Home", "Neelix opened a restaurant.")
            rawset(cards["/Engine/Transient.GI.WBP_Dialogue_Popup_C_2"], "GetAddress", function() return 200 end)
        """)
        self.M.card_focused(C2)
        self.assertEqual(self.said()[4:], ["A Taste of Home. Neelix opened a restaurant.", "Continue"])

    def test_other_buttons_are_not_cards(self):
        # Negative twin: a Continue elsewhere is left to focus.lua.
        self.M.card_focused("/Engine/Transient.GI.WBP_Something_C_1.WidgetTree_9.ContinueButtonStory")
        self.assertEqual(self.said(), [])


if __name__ == "__main__":
    unittest.main()
