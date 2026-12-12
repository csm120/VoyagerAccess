"""Enter in the tech tree's A to Z list keeps the player in the A to Z list.

Casey's play, 2026-12-11: Enter on an item of the A to Z list switched to
that item's category tab and left him there, so Up and Down after the panel
closed moved through that category, not the A to Z list. The game can only
show a technology's panel from its own tab, so the tab still changes; the
mod's list stays A to Z. Runs the real techtree.lua under lupa with its
local helpers replaced through their upvalues, as test_lua_techtree_tab_switch
does.
"""
import unittest

from tests.test_lua_techtree_opens import SCRIPTS, lupa
from tests.test_lua_techtree_tab_switch import STUBS as BASE_STUBS

STUBS = BASE_STUBS + r"""
clicked = {}
start_pressed = 0
local function button(path)
    return { IsValid = function() return true end,
        HandleButtonPressed = function() end, HandleButtonReleased = function() end,
        HandleButtonClicked = function() clicked[#clicked + 1] = path; panel = path end }
end
function StaticFindObject(path) if path and path:find("^btn:") then return button(path) end return nil end
start_b = { IsValid = function() return true end,
    HandleButtonPressed = function() end, HandleButtonReleased = function() end,
    HandleButtonClicked = function() start_pressed = start_pressed + 1 end }
local NAMES = { Engineering = { "Plasma Torch", "Bussard Collectors" }, Science = { "Astrometrics", "Holo Lab" } }
function setup_az(M)
    setup(M)
    local function set(name, value)
        assert(setlocal_any(M, name, value), name)
    end
    set("build", function()
        local out = {}
        for i, n in ipairs(NAMES[tab]) do
            -- shared: the game's categories reuse their grid buttons.
            local b = shared and ("btn:" .. (i - 1)) or ("btn:" .. tab .. ":" .. n)
            out[#out + 1] = { text = n .. ", tier 1, available", name = n, row = 0, col = i - 1,
                              state = "available", button = b }
        end
        return out
    end)
    set("tabs", function() return { { path = "Engineering", name = "Engineering", selected = tab == "Engineering" },
                                     { path = "Science", name = "Science", selected = tab == "Science" } } end)
    set("show_tab", function(path, fn)
        -- ignore_tab: the game ignored the tab change.
        if tab ~= path and not ignore_tab then tab = path; panel = false end
        -- defer: the grid refresh comes later, as in the game.
        if defer then pending = fn else fn() end
        return true
    end)
    set("selected_view", function() if panel then return {}, start_b, nil end return nil end)
    set("view_text", function() return "Panel " .. tostring(panel) .. "." end)
end
"""

