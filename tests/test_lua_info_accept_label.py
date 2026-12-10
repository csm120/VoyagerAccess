"""Patch 2.3's two new info windows do not read their ACCEPT button's label
as part of their text.

VM, 2026-12-09: the Gray Mode restore window was said "Warp Core in Gray
Mode. Deuterium reserves ... choose a tier yourself. RESTORE", and the Year
of Hell warning "Year of Hell. ACCEPT. Year of Hell is a mini-campaign ...".
The label is the window's AcceptButton (live paths read in the VM), which the
button list says anyway ("RESTORE, 3 of 3"). Runs the real popups.lua under
lupa with the widget walk stubbed; that the live walk gives these paths was
read in the VM.
"""
import unittest

try:
    import lupa
except ImportError:  # pragma: no cover
    lupa = None

from tests.test_lua_crew_loss_rooms import SCRIPTS, STUBS

WALK = r"""
local TEXTC = StaticFindObject("/Script/UMG.TextBlock")
WALKED = {}
local function tw(path, text)
    return {
        IsValid = function() return true end,
        IsA = function(_, c) return c == TEXTC end,
        GetText = function() return { ToString = function() return text end } end,
        GetFName = function() return { ToString = function() return path:match("([^%.]+)$") end } end,
        GetFullName = function() return "CommonTextBlock " .. path end,
    }
end
package.loaded["screen"].walk = function(_, fn)
    for _, t in ipairs(WALKED) do fn(tw(t[1], t[2])) end
end
function parts_text(root)
    local out = {}
    for _, p in ipairs(require("popups").parts_under(root)) do out[#out + 1] = p.text end
    return table.concat(out, " | ")
end
"""


def rows(root, accept):
    t = root + ".WidgetTree_1."
    return [
        [t + "HeaderText", "Warp Core in Gray Mode"],
        [t + "DescriptionText", "Deuterium reserves are sufficient again."],
        [t + "AcceptButton.WidgetTree_2.CommonTextBlock_30", accept],
        [t + "AlternativeButton.WidgetTree_3.CommonTextBlock_30", "ENTER SHIP"],
        [t + "CloseButton.WidgetTree_4.CommonTextBlock_30", "STAY IN GRAY MODE"],
    ]


@unittest.skipIf(lupa is None, "lupa not installed")
class InfoAcceptLabelTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute("require('popups')")
        self.lua.execute(WALK)

    def said(self, root, accept="RESTORE"):
        self.lua.globals().WALKED = self.lua.table_from([self.lua.table_from(r) for r in rows(root, accept)])
        return self.lua.globals().parts_text(root)

    def test_gray_mode_leaves_out_restore(self):
        got = self.said("/Engine/Transient.GameEngine_1:WBP_GreyModeRestoreInfoWidget_C_7")
        self.assertIn("Deuterium reserves", got)
        self.assertNotIn("RESTORE", got)

    def test_year_of_hell_warning_leaves_out_accept(self):
        got = self.said("/Engine/Transient.GameEngine_1:WBP_YearOfHellWarningInfoWidget_C_7", "ACCEPT")
        self.assertNotIn("ACCEPT", got)

    def test_other_window_keeps_its_accept_text(self):
        # Negative twin: older windows are read as before.
        got = self.said("/Engine/Transient.GameEngine_1:WBP_SectorExitEventWidget_C_7", "LEAVE SECTOR")
        self.assertIn("LEAVE SECTOR", got)


if __name__ == "__main__":
    unittest.main()
