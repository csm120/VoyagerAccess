"""The tech tree recovers when its list is cleared while the tree is open.

Casey's play, 2026-12-11 15:52: R opened the tree and it was read ("Tech
tree, Engineering tab." and tier 1), then Up, Down, Tab and Enter were all
silent; Enter logged "enter: no focused button", so techtree.open() was
false: the list had been cleared (the poll's "not now" branch) while the tree
stayed open. Nothing built it again: a key asked for a look only while a list
existed, and the tree's BP_OnActivated does not come again while it is open.
(OPEN since 2026-12-01: 2 in about 13 opens in the VM.) Now the clear asks
for another look 0.4 s later, and a key asks for one whenever the game says
the tree is open. Runs the real techtree.lua under lupa.
"""
import unittest

from tests.test_lua_techtree_opens import SCRIPTS, lupa
from tests.test_lua_techtree_tab_switch import STUBS

DRIVE = r"""
delayed = {}
function ExecuteInGameThreadWithDelay(ms, fn) delayed[#delayed + 1] = fn end
function run_delayed() local d = delayed; delayed = {}; for _, f in ipairs(d) do f() end end
any_handlers = {}
before_handlers = {}
package.loaded["keys"] = { on_any = function(fn) any_handlers[#any_handlers + 1] = fn end,
    on_before = function(fn) before_handlers[#before_handlers + 1] = fn end }
function before_key(name) for _, f in ipairs(before_handlers) do f(name) end end
package.loaded["popups"] = { on_widget = function() end }
function key() for _, f in ipairs(any_handlers) do f() end end
tree_open = true
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class DeadAfterRTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS + DRIVE)
        self.M = self.lua.execute("return (require('techtree'))")
        self.g = self.lua.globals()
        self.g.setup(self.M)
        self.lua.execute("""
            local M = ...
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
            assert(setlocal(M.request_look, "open_now", function() return tree_open end))
        """, self.M)
        self.M.install()
        self.g.poll()                  # the tree opens and is read
        self.assertTrue(self.M.open())
        self.g.tree_open = False       # one look sees it closed for a moment
        self.g.poll()
        self.assertFalse(self.M.open())
        self.g.tree_open = True        # ...but it is still open
        self.mark = len(self.g.said)

    def test_cleared_list_is_built_again_shortly(self):
        self.g.run_delayed()
        self.assertTrue(self.M.open())
        self.assertEqual(self.g.said[self.mark + 1][1], "Tech tree, Engineering tab.")

    def test_a_key_builds_it_again(self):
        self.g.delayed = self.lua.table()   # the backstop look lost
        self.g.key()
        self.assertTrue(self.M.open())

    # GPT review, 2026-12-12: the key's own handler saw no list (on_any runs
    # after it). The before-key look builds it at once, nothing deferred.
    def test_list_built_before_the_key_is_routed(self):
        self.g.delayed = self.lua.table()
        self.lua.execute("ExecuteInGameThread = function() error('deferred') end")
        self.g.before_key("down")
        self.assertTrue(self.M.open())

    def test_before_key_leaves_a_closed_tree_alone(self):
        self.g.tree_open = False
        self.g.before_key("down")
        self.assertFalse(self.M.open())
        self.assertEqual(len(self.g.said), self.mark)

    # GPT re-review, 2026-12-12: the tree open with its grid empty for a
    # moment; the list cannot be built, and Down went to the view behind.
    def empty_grid(self):
        self.lua.execute("""
            local M = ...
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
            assert(setlocal(M.request_look, "build", function() return {} end))
        """, self.M)

    def before_taken(self, name):
        return any(f(name) is True for f in self.g.before_handlers.values())

    def test_empty_grid_keeps_the_key_from_the_view_behind(self):
        self.empty_grid()
        self.assertTrue(self.before_taken("down"))
        self.assertFalse(self.M.open())
        self.assertEqual(self.g.said[len(self.g.said)][1], "The tech tree list is not ready yet.")

    def test_empty_grid_leaves_other_keys(self):
        # Negative twin: a key the tree does not use goes on as before.
        self.empty_grid()
        self.assertFalse(self.before_taken("c"))

    def test_built_list_takes_nothing(self):
        # Negative twin: once built, the key goes to the tree's own handler.
        self.assertFalse(self.before_taken("down"))
        self.assertTrue(self.M.open())

    def test_empty_grid_backspace_closes_the_tree(self):
        # GPT 6.3 re-review: no test failed with this path removed.
        self.empty_grid()
        self.lua.execute("local M = ... ; M.back = function() backed = true end", self.M)
        self.assertTrue(self.before_taken("backspace"))
        self.assertTrue(self.g.backed)

    # GPT 6.3 re-review, 2026-12-12: the Tech Tree tutorial up over an
    # empty grid; Down and Enter said "not ready" instead of browsing and
    # closing the tutorial. The mod's own lists keep their keys too.
    def test_empty_grid_tutorial_keeps_its_keys(self):
        self.empty_grid()
        self.lua.execute("package.loaded['popups'].tutorial_open = function() return true end")
        self.assertFalse(self.before_taken("down"))
        self.assertFalse(self.before_taken("enter"))

    def test_empty_grid_mod_lists_keep_their_keys(self):
        self.empty_grid()
        for mod in ("hotkeys", "whatsnew", "credits"):
            with self.subTest(mod=mod):
                self.lua.execute(f"package.loaded[{mod!r}] = {{ open = function() return true end }}")
                self.assertFalse(self.before_taken("down"))
                self.lua.execute(f"package.loaded[{mod!r}] = {{ open = function() return false end }}")

    def test_really_closed_stays_closed(self):
        # Negative twin: a tree that did close is not read again.
        self.g.tree_open = False
        self.g.run_delayed()
        self.g.key()
        self.assertFalse(self.M.open())
        self.assertEqual(len(self.g.said), self.mark)


if __name__ == "__main__":
    unittest.main()
