"""system.lua: the Sector Map lists the sector exits a sighted player sees.

Casey's Q Trial on the Equinox, 2026-12-18: "Krowtonan Guard: Leave the
sector via the designated exit", and "I find no exit". The exit is a
BP_STVSectorExit_C (ASTVSectorExit, a free object of the Sector Map, not a
point inside a star system); the Sector Map list took star systems only. Of
the four exits in that sector, one had its event Activatable and three
BlockedInvisible (probe of Casey's game). Only the shown one is listed, and
exits are never in the System Map's list. Runs the real system.lua under
lupa with the stubs of test_lua_travel_status.
"""
import unittest

from tests.test_lua_travel_status import SCRIPTS, STUBS, lupa

EXTRA = r"""
local loc = { X = 0, Y = 0 }
local STATES = { [2] = "ESTVEventState::Activatable", [0] = "ESTVEventState::BlockedInvisible",
    [5] = "ESTVEventState::Completed", [7] = "ESTVEventState::Failed", [9] = "ESTVEventState::None" }
hide_next = false
local E = { GetNameByValue = function(_, v) return { ToString = function() return STATES[v] end } end }
local ids = {}
local es = { IsValid = function() return true end, GetEventStateById = function(_, id) return ids[id] end }
local journey = { IsValid = function() return true end, IsTravelling = function() return false end }
function FindFirstOf(cls)
    if cls == "STVEventSubsystem" then return es end
    if cls == "STVJourneySubsystem" then return journey end
end
function StaticFindObject(p) if p:find("ESTVEventState", 1, true) then return E end end
local n = 0
local function poi(cls, state)
    n = n + 1
    local i = n
    local id = { ToString = function() return "Quest -> " .. i end }
    ids[id] = state
    local actor = { bHidden = hide_next, IsValid = function() return true end,
        GetClass = function() return { GetFName = function() return { ToString = function() return cls end } end } end,
        K2_GetActorLocation = function() return loc end,
        GetFullName = function() return cls .. " /Game/Map.Map:PersistentLevel." .. cls .. "_" .. i end }
    return { IsValid = function() return true end, GetOwner = function() return actor end,
        EventIds = { ForEach = function(_, fn) fn(1, { get = function() return id end }) end },
        GetFullName = function() return "STVPointOfInterestBase /Game/Map.Map:PersistentLevel.Poi_" .. i end }
end
pois = {}
function FindAllOf(cls) if cls == "STVPointOfInterestBase" then return pois end return {} end
function add(cls, state) pois[#pois + 1] = poi(cls, state) end
function classes(list)
    local out = {}
    for i, p in ipairs(list) do out[i] = p.actor:GetClass():GetFName():ToString() end
    return table.concat(out, ",")
end
local function up(fn, name, seen)
    seen = seen or {}
    if seen[fn] then return nil end
    seen[fn] = true
    for i = 1, 255 do
        local k, v = debug.getupvalue(fn, i)
        if k == nil then break end
        if k == name then return v end
        if type(v) == "function" then
            local a = up(v, name, seen)
            if a then return a end
        end
    end
end
function find_points(M)
    for _, f in pairs(M) do
        if type(f) == "function" then
            local v = up(f, "points")
            if v then return v end
        end
    end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class SectorExitTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(EXTRA)
        self.M = self.lua.execute("return (require('system'))")
        self.g = self.lua.globals()
        self.points = self.g.find_points(self.M)
        self.assertIsNotNone(self.points)
        self.g.add("BP_STVSolarSystem_C", 2)
        self.g.add("BP_STVSectorExit_C", 2)      # the designated exit, shown
        self.g.add("BP_STVSectorExit_C", 0)      # the civilians' exit, not yet shown
        self.g.add("BP_Planet_C", 2)             # a point inside a system

    def on_sector_map(self, yes):
        self.lua.execute("local M = ...; M.sector = function() return %s end" % ("true" if yes else "false"), self.M)

    def test_sector_map_lists_the_shown_exit(self):
        self.on_sector_map(True)
        self.assertEqual(self.g.classes(self.points()), "BP_STVSolarSystem_C,BP_STVSectorExit_C")

    def test_only_a_live_exit_counts(self):
        # GPT review, 2026-12-18: an unhidden exit whose event is None,
        # Completed or Failed was listed (no "Invisible" in the name).
        self.on_sector_map(True)
        for st in (5, 7, 9):
            self.g.add("BP_STVSectorExit_C", st)
        self.assertEqual(self.g.classes(self.points()), "BP_STVSolarSystem_C,BP_STVSectorExit_C")

    def test_hidden_activatable_exit_is_not_listed(self):
        # What the probe of Casey's game found: the designated exit hidden.
        self.lua.execute("pois = {}; hide_next = true; add('BP_STVSectorExit_C', 2); hide_next = false")
        self.on_sector_map(True)
        self.assertEqual(self.g.classes(self.points()), "")

    def test_system_map_lists_no_exit(self):
        # Negative twin: the System Map keeps its own points, exits left out.
        self.on_sector_map(False)
        self.assertEqual(self.g.classes(self.points()), "BP_Planet_C")


if __name__ == "__main__":
    unittest.main()
