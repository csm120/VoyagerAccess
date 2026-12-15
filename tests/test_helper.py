import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from voyager.helper import (  # noqa: E402
    VK, VK_CAPITAL, VK_CONTROL, VK_F11, VK_INSERT, VK_MENU, VK_SHIFT, KeyWatcher, Tailer, enable_dpi_awareness, is_center_mouse, is_game_exe,
    parse_click, parse_line, parse_ring)


class FakeUser32:
    def __init__(self, result):
        self.result, self.calls = result, []

    def SetProcessDpiAwarenessContext(self, ctx):
        self.calls.append(ctx.value)
        return self.result


class DpiAwarenessTests(unittest.TestCase):
    def test_asks_for_per_monitor_v2(self):
        user32 = FakeUser32(1)
        self.assertEqual(enable_dpi_awareness(user32), "per-monitor v2")
        import ctypes
        self.assertEqual(user32.calls, [ctypes.c_void_p(-4).value])  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2

    def test_falls_back_when_refused(self):
        # Refused (already set, or an old Windows): the shcore fallback runs
        # or nothing is set; the helper never stops over it.
        self.assertIn(enable_dpi_awareness(FakeUser32(0)), ("per-monitor", None))


class ParseLineTests(unittest.TestCase):
    def test_interrupt_and_queue(self):
        self.assertEqual(parse_line("I|Settings\n"), (True, "Settings"))
        self.assertEqual(parse_line("Q|Load Game\r\n"), (False, "Load Game"))

    def test_rejects_bad_lines(self):
        for bad in ["", "I|", "I|   ", "X|text", "Itext", "settings"]:
            self.assertIsNone(parse_line(bad), bad)


class ParseClickTests(unittest.TestCase):
    def test_click(self):
        self.assertEqual(parse_click("C|640,360\n"), (640, 360))
        self.assertEqual(parse_click("C|640.6,359.4"), (641, 359))

    def test_not_a_click(self):
        for bad in ["I|640,360", "C|", "C|640", "C|a,b", "C|1,2,3"]:
            self.assertIsNone(parse_click(bad), bad)

    def test_click_is_not_speech(self):
        self.assertIsNone(parse_line("C|640,360"))


class ParseCenterTests(unittest.TestCase):
    # Set course takes its target from under the mouse cursor (2026-10-14).
    def test_center(self):
        self.assertTrue(is_center_mouse("M|center\n"))

    def test_not_center(self):
        for bad in ["M|", "M|left", "C|640,360", "I|center", "center"]:
            self.assertFalse(is_center_mouse(bad), bad)

    def test_ring(self):
        # A radial menu segment, as an offset from the ring's centre in ring
        # radii (2026-10-14: its details only show on mouse hover).
        self.assertEqual(parse_ring("M|ring,0,-1\n"), (0.0, -1.0))
        self.assertEqual(parse_ring("M|ring,0.866,0.5"), (0.866, 0.5))

    def test_ring_click(self):
        # The same offset, then a real left click: Set course takes a point
        # next to Voyager only once a click has selected it (demo, VM,
        # 2026-10-15).
        from voyager.helper import parse_ring_click
        self.assertEqual(parse_ring_click("M|ringclick,0.1,-0.2\n"), (0.1, -0.2))
        for bad in ["M|ringclick", "M|ringclick,1", "M|ringclick,a,b", "M|ring,0,1", "C|1,2"]:
            self.assertIsNone(parse_ring_click(bad), bad)
        self.assertIsNone(parse_ring("M|ringclick,0,1"))
        self.assertIsNone(parse_line("M|ringclick,0,1"))
        self.assertIsNone(parse_click("M|ringclick,0,1"))

    def test_not_ring(self):
        for bad in ["M|ring", "M|ring,1", "M|ring,a,b", "M|center", "C|1,2", "M|ring,1,2,3"]:
            self.assertIsNone(parse_ring(bad), bad)

    def test_center_is_not_speech_or_click(self):
        self.assertIsNone(parse_line("M|center"))
        self.assertIsNone(parse_click("M|center"))


class TailerTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "speech.txt"

    def tearDown(self):
        self.dir.cleanup()

    def append(self, data):
        with open(self.path, "ab") as f:
            f.write(data)

    def test_skips_lines_written_before_start(self):
        self.append(b"I|old\n")
        t = Tailer(self.path)
        self.assertEqual(t.read_lines(), [])
        self.append(b"I|new\n")
        self.assertEqual(t.read_lines(), ["I|new"])

    def test_missing_file_then_created(self):
        t = Tailer(self.path)
        self.assertEqual(t.read_lines(), [])
        self.append(b"Q|one\nQ|two\n")
        self.assertEqual(t.read_lines(), ["Q|one", "Q|two"])

    def test_holds_back_partial_line(self):
        t = Tailer(self.path)
        self.append(b"I|Hal")
        self.assertEqual(t.read_lines(), [])
        self.append(b"f\n")
        self.assertEqual(t.read_lines(), ["I|Half"])

    def test_restarts_after_truncation(self):
        self.append(b"I|aaaaaaaaaaaaaaaa\n")
        t = Tailer(self.path)
        self.path.write_bytes(b"I|after reset\n")
        self.assertEqual(t.read_lines(), ["I|after reset"])

    def test_utf8(self):
        t = Tailer(self.path)
        self.append("Q|Café\n".encode("utf-8"))
        self.assertEqual(t.read_lines(), ["Q|Café"])


DOWN, TAPPED = 0x8000, 0x0001


class FakeKeyboard:
    """Key states by virtual-key code, read the way GetAsyncKeyState is."""

    def __init__(self):
        self.state = {}

    def __call__(self, vk):
        s = self.state.get(vk, 0)
        self.state[vk] = s & DOWN   # the "tapped" bit clears once read
        return s


