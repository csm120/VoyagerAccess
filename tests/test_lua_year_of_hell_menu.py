"""focus.lua: Enter on the main menu's YEAR OF HELL opens its profiles.

Patch 2.3 (build 27110630, 2026-12-09) added YEAR OF HELL to the main menu.
In the VM the mod's Enter only selected it ("YEAR OF HELL, selected", then
"Already selected.") and nothing opened, as CAMPAIGN did before 2026-10-14;
a real mouse click opened Profile 01 to 03. The game's panels are
ESTVMainMenuContentPanelItems YearOfHellProfiles (7) and YearOfHellSaves (8).
The same patch replaced the save window's bIsSandbox and the profile
button's bIsSandboxButton with GameMode (ESTVGameModeType: Campaign 0,
Sandbox 1, YearOfHell 2), so the mod's bIsSandbox no longer reached the
game. Runs the real focus.lua under lupa (open_panel_for, found as an
upvalue).
"""
import unittest

from tests.test_lua_escape_repeat import SCRIPTS, STUBS, lupa

MENU = r"""
local PANELS = { NONE = 0, Settings = 1, DLC = 2, CampaignProfiles = 3, CampaignSaves = 4,
    SandboxProfiles = 5, SandboxSaves = 6, YearOfHellProfiles = 7, YearOfHellSaves = 8 }
local enum = { IsValid = function() return true end, ForEachName = function(_, fn)
    for k, v in pairs(PANELS) do fn({ ToString = function() return "ESTVMainMenuContentPanelItems::" .. k end }, v) end
end }
function StaticFindObject(p) if p:find("ESTVMainMenuContentPanelItems", 1, true) then return enum end end
local function fname(s) return { ToString = function() return s end } end
local function class(s) return { GetFName = function() return fname(s) end } end
shown = {}
save_window = { IsValid = function() return true end, OnSaveSlotsChanged = function() end }
menu = { IsValid = function() return true end, GetClass = function() return class("WBP_MainMenu_C") end,
    ShowContentPanel = function(_, p) shown[#shown + 1] = p end, SectorSaveWindow = save_window }
local tree = { GetOuter = function() return menu end }
function button(name, cls, mode)
    return { IsValid = function() return true end, GetOuter = function() return tree end,
        GetFName = function() return fname(name) end, GetClass = function() return class(cls or "WBP_LCARS_Button_C") end,
        GetParent = function() return nil end, ProfileIndex = 0, GameMode = mode }
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class YearOfHellMenuTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(MENU)
        self.M = self.lua.execute("return (require('focus'))")
        self.open = self.lua.execute("""
            local M = ...
            local seen, found = {}, nil
            local function scan(f)
                if seen[f] or found then return end
                seen[f] = true
                for i = 1, 255 do
                    local n, v = debug.getupvalue(f, i)
                    if n == nil then break end
                    if n == "open_panel_for" and type(v) == "function" then found = v return end
                    if type(v) == "function" then scan(v) end
                end
            end
            for _, f in pairs(M) do if type(f) == "function" then scan(f) end end
            return found
        """, self.M)
        self.assertIsNotNone(self.open, "open_panel_for not found")
        self.g = self.lua.globals()

    def last_panel(self):
        s = self.g.shown
        return s[len(s)] if len(s) else None

    def test_year_of_hell_opens_its_profiles(self):
        self.assertIsNotNone(self.open(self.g.button("YearOfHellButton")))
        self.assertEqual(self.last_panel(), 7)

    def test_year_of_hell_without_the_dlc_is_left_to_the_game(self):
        # Fable review: without the DLC the game marks the button unusable.
        b = self.g.button("YearOfHellButton")
        self.lua.execute("local b = ... b.GetLocked = function() return true end", b)
        self.assertIsNone(self.open(b))
        self.assertIsNone(self.last_panel())
        b2 = self.g.button("YearOfHellButton")
        self.lua.execute("local b = ... b.GetIsEnabled = function() return false end", b2)
        self.assertIsNone(self.open(b2))

    def test_campaign_still_opens_campaign_profiles(self):
        # Negative twin: CAMPAIGN keeps its own panel.
        self.open(self.g.button("CampaignButton"))
        self.assertEqual(self.last_panel(), 3)

    def test_year_of_hell_profile_opens_its_saves_with_its_mode(self):
        self.open(self.g.button("Profile", "WBP_Button_SaveProfile_C", 2))
        self.assertEqual(self.last_panel(), 8)
        self.assertEqual(self.g.save_window.GameMode, 2)

    def test_q_trials_profile_opens_sandbox_saves_with_its_mode(self):
        self.open(self.g.button("Profile", "WBP_Button_SaveProfile_C", 1))
        self.assertEqual(self.last_panel(), 6)
        self.assertEqual(self.g.save_window.GameMode, 1)

    def test_campaign_profile_opens_campaign_saves(self):
        self.open(self.g.button("Profile", "WBP_Button_SaveProfile_C", 0))
        self.assertEqual(self.last_panel(), 4)
        self.assertEqual(self.g.save_window.GameMode, 0)


if __name__ == "__main__":
    unittest.main()