# setlocal is local inside BASE_STUBS; expose a search over every public function.
EXPOSE = r"""
function setlocal_any(M, name, value)
    local function setlocal(fn, seen)
        if seen[fn] then return false end
        seen[fn] = true
        for i = 1, 255 do
            local n, v = debug.getupvalue(fn, i)
            if n == nil then break end
            if n == name then debug.setupvalue(fn, i, value) return true end
            if type(v) == "function" and setlocal(v, seen) then return true end
        end
        return false
    end
    local seen = {}
    for _, k in ipairs({ "request_look", "switch_tab", "enter" }) do
        if setlocal(M[k], seen) then return true end
    end
    return false
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class AzEnterTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + EXPOSE)
        self.M = self.lua.execute("return (require('techtree'))")
        self.g = self.lua.globals()
        self.g.setup_az(self.M)
        self.g.poll()                  # the tree opens on Engineering
        self.M.switch_tab(-1)          # Left past the first category: A to Z
        # A to Z: Astrometrics, Bussard Collectors, Holo Lab, Plasma Torch.
        self.M.step(1)                 # Bussard Collectors (Engineering)
        self.M.step(1)                 # Holo Lab (Science)

    def last(self):
        return self.g.said[len(self.g.said)][1]

    def test_setup_reached_the_az_list(self):
        # Guards a silent stub: the list really is A to Z, on Holo Lab.
        self.assertTrue(self.M.where().startswith("Tech tree, A to Z. Holo Lab, Science"), self.M.where())
        self.assertEqual(self.last(), "Holo Lab, Science, tier 1, available, 3 of 4")

    def test_enter_opens_the_item(self):
        self.M.enter()
        self.assertEqual(list(self.g.clicked.values()), ["btn:Science:Holo Lab"])

    def test_enter_keeps_the_az_list(self):
        self.M.enter()
        self.g.poll()                  # the panel is said
        self.assertTrue(self.M.where().startswith("Tech tree, A to Z. Holo Lab"), self.M.where())

    def test_panel_close_returns_to_the_az_item(self):
        self.M.enter()
        self.g.poll()
        self.g.panel = False
        self.g.poll()                  # Escape closed the panel
        self.assertEqual(self.last(), "Holo Lab, Science, tier 1, available, 3 of 4")
        self.M.step(1)
        self.assertEqual(self.last(), "Plasma Torch, Engineering, tier 1, available, 4 of 4")

    def test_second_enter_starts_the_research(self):
        self.M.enter()
        self.g.poll()
        self.M.enter()                 # Enter on the open panel: Start
        self.assertEqual(self.g.start_pressed, 1)
        self.assertEqual(len(self.g.clicked), 1)

    def test_enter_on_another_item_opens_it(self):
        self.M.enter()
        self.g.poll()
        self.M.step(1)                 # Plasma Torch (Engineering), panel still up
        self.M.enter()
        self.assertEqual(self.g.start_pressed, 0)
        self.assertEqual(list(self.g.clicked.values()), ["btn:Science:Holo Lab", "btn:Engineering:Plasma Torch"])
        self.assertTrue(self.M.where().startswith("Tech tree, A to Z. Plasma Torch"), self.M.where())

    def test_research_event_keeps_the_az_list(self):
        # The game's research-started event rebuilt the list from the shown
        # tab; in A to Z it updates the A to Z items instead.
        self.M.enter()
        self.g.poll()
        changed = self.g.getlocal(self.M.install, "research_changed")
        self.assertIsNotNone(changed)
        changed()
        self.assertTrue(self.M.where().startswith("Tech tree, A to Z. Holo Lab, Science"), self.M.where())

    # GPT review, 2026-12-12: the categories reuse their grid buttons, so
    # the open panel was judged by a button another technology shares.
    def test_shared_button_other_technology_opens_it(self):
        # Each Enter takes the shown tab's buttons (az_update): Holo Lab and
        # Bussard Collectors both get button 1.
        self.g.shared = True
        self.M.enter()                 # Holo Lab (Science, button 1)
        self.g.poll()
        self.M.step(-1)                # Bussard Collectors
        self.M.enter()                 # opens it (Engineering, button 1)
        self.g.poll()
        self.M.step(1)                 # Holo Lab again, Bussard's panel up
        self.M.enter()
        self.assertEqual(self.g.start_pressed, 0)
        self.assertEqual(len(self.g.clicked), 3)

    def test_shared_button_same_technology_still_starts(self):
        # Negative twin: Enter on the open technology itself still starts it.
        self.g.shared = True
        self.M.enter()
        self.g.poll()
        self.M.enter()
        self.assertEqual(self.g.start_pressed, 1)

    # GPT review: Up during the tab change opened the item left.
    def test_moved_during_the_tab_change_does_not_open_the_item_left(self):
        self.g.defer = True
        self.M.enter()                 # Holo Lab: Science shown later
        self.M.step(1)                 # Plasma Torch
        self.g.pending()
        self.assertEqual(len(self.g.clicked), 0)
        self.assertTrue(self.M.where().startswith("Tech tree, A to Z. Plasma Torch"), self.M.where())

    def test_unmoved_during_the_tab_change_opens_it(self):
        self.g.defer = True
        self.M.enter()
        self.g.pending()
        self.assertEqual(list(self.g.clicked.values()), ["btn:Science:Holo Lab"])

    # GPT re-review, 2026-12-12: Holo Lab, Bussard Collectors, Holo Lab with
    # the Science tab change ignored: Holo Lab's cached button is Bussard's in
    # Engineering, and the next Enter started Bussard's research.
    def test_ignored_tab_change_opens_nothing_and_starts_nothing(self):
        self.g.shared = True
        self.M.enter()                 # Holo Lab (Science, button 1)
        self.g.poll()
        self.M.step(-1)                # Bussard Collectors
        self.M.enter()                 # Engineering, button 1
        self.g.poll()
        self.M.step(1)                 # Holo Lab again
        self.g.ignore_tab = True
        self.M.enter()
        self.assertEqual(len(self.g.clicked), 2)
        self.assertEqual(self.last(), "Not opened. Press Enter again.")
        self.M.enter()
        self.assertEqual(self.g.start_pressed, 0)

    def test_category_enter_unchanged(self):
        # Negative twin: in a category list, Enter opens the item and the
        # list stays that category.
        self.M.switch_tab(1)           # Right from A to Z: the first category
        self.M.enter()
        self.assertEqual(list(self.g.clicked.values()), ["btn:Engineering:Plasma Torch"])
        self.assertTrue(self.M.where().startswith("Tech tree, Engineering."), self.M.where())


if __name__ == "__main__":
    unittest.main()
