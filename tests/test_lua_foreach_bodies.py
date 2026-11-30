"""Room window modules are collected inside ForEach and read after it.

The game closed twice right after a room window opened (2026-10-23 Phaser
Control Room, 2026-11-30 Navigational Deflector), both times at
UE4SS.dll+0x406ec1 (FFieldClassVariant::GetFName) under a native ForEach
callback, and both dumps have "DescriptionText" on the crashing stack:
rooms.lua looked up a room description module's DescriptionText field from
inside its ForEach over the window's PowerModules. pcall cannot catch it.

So in rooms.lua every ForEach over the window's module fields only collects
(mods[#mods + 1] = e:get()), and no module's DescriptionText is looked up as
a field (the description comes from the module's widget tree by text name).
A rough text check, not a Lua parser."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROOMS = ROOT / "mod" / "VoyagerAccess" / "Scripts" / "rooms.lua"

FIELD_FOREACH = re.compile(r"\[field\]:ForEach\((.*)$")
COLLECT_ONLY = re.compile(r"^function\(_, e\) mods\[#mods \+ 1\] = e:get\(\) end\)\s*$")
FIELD_LOOKUP = re.compile(r"\b\w+\.DescriptionText\b")


def problems(src):
    out = []
    for n, line in enumerate(src.splitlines(), 1):
        code = line.split("--", 1)[0]
        m = FIELD_FOREACH.search(code)
        if m and not COLLECT_ONLY.match(m.group(1).strip()):
            out.append(f"{n}: ForEach over a module field does more than collect")
        if FIELD_LOOKUP.search(code):
            out.append(f"{n}: DescriptionText looked up as a field")
    return out


class ModuleForEachTests(unittest.TestCase):
    def test_check_can_fail(self):
        old = ("win[field]:ForEach(function(_, e)\n"
               "    local m = e:get()\n"
               "end)\n"
               "local d = plain(text_of(w.DescriptionText))\n")
        self.assertEqual(len(problems(old)), 2)

    def test_rooms_collects_then_reads(self):
        self.assertEqual(problems(ROOMS.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
