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
-- The tech tree's entries (WBP_TechWidget_C): the real name even when the
-- screen shows "???", and bObfuscate when it does.
WIDGETS = {}
function widget(name, obf)
    WIDGETS[#WIDGETS + 1] = { IsValid = function() return true end,
        GetFullName = function() return "WBP_TechWidget_C /Engine/Transient.W" .. #WIDGETS end,
        TechName = ftext(name), bObfuscate = obf }
end
function FindAllOf(cls)
    if cls == "STVTechTree" then return TREES end
    if cls == "WBP_TechWidget_C" then return WIDGETS end
    return {}
end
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

    # Casey, 2026-11-30 (option 2): a technology the tree still shows as
    # "???" is not named; a sighted player cannot find it by name either.
    def test_hidden_technology_is_not_named(self):
        self.lua.execute('widget("Navigational Deflector Level 2", true)')
        cfg = self.lua.eval('config("Tech.NavigationalDeflectorLevel2")')
        self.assertEqual(self.M.tech_for_config(cfg), self.M.HIDDEN)
        self.assertEqual(self.M.upgrade_tech("Navigational Deflector", 2), self.M.HIDDEN)
        self.lua.execute('widget("Bio Laboratory", true)')
        self.assertEqual(self.M.missing_tech("Bio Laboratory"), self.M.HIDDEN)

    def test_revealed_technology_is_named(self):
        # Negative twin: the same technology shown by name in the tree.
        self.lua.execute('widget("Navigational Deflector Level 2", false)')
        cfg = self.lua.eval('config("Tech.NavigationalDeflectorLevel2")')
        self.assertEqual(self.M.tech_for_config(cfg), "Navigational Deflector Level 2, Science")

    def test_tree_not_built_names_it(self):
        # No tree entries this session: named, as before.
        self.assertEqual(self.M.missing_tech("Bio Laboratory"), "Bio Laboratory, Science")

    def test_hidden_line_wording(self):
        self.assertEqual(self.M.research_words(self.M.HIDDEN), "Not yet revealed")
        self.assertEqual(self.M.research_words("Bio Laboratory, Science"), "Research Bio Laboratory, Science")

    # Casey's play, 2026-11-30: "1 bio-neural gel packs" in a build cost.
    def test_one_gel_pack_is_singular(self):
        self.assertEqual(self.M.res_name("BioneuralGelPack", 1), "bio-neural gel pack")
        self.assertEqual(self.M.res_name("BioneuralGelPack", 4), "bio-neural gel packs")
        self.assertEqual(self.M.res_name("Duranium", 1), "Duranium")

    # VM, 2026-11-30: a Dismantle refund said "Returns 1 bio-neural gel packs"
    # (its amount is "+1"). rooms.lua's cost lines, sign ignored.
    def test_refund_of_one_gel_pack_is_singular(self):
        rooms = self.lua.execute("return (require('rooms'))")
        self.assertEqual(rooms.gel_word("+1"), "bio-neural gel pack")
        self.assertEqual(rooms.gel_word("1"), "bio-neural gel pack")
        self.assertEqual(rooms.gel_word("+4"), "bio-neural gel packs")

    # Casey's play, 2026-12-04: the Shuttle bay upgrade said "Research
    # Shuttle bay Level 3, Engineering" with it researched. The game keeps
    # the Q Trials trees loaded too (/Game/STVoyager/Tech/Sandbox/..., listed
    # first by FindAllOf), where it is not researched; the campaign's
    # TT_Engineering said researched (probe in his game).
    def sandbox_copy_first(self, sandbox_mode):
        self.lua.execute(f"""
            local real = TREES[2]
            local copy = {{ IsValid = function() return true end,
                GetFullName = function() return "STVTechTree /Game/STVoyager/Tech/Sandbox/TechTree_Science_Sandbox.X" end,
                Name = real.Name, Techs = real.Techs,
                IsTechAlreadyResearched = function() return false end }}
            table.insert(TREES, 1, copy)
            RESEARCHED["Tech.NavigationalDeflectorLevel2"] = true
            GI = {{ IsValid = function() return true end, IsSandboxMode = function() return {str(sandbox_mode).lower()} end }}
            FindFirstOf = function(c) if c == "BP_STVGameInstance_C" then return GI end return nil end
        """)

    def test_campaign_ignores_the_q_trials_tree(self):
        self.sandbox_copy_first(False)
        cfg = self.lua.eval('config("Tech.NavigationalDeflectorLevel2")')
        self.assertIsNone(self.M.tech_for_config(cfg))
        self.assertIsNone(self.M.upgrade_tech("Navigational Deflector", 2))

    def test_q_trials_uses_its_own_tree(self):
        # Negative twin: in Q Trials the Sandbox tree is the one that counts.
        self.sandbox_copy_first(True)
        cfg = self.lua.eval('config("Tech.NavigationalDeflectorLevel2")')
        self.assertEqual(self.M.tech_for_config(cfg), "Navigational Deflector Level 2, Science")

    def test_no_match_says_nothing_more(self):
        # Negative twin: a room with no technology of its name gets nil.
        self.assertIsNone(self.M.missing_tech("Waste Disassembler"))


if __name__ == "__main__":
    unittest.main()
