"""Switching tabs with a technology's panel open says the new tab, uncut.

Casey's play, 2026-12-03: with a technology's details open, Left or Right
said the new tab's name and the panel's close at once said the old list
item over it, so the tab name was cut off (twice). Runs the real
techtree.lua under lupa with its local helpers replaced through their
upvalues (the tree's widgets are not stubbed). Both orders are tried: the
tab's grid refresh before the poll that sees the panel gone, and after.
"""
import unittest

from tests.test_lua_techtree_opens import SCRIPTS, lupa

STUBS = r"""
print = function() end
said = {}
package.preload["speech"] = function() return { say = function(t, i) said[#said + 1] = { t, i and true or false } end } end
package.preload["tr"] = function()
    local function fill(t, ...)
        local args, i = { ... }, 0
        return (t:gsub("{[ns]}", function() i = i + 1 return tostring(args[i]) end))
    end
    return { word = function(s) return s end, fill = fill, line = function(s) return s end }
end
package.preload["hints"] = function() return { text = function() return "" end } end
for _, m in ipairs({ "screen", "crumb", "focus", "view", "help", "popups", "keys", "language" }) do
    package.preload[m] = function() return setmetatable({}, { __index = function() return function() return nil end end }) end
end
function RegisterHook() end
function FindAllOf() return {} end
function FindFirstOf() return nil end
function StaticFindObject() return nil end
function ExecuteInGameThread(fn) fn() end
function ExecuteInGameThreadWithDelay() end

panel, tab, hide_on_click = false, "Engineering", true
grid_waiting = {}
local function setlocal(fn, name, value, seen)
    seen = seen or {}
    if seen[fn] then return false end
    seen[fn] = true
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then debug.setupvalue(fn, i, value) return true end
        if type(v) == "function" and setlocal(v, name, value, seen) then return true end
    end
    return false
end
function getlocal(fn, name, seen)
    seen = seen or {}
    if seen[fn] then return nil end
    seen[fn] = true
    for i = 1, 255 do
        local n, v = debug.getupvalue(fn, i)
        if n == nil then break end
        if n == name then return v end
        if type(v) == "function" then
            local r = getlocal(v, name, seen)
            if r ~= nil then return r end
        end
    end
end
function setup(M)
    local function set(name, value)
        assert(setlocal(M.request_look, name, value) or setlocal(M.switch_tab, name, value), name)
    end
    set("open_now", function() return true end)
    set("build", function() return { { text = tab .. " item one", name = "one", state = "available" },
                                      { text = tab .. " item two", name = "two", state = "available" } } end)
    set("tab_name", function() return tab end)
    set("tabs", function() return { { path = "a", name = "Engineering", selected = tab == "Engineering" },
                                     { path = "b", name = "Science", selected = tab == "Science" },
                                     { path = "c", name = "Tactical", selected = tab == "Tactical" } } end)
    set("selected_view", function() if panel then return {}, nil, nil end return nil end)
    set("view_text", function() return "Panel text." end)
    set("after_grid", function(fn) grid_waiting[#grid_waiting + 1] = fn end)
    -- The Next tab button: the game hides the panel and changes the tab.
    local next_b = { IsValid = function() return true end,
        HandleButtonPressed = function() end, HandleButtonReleased = function() end,
        HandleButtonClicked = function() if hide_on_click then panel = false end; tab = "Science" end }
    set("tree_view", function() return { NextTabButton = next_b } end)
    poll = getlocal(M.request_look, "poll")
    assert(poll, "poll")
end
function grid() local l = grid_waiting; grid_waiting = {}; for _, f in ipairs(l) do f() end end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class TabSwitchWithPanelTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.M = self.lua.execute("return (require('techtree'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)
        self.g.poll()                 # the tree opens
        self.g.panel = True
        self.g.poll()                 # a technology's panel opens
        self.mark = len(self.g.said)

    def said_since(self):
        out = []
        for i in range(self.mark + 1, len(self.g.said) + 1):
            e = self.g.said[i]
            out.append((e[1], e[2]))
        return out

    def test_opened_and_panel_said(self):
        # The setup really went through the poll (guards a silent stub).
        self.assertEqual(self.g.said[self.mark][1], "Panel text.")

    def test_grid_then_poll_tab_name_not_cut(self):
        self.M.switch_tab(1)
        self.g.grid()
        self.g.poll()
        self.assertEqual(self.said_since(), [("Science tab", True), ("Science item one, 1 of 2", False)])

    def test_poll_then_grid_tab_name_said(self):
        self.M.switch_tab(1)
        self.g.poll()
        self.g.grid()
        self.assertEqual(self.said_since(), [("Science tab", True), ("Science item one, 1 of 2", False)])

    def test_grid_while_the_old_panel_still_shows(self):
        # GPT and Fable reviews, 2026-12-03: the grid refreshed with the old
        # panel still up; its later close said the item over the tab name.
        self.g.hide_on_click = False
        self.M.switch_tab(1)
        self.g.grid()
        self.g.poll()          # panel still shown, same text: nothing
        self.g.panel = False
        self.g.poll()          # now it closes
        self.assertEqual(self.said_since(), [("Science tab", True), ("Science item one, 1 of 2", False)])

    def test_escape_closing_the_panel_says_the_item(self):
        # Negative twin: the panel closed with no tab switch says the list again.
        self.g.panel = False
        self.g.poll()
        self.assertEqual(self.said_since(), [("Engineering item one, 1 of 2", True)])

    def test_a_later_escape_still_says_the_item(self):
        # After a tab switch, the next panel's close is said as before.
        self.M.switch_tab(1)
        self.g.grid()
        self.g.poll()
        self.g.panel = True
        self.g.poll()
        self.g.panel = False
        self.g.poll()
        self.assertEqual(self.said_since()[-1], ("Science item one, 1 of 2", True))


if __name__ == "__main__":
    unittest.main()