class KeyWatcherTests(unittest.TestCase):
    def setUp(self):
        self.kb = FakeKeyboard()
        self.front = True
        # Each poll 100 ms after the last unless a test sets the step.
        self.t = [0.0]
        self.step = 0.1

        def clock():
            self.t[0] += self.step
            return self.t[0]
        self.w = KeyWatcher(self.kb, lambda: self.front, clock=clock)

    def test_bounce_after_release_is_not_a_second_press(self):
        # Casey's play, 2026-12-14: Enter held 16 ms, down again 13 ms after
        # release; the second press clicked a conversation opening between.
        self.step = 0.01
        self.kb.state[VK["enter"]] = DOWN
        self.assertEqual(self.w.poll(), ["enter"])
        self.kb.state[VK["enter"]] = 0
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["enter"]] = DOWN
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["enter"]] = 0
        self.w.poll()
        # A real next press later still counts.
        self.step = 0.1
        self.kb.state[VK["enter"]] = DOWN
        self.assertEqual(self.w.poll(), ["enter"])

    def test_tap_bounce_between_polls_is_not_a_second_press(self):
        # The same bounce caught only by the "pressed since" bit.
        self.step = 0.01
        self.kb.state[VK["enter"]] = DOWN
        self.w.poll()
        self.kb.state[VK["enter"]] = 0
        self.w.poll()
        self.kb.state[VK["enter"]] = TAPPED
        self.assertEqual(self.w.poll(), [])

    def test_short_first_tap_then_bounce_is_one_press(self):
        # GPT review, 2026-12-14: a first tap down and up between two polls
        # (seen only by the "pressed since" bit) never recorded its release,
        # so a bounce 20 ms later passed as a second Enter.
        self.step = 0.01
        self.kb.state[VK["enter"]] = TAPPED
        self.assertEqual(self.w.poll(), ["enter"])
        self.kb.state[VK["enter"]] = 0
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["enter"]] = TAPPED
        self.assertEqual(self.w.poll(), [])

    def test_two_bounces_in_a_row_are_one_press(self):
        # GPT re-review, 2026-12-14: downs at 0, 30 and 60 ms (releases at
        # 20 and 50): the refused second down never recorded its press, so
        # its release looked like a 50 ms hold and the third passed.
        self.step = 0.01
        seq = [DOWN, DOWN, 0, DOWN, DOWN, 0, DOWN, DOWN, 0]
        got = []
        for s in seq:
            self.kb.state[VK["enter"]] = s
            got += self.w.poll()
        self.assertEqual(got, ["enter"])

    def test_forty_ms_hold_is_a_hand_whatever_the_start(self):
        # GPT third review, 2026-12-14: float clock times made a 40 ms hold
        # count as under 40 at some start times. Held exactly 40 ms, let go
        # 30 ms, pressed again: two presses, from any start.
        for start in (0.0, 0.05, 0.37, 1.13, 0.0165, 0.0665, 0.3865, 1.1465):
            with self.subTest(start=start):
                self.setUp()
                self.t[0] = start
                self.step = 0.01
                got = []
                for s in [DOWN] * 4 + [0] * 3 + [DOWN]:
                    self.kb.state[VK["right"]] = s
                    got += self.w.poll()
                self.assertEqual(got, ["right", "right"])

    def test_deliberate_quick_second_press_counts(self):
        # Casey's keys.txt, 2026-12-14: Right held 62 ms, let go 32 ms, then
        # held 94 ms; Left held 125 ms, let go 27 ms. A press held that long
        # is a hand, not a bounce: the second press counts.
        self.step = 0.01
        self.kb.state[VK["right"]] = DOWN
        self.assertEqual(self.w.poll(), ["right"])
        for _ in range(5):
            self.w.poll()
        self.kb.state[VK["right"]] = 0
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["right"]] = DOWN
        self.assertEqual(self.w.poll(), ["right"])

    def test_press_reports_once_while_held(self):
        self.kb.state[VK["enter"]] = DOWN
        self.assertEqual(self.w.poll(), ["enter"])
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["enter"]] = 0
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["enter"]] = DOWN
        self.assertEqual(self.w.poll(), ["enter"])

    # Casey's play, 2026-11-30: "Target: Kazon Fighter Zeta" said twice, the
    # game's own target event repeating after any key. The mod lets a repeat
    # through after Tab only (the game's change-target key), so the helper
    # reports Tab by name; Alt+Tab, like every chord, is not reported.
    def test_tab_is_reported(self):
        self.kb.state[0x09] = DOWN
        self.assertEqual(self.w.poll(), ["tab"])

    def test_alt_tab_is_not_reported(self):
        self.kb.state[VK_MENU] = DOWN
        self.kb.state[0x09] = DOWN
        self.assertEqual(self.w.poll(), [])

    def test_tap_between_polls_still_counts(self):
        self.kb.state[VK["r"]] = TAPPED
        self.assertEqual(self.w.poll(), ["r"])

    def test_ctrl_f11_switches_the_input_log_and_f11_alone_does_nothing(self):
        # The mod's keys always come from the watcher, so it must see F11.
        self.kb.state[VK_F11] = DOWN
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK_F11] = 0
        self.w.poll()
        self.kb.state[VK_CONTROL] = DOWN
        self.kb.state[VK_F11] = DOWN
        self.assertEqual(self.w.poll(), ["ctrl+f11"])

    def test_shift_enter_is_its_own_key(self):
        self.kb.state[VK["enter"]] = DOWN
        self.kb.state[VK_SHIFT] = DOWN
        self.assertEqual(self.w.poll(), ["shift+enter"])

    def test_shift_j_is_its_own_key(self):
        # Casey, 2026-11-29: Shift+J lists the rooms that need work.
        self.kb.state[VK["j"]] = DOWN
        self.kb.state[VK_SHIFT] = DOWN
        self.assertEqual(self.w.poll(), ["shift+j"])

    def test_quick_shift_j_released_before_the_poll(self):
        # GPT review, 2026-11-29: both keys let go between polls gave "j".
        self.kb.state[VK["j"]] = TAPPED
        self.kb.state[VK_SHIFT] = TAPPED
        self.assertEqual(self.w.poll(), ["shift+j"])

    def test_rolled_shift_j_release(self):
        # Fable re-review: Shift held over earlier polls, then J pressed and
        # Shift let go within one poll, gave "j".
        self.kb.state[VK_SHIFT] = DOWN
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK_SHIFT] = 0
        self.kb.state[VK["j"]] = DOWN
        self.assertEqual(self.w.poll(), ["shift+j"])

    def test_shift_tap_in_another_program_does_not_join(self):
        # Shift is read while the game is not in front, so its bit is spent.
        self.front = False
        self.kb.state[VK_SHIFT] = TAPPED
        self.assertEqual(self.w.poll(), [])
        self.front = True
        self.kb.state[VK["j"]] = DOWN
        self.assertEqual(self.w.poll(), ["j"])

    def test_old_shift_tap_does_not_join_a_later_j(self):
        # Negative twin: Shift tapped a poll earlier (a torpedo in combat)
        # is not part of a later J.
        self.kb.state[VK_SHIFT] = TAPPED
        self.assertEqual(self.w.poll(), [])
        self.kb.state[VK["j"]] = DOWN
        self.assertEqual(self.w.poll(), ["j"])

    def test_j_without_shift_stays_j(self):
        # Negative twin.
        self.kb.state[VK["j"]] = DOWN
        self.assertEqual(self.w.poll(), ["j"])

    def test_screen_reader_and_ctrl_alt_chords_ignored(self):
        for mod in (VK_INSERT, VK_CAPITAL, VK_CONTROL, VK_MENU):
            self.kb.state = {VK["r"]: DOWN, mod: DOWN}
            self.assertEqual(self.w.poll(), [], hex(mod))
            self.kb.state = {}
            self.w.poll()

    def test_ctrl_f12_is_the_one_ctrl_chord(self):
        # Casey, 2026-10-11: Ctrl+F12 opens What's new in the game.
        self.kb.state = {VK["f12"]: DOWN, VK_CONTROL: DOWN}
        self.assertEqual(self.w.poll(), ["ctrl+f12"])
        self.kb.state = {}
        self.w.poll()
        # Other Ctrl chords, and F12 with a screen reader key, stay ignored.
        self.kb.state = {VK["c"]: DOWN, VK_CONTROL: DOWN}
        self.assertEqual(self.w.poll(), [])
        self.kb.state = {}
        self.w.poll()
        self.kb.state = {VK["f12"]: DOWN, VK_CONTROL: DOWN, VK_INSERT: DOWN}
        self.assertEqual(self.w.poll(), [])

    def test_ctrl_f1_opens_the_key_list(self):
        # Casey, 2026-10-14: a list of every key, browsable in the game.
        self.kb.state = {VK["f1"]: DOWN, VK_CONTROL: DOWN}
        self.assertEqual(self.w.poll(), ["ctrl+f1"])
        self.kb.state = {}
        self.w.poll()
        # With a screen reader key also down it stays the screen reader's.
        self.kb.state = {VK["f1"]: DOWN, VK_CONTROL: DOWN, VK_INSERT: DOWN}
        self.assertEqual(self.w.poll(), [])

    def test_nothing_when_game_not_in_front(self):
        self.front = False
        self.kb.state[VK["up"]] = DOWN
        self.assertEqual(self.w.poll(), [])
        # Still held when the game comes back: not a new press.
        self.front = True
        self.assertEqual(self.w.poll(), [])

    def test_no_mod_key_on_a_hidden_game_shortcut(self):
        # Letters the game acts on itself although its input mappings dump
        # (the game's own key bindings) does not list them. The mod cannot
        # swallow a key, so one press did both. L opens Leave Sector in Q
        # Trials: given to the mod twice (where am I until 0.3.6, locked
        # options on 2026-11-29). Add each new one found here.
        hidden_game_keys = {"l": "Leave Sector in Q Trials"}
        for k, what in hidden_game_keys.items():
            self.assertNotIn(k, VK, f"{k} is the game's own key: {what}")

    def test_all_keys_named(self):
        self.assertEqual(sorted(VK), sorted(
            ["enter", "backspace", "escape", "up", "down", "left", "right", "r", "o", "i", "n", "grave", "f1", "pageup", "pagedown", "home", "end", "c", "v", "j", "h", "k", "f12", "tab"]))

    def test_escape_reaches_the_mod(self):
        # Escape opened the game's pause menu while the mod's C list kept
        # the arrow keys (2026-10-14): the mod has to hear it to close lists.
        self.kb.state[VK["escape"]] = DOWN
        self.assertEqual(self.w.poll(), ["escape"])


