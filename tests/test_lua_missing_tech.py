"""construction.lua: the build ring names the technology a room needs.

Casey, 2026-11-29: "Bio Laboratory. Missing technology." left him to hunt
through the tree's tabs, which a sighted player scans in seconds. The
technology has the room's name in the game's tech tree data, so the ring
says "Missing technology. Research Bio Laboratory, Science". Runs the real
construction.lua under lupa with the tech tree categories stubbed.
"""
import pathlib
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "mod" / "VoyagerAccess" / "Scripts"

STUBS = r"""
print = function() end
package.preload["speech"] = function() return { say = function() end } end
package.preload["screen"] = function() return { shown = function() return true end } end
package.preload["text"] = function() return { prep = function(s) return s end } end
for _, m in ipairs({ "crumb", "keys", "focus", "help", "tr", "hints", "ship", "popups" }) do
    if not package.preload[m] then
        package.preload[m] = function() return setmetatable({}, { __index = function() return function() end end }) end
    end
end
local function ftext(s) return { ToString = function() return s end } end
local function tree(name, techs)
    local list = {}
    for i, n in ipairs(techs) do list[i] = { Name = ftext(n) } end
    return { IsValid = function() return true end,
             GetFullName = function() return "STVTechTree /Game/Tech/" .. name end,
             Name = ftext(name), Techs = list }
end
TREES = {
    tree("Crew", { "Sickbay Level 2", "Mess Hall" }),
    tree("Science", { "Bio Laboratory", "Bio Laboratory Level 2",
                      "Navigational Deflector", "Navigational Deflector Level 2", "Navigational Deflector Level 3" }),
}
RESEARCHED = {}
CHECK_FAILS = false
for _, t in ipairs(TREES) do
    for _, e in ipairs(t.Techs) do
        local n = e.Name:ToString()
        e.NameTag = { TagName = ftext("Tech." .. n:gsub(" ", "")) }
    end
    t.IsTechAlreadyResearched = function(self, tag)
        if CHECK_FAILS then error("no such function") end
        return RESEARCHED[tag.TagName:ToString()] == true
    end
end
function config(tag) return { RequiredAbilityToBuild = { TagName = ftext(tag) } } end
function FindAllOf(cls) if cls == "STVTechTree" then return TREES end return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function RegisterHook() end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end
function LoopAsync() end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class MissingTechTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('construction'))")

    def test_names_the_technology_and_its_category(self):
        self.assertEqual(self.M.missing_tech("Bio Laboratory"), "Bio Laboratory, Science")

    def test_a_level_two_name_is_not_taken_for_the_room(self):
        # Exact name only: "Sickbay" has only "Sickbay Level 2" (Fable review).
        self.assertIsNone(self.M.missing_tech("Sickbay"))

    def test_by_the_config_tag(self):
        # The room and its technology named apart: the tag decides (GPT review).
        cfg = self.lua.eval('config("Tech.NavigationalDeflectorLevel2")')
        self.assertEqual(self.M.tech_for_config(cfg), "Navigational Deflector Level 2, Science")

    def test_a_failed_researched_check_names_nothing(self):
        # Negative twin: no word of research when the game's check did not run.
        self.lua.execute("CHECK_FAILS = true")
        self.assertIsNone(self.M.upgrade_tech("Navigational Deflector", 2))
        self.assertIsNone(self.M.tech_for_config(self.lua.eval('config("Tech.NavigationalDeflectorLevel2")')))

    def test_upgrade_names_the_next_level(self):
        # Navigational Deflector at level 1: its upgrade needs Level 2.
        self.assertEqual(self.M.upgrade_tech("Navigational Deflector", 2),
                         "Navigational Deflector Level 2, Science")

    def test_upgrade_tech_already_researched_says_nothing(self):
        # Negative twin: researched, so it is not what blocks the upgrade.
        self.lua.execute('RESEARCHED["Tech.NavigationalDeflectorLevel2"] = true')
        self.assertIsNone(self.M.upgrade_tech("Navigational Deflector", 2))

    def test_no_match_says_nothing_more(self):
        # Negative twin: a room with no technology of its name gets nil.
        self.assertIsNone(self.M.missing_tech("Waste Disassembler"))


if __name__ == "__main__":
    unittest.main()
