"""A game function's returned array or map must not be looped over.

A precaution, not the room window crash of 2026-11-30 (that was rooms.lua's
field lookup inside ForEach; tests/test_lua_foreach_bodies.py). First
suspected that day: a returned TArray or TMap pointing at freed call memory.
GPT's review read UE4SS 1164 as converting returned arrays to Lua tables, so
it may never have read freed memory; either way, read the object's own field
(EntryWidgetPool.ActiveWidgets, OptionResults) and run no game call while a
returned value is being looped over.

A rough text check: a call to a capitalised method (a game function) followed
directly by :ForEach or inside pairs()/ipairs(), or a local set from one and
looped over later in the same file. Hook parameters (lowercase :get()) point
at the live call and are allowed. A deliberate fallback that copies a
returned map at once, with no call inside, is marked "returned-copy-ok"."""
import re
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

DIRECT = re.compile(r":[A-Z]\w*\([^()]*\)\s*:ForEach\(|\bi?pairs\(\s*[\w.\[\]\"]+:[A-Z]\w*\(")
ASSIGNED = re.compile(r"local\s+(\w+)\s*=\s*[\w.\[\]\"]+:[A-Z]\w*\([^()]*\)\s*$")


def offenders(src):
    found = []
    names = set()
    for n, line in enumerate(src.splitlines(), 1):
        if "returned-copy-ok" in line:
            continue
        code = line.split("--", 1)[0]
        if DIRECT.search(code):
            found.append(n)
        m = ASSIGNED.search(code.rstrip())
        if m:
            names.add(m.group(1))
        for name in names:
            if re.search(r"\b" + re.escape(name) + r"\s*:ForEach\(", code):
                found.append(n)
    return found


class ReturnedArrayTests(unittest.TestCase):
    def test_check_finds_the_pattern(self):
        self.assertEqual(offenders("w:GetAllEntries():ForEach(function(_, e) end)"), [1])
        self.assertEqual(offenders("local a = w:GetThings()\na:ForEach(function() end)"), [2])
        self.assertEqual(offenders("for k, v in pairs(o:GetOptionResults()) do"), [1])
        self.assertEqual(offenders("for k, v in pairs(o:GetOptionResults()) do -- returned-copy-ok"), [])
        self.assertEqual(offenders("for k, v in pairs(o.OptionResults) do"), [])
        self.assertEqual(offenders("heroes:get():ForEach(function(_, e) end)"), [])
        self.assertEqual(offenders("w.EntryWidgetPool.ActiveWidgets:ForEach(function() end)"), [])

    def test_no_returned_array_is_looped(self):
        bad = []
        for f in sorted(SCRIPTS.glob("*.lua")):
            for n in offenders(f.read_text(encoding="utf-8")):
                bad.append(f"{f.name}:{n}")
        self.assertEqual(bad, [], "ForEach over a game function's returned array (freed memory)")


if __name__ == "__main__":
    unittest.main()