class KeyEventsTests(unittest.TestCase):
    """The input log and the mod's keys from Windows' own key events
    (firefly82, 2026-10-21: an E that did nothing could not be told from
    one never pressed)."""

    def setUp(self):
        from voyager.helper import KeyEvents
        self.front = True
        self.ev = KeyEvents(lambda: self.front, now=lambda: "T")

    def test_bounce_is_no_second_mod_key(self):
        # Casey's play, 2026-12-14 20:37:59: Enter held 16 ms, then down
        # again 13 ms after its release. The second clicked a conversation
        # that opened in between, and the game stayed paused on it.
        self.assertEqual(self.ev.key(VK["enter"], True, 1000, False)[0], ["enter"])
        self.ev.key(VK["enter"], False, 1016, False)
        names, line = self.ev.key(VK["enter"], True, 1029, False)
        self.assertEqual(names, [])
        self.assertIn("bounce", line)

    def test_quick_double_press_is_two_mod_keys(self):
        # Negative twin: a real quick second press (80 ms later) still counts.
        self.ev.key(VK["down"], True, 1000, False)
        self.ev.key(VK["down"], False, 1090, False)
        self.assertEqual(self.ev.key(VK["down"], True, 1170, False)[0], ["down"])

    def test_held_press_then_quick_press_is_two_mod_keys(self):
        # Casey's keys.txt, 2026-12-14: Left held 125 ms, let go 27 ms, then
        # pressed again. Held that long, the second is a real press.
        self.ev.key(VK["left"], True, 1000, False)
        self.ev.key(VK["left"], False, 1125, False)
        self.assertEqual(self.ev.key(VK["left"], True, 1152, False)[0], ["left"])

    def test_bounce_is_not_a_player_press(self):
        # GPT review, 2026-12-14: a refused bounce still counted as a game
        # key and ended the mod's speech hold.
        self.ev.key(VK["enter"], True, 1000, False)
        self.ev.key(VK["enter"], False, 1016, False)
        names, line = self.ev.key(VK["enter"], True, 1029, False)
        from voyager.helper import player_press
        self.assertFalse(player_press(names, line))

    def test_game_key_is_logged_with_hold_but_is_no_mod_key(self):
        self.assertEqual(self.ev.key(0x45, True, 1000, False), ([], "T E down"))
        self.assertEqual(self.ev.key(0x45, False, 1080, False), ([], "T E up after 80 ms"))

    def test_typed_letters_are_not_written_to_the_log(self):
        # Profile and save names, or the Steam overlay over the game, would
        # otherwise go letter by letter into UE4SS.log, which players paste
        # into public bug reports. E, F and T (the game's quick actions) and
        # the mod's own keys are still named.
        self.assertEqual(self.ev.key(0x4C, True, 0, False), ([], "T a character key down"))       # L
        self.assertEqual(self.ev.key(0x4C, False, 50, False), ([], "T a character key up after 50 ms"))
        self.assertEqual(self.ev.key(0x37, True, 60, False)[1], "T a character key down")        # 7
        self.assertEqual(self.ev.key(0xBE, True, 70, False)[1], "T a character key down")        # period
        self.assertEqual(self.ev.key(0x46, True, 80, False)[1], "T F down")
        self.assertEqual(self.ev.key(VK["j"], True, 90, False)[1], "T J down (mod key: j)")

    def test_release_after_leaving_the_game_is_not_logged(self):
        # Held while switching to another window: the release happened
        # outside the game, so it is not written (GPT review, 2026-10-21).
        self.ev.key(0x45, True, 0, False)
        self.front = False
        self.assertEqual(self.ev.key(0x45, False, 300, False), ([], None))
        self.front = True
        self.assertEqual(self.ev.mouse(0x201, 5, 5, 0, False), "T mouse left down at 5,5, by the player")
        self.front = False
        self.assertIsNone(self.ev.mouse(0x202, 900, 10, 40, False))

    def test_only_a_players_press_of_a_game_key_counts_as_seen(self):
        # "seen" ends the mod's speech hold. Enter's release 0.1 s after it
        # opened a room window ended it, and the focused button cut the
        # window off (Casey, 2026-10-26); the mod's own clicks must not
        # either. A game key pressed soon after a mod key still counts.
        from voyager.helper import player_press
        e_down = self.ev.key(0x45, True, 0, False)
        e_up = self.ev.key(0x45, False, 80, False)
        enter_down = self.ev.key(VK["enter"], True, 100, False)
        enter_up = self.ev.key(VK["enter"], False, 900, False)
        self.assertTrue(player_press(*e_down))
        self.assertFalse(player_press(*e_up))
        self.assertFalse(player_press(*enter_down))
        self.assertFalse(player_press(*enter_up))
        self.assertTrue(player_press([], self.ev.mouse(0x201, 5, 5, 0, False)))
        self.assertFalse(player_press([], self.ev.mouse(0x202, 5, 5, 40, False)))
        self.assertFalse(player_press([], self.ev.mouse(0x201, 5, 5, 50, True)))
        self.assertFalse(player_press([], None))

    def test_screen_reader_commands_are_no_press(self):
        # NVDA+Up to hear a line again must not end the hold on what the
        # mod is reading (Fable review, 2026-10-26). Ctrl alone still does.
        from voyager.helper import player_press
        self.assertFalse(player_press(*self.ev.key(VK_INSERT, True, 0, False)))
        self.assertFalse(player_press(*self.ev.key(VK["r"], True, 10, False)))   # R with Insert
        self.ev.key(VK["r"], False, 50, False)
        self.ev.key(VK_INSERT, False, 60, False)
        self.assertFalse(player_press(*self.ev.key(VK_CAPITAL, True, 100, False)))
        self.assertFalse(player_press(*self.ev.key(0x54, True, 110, False)))       # T with Caps Lock
        self.ev.key(VK_CAPITAL, False, 150, False)
        self.assertTrue(player_press(*self.ev.key(0xA2, True, 200, False)))         # Ctrl alone

    def test_mod_key_is_named_and_logged(self):
        names, line = self.ev.key(VK["enter"], True, 0, False)
        self.assertEqual(names, ["enter"])
        self.assertEqual(line, "T Enter down (mod key: enter)")

    def test_auto_repeat_is_counted_not_repeated(self):
        self.ev.key(VK["up"], True, 0, False)
        for t in (500, 533, 566):
            self.assertEqual(self.ev.key(VK["up"], True, t, False), ([], None))
        self.assertEqual(self.ev.key(VK["up"], False, 600, False)[1], "T Up up after 600 ms, 3 repeats")

    def test_shift_enter_and_sided_modifiers(self):
        self.ev.key(0xA0, True, 0, False)        # Left Shift
        names, line = self.ev.key(VK["enter"], True, 10, False)
        self.assertEqual(names, ["shift+enter"])
        self.assertEqual(line, "T Enter down with Shift (mod key: shift+enter)")

    def test_shift_j_with_right_shift(self):
        self.ev.key(0xA1, True, 0, False)        # Right Shift
        names, _ = self.ev.key(VK["j"], True, 10, False)
        self.assertEqual(names, ["shift+j"])

    def test_screen_reader_chord_is_logged_but_not_a_mod_key(self):
        self.ev.key(VK_INSERT, True, 0, False)
        names, line = self.ev.key(VK["r"], True, 10, False)
        self.assertEqual(names, [])
        self.assertEqual(line, "T R down with Insert")

    def test_modifier_whose_release_was_missed_is_dropped(self):
        # Casey's play, 2026-12-01: after Ctrl+F11 every key was logged
        # "with Ctrl" (V, J, Enter, E): the Ctrl release never reached the
        # hook. Windows' own key state says it is up, so it is not named.
        from voyager.helper import KeyEvents
        physically = {0xA2: False}
        ev = KeyEvents(lambda: True, now=lambda: "T", is_down=lambda vk: physically.get(vk, True))
        ev.key(0xA2, True, 0, False)            # Left Ctrl, release missed
        names, line = ev.key(0x45, True, 10, False)   # E
        self.assertEqual(line, "T E down")
        # Negative twin: a Ctrl really held is still named.
        physically[0xA2] = True
        ev.key(0xA2, True, 20, False)
        self.assertEqual(ev.key(0x46, True, 30, False)[1], "T F down with Ctrl")

    def test_screen_reader_key_is_kept_even_if_windows_says_up(self):
        # GPT review, 2026-12-01: NVDA swallows Insert, so Windows may call
        # it up while it is held; dropping it made NVDA+R a bare R press.
        from voyager.helper import KeyEvents, player_press
        ev = KeyEvents(lambda: True, now=lambda: "T", is_down=lambda vk: False)
        ev.key(VK_INSERT, True, 0, False)
        names, line = ev.key(VK["r"], True, 10, False)
        self.assertEqual((names, line), ([], "T R down with Insert"))
        self.assertFalse(player_press(names, line))

    def test_ctrl_f12_still_reaches_the_mod(self):
        self.ev.key(0xA2, True, 0, False)        # Left Ctrl
        self.assertEqual(self.ev.key(VK["f12"], True, 5, False)[0], ["ctrl+f12"])

    def test_nothing_logged_while_game_not_in_front(self):
        self.front = False
        self.assertEqual(self.ev.key(0x45, True, 0, False), ([], None))
        # Released after the game came back: no line, it was never logged.
        self.front = True
        self.assertEqual(self.ev.key(0x45, False, 50, False), ([], None))
        # Held down when the game comes back: not a new press.
        self.front = False
        self.ev.key(VK["up"], True, 0, False)
        self.front = True
        self.assertEqual(self.ev.key(VK["up"], True, 40, False), ([], None))

    def test_ctrl_f11_switches_the_log(self):
        # firefly82, 2026-10-21: the input log can be turned off.
        self.ev.key(0xA2, True, 0, False)        # Left Ctrl
        self.assertEqual(self.ev.key(0x7A, True, 5, False)[0], ["ctrl+f11"])
        self.ev.key(0x7A, False, 50, False)
        self.ev.key(0xA2, False, 60, False)
        # F11 alone is the game's, not the mod's.
        self.assertEqual(self.ev.key(0x7A, True, 100, False)[0], [])

    def test_injected_key_is_marked(self):
        self.assertEqual(self.ev.key(0x45, True, 0, True)[1], "T E down, injected")

    def test_mouse_buttons_and_wheel(self):
        self.assertIsNone(self.ev.mouse(0x200, 5, 5, 0, False))            # moves are not logged
        self.assertEqual(self.ev.mouse(0x201, 931, 311, 100, True), "T mouse left down at 931,311, by the mod")
        self.assertEqual(self.ev.mouse(0x202, 931, 311, 130, True),
                         "T mouse left up after 30 ms at 931,311, by the mod")
        self.assertEqual(self.ev.mouse(0x20A, 10, 20, 0, False, wheel=-120),
                         "T mouse wheel -120 at 10,20, by the player")

    def test_key_names_do_not_depend_on_the_layout(self):
        from voyager.helper import key_name
        self.assertEqual([key_name(v) for v in (0x45, 0x20, 0x70, 0x7B, 0x31, 0x61, 0xA3)],
                         ["E", "Space", "F1", "F12", "1", "Numpad 1", "Right Ctrl"])
        self.assertEqual(key_name(0xFF), "key 0xFF")


class GameExeTests(unittest.TestCase):
    def test_demo_and_full_game_exes(self):
        # The full game's exe has "Steam" in its name (2026-10-14).
        self.assertTrue(is_game_exe("C:/Steam/Demo/STVoyager-Win64-Shipping.exe"))
        self.assertTrue(is_game_exe("C:/Steam/Full/STVoyagerSteam-Win64-Shipping.exe"))
        self.assertFalse(is_game_exe("C:/Windows/notepad.exe"))


if __name__ == "__main__":
    unittest.main()
