"""system.lua: lines about the player's ship name the Equinox when it is flown.

Casey's Q Trial on the Equinox, 2026-12-18: Shift+Enter on the point the
ship was at said "Voyager is already at Debris Field". The ship is
BP_SectorEquinox_C there (system.PLAYER_SHIPS). Runs the real system.lua
under lupa with the stubs of test_lua_travel_status.
"""
import unittest

from tests.test_lua_travel_status import SCRIPTS, STUBS, lupa

EXTRA = r"""
ship_class = "BP_SectorEquinox_C"
local function ship()
    return { IsValid = function() return true end,
        GetFullName = function() return ship_class .. " /Game/Map.Map:PersistentLevel.Ship_1" end }
end
also_class = nil
function FindAllOf(cls)
    if cls == ship_class then return { ship() } end
    if cls == also_class then
        return { { IsValid = function() return true end,
            GetFullName = function() return also_class .. " /Game/Map.Map:PersistentLevel.Other_1" end } }
    end
    return {}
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
function find(M, name)
    for _, f in pairs(M) do
        if type(f) == "function" then
            local v = up(f, name)
            if v then return v end
        end
    end
end
"""


@unittest.skipIf(lupa is None, "lupa not installed")
class ShipNameTests(unittest.TestCase):
    def setUp(self):
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(f"package.path = {str(SCRIPTS / '?.lua')!r} .. ';' .. package.path")
        self.lua.execute(STUBS)
        self.lua.execute(EXTRA)
        self.M = self.lua.execute("return (require('system'))")
        self.g = self.lua.globals()
        self.already_at = self.g.find(self.M, "already_at")
        self.assertIsNotNone(self.already_at)

    def test_equinox_is_already_there(self):
        self.assertEqual(self.already_at("Debris Field", None), "Equinox is already at Debris Field")

    def test_voyager_is_already_there(self):
        # Negative twin: Voyager's Q Trials class keeps her name.
        self.g.ship_class = "BP_SectorVoyager_Sandbox_C"
        self.assertEqual(self.already_at("Debris Field", None), "Voyager is already at Debris Field")

    def test_on_equinox(self):
        self.assertTrue(self.M.on_equinox())
        self.g.ship_class = "BP_SectorVoyager_C"
        self.assertFalse(self.M.on_equinox())

    def test_voyager_flown_with_an_equinox_actor_in_the_level(self):
        # Opus review, 2026-12-18: any Equinox actor made it true, though
        # the map's own ship (voyager(), Voyager classes first) is Voyager.
        self.g.ship_class = "BP_SectorVoyager_C"
        self.g.also_class = "BP_SectorEquinox_C"
        self.assertFalse(self.M.on_equinox())
        self.assertEqual(self.already_at("Debris Field", None), "Voyager is already at Debris Field")

    def test_controlled_ship_is_the_equinox_with_a_voyager_actor_too(self):
        # GPT re-review, 2026-12-18: voyager() looks at Voyager classes first;
        # the game's own answer is STVJourneySubsystem.ControlledShip.
        self.g.ship_class = "BP_SectorVoyager_Sandbox_C"
        self.g.also_class = "BP_SectorEquinox_C"
        self.lua.execute("""
            local real = FindFirstOf
            local eq = FindAllOf("BP_SectorEquinox_C")[1]
            FindFirstOf = function(cls)
                if cls == "STVJourneySubsystem" then
                    return { IsValid = function() return true end, ControlledShip = eq,
                        IsTravelling = function() return false end }
                end
                return real(cls)
            end
        """)
        self.assertTrue(self.M.on_equinox())
        self.assertEqual(self.already_at("Debris Field", None), "Equinox is already at Debris Field")
        # GPT third review: Set course and travel use the same ship.
        voyager = self.g.find(self.M, "voyager")
        self.assertIn("BP_SectorEquinox_C", voyager().GetFullName())

    def test_ship_at_point_follows_the_controlled_ship(self):
        # GPT fourth review, 2026-12-18: ship_at_point had its own class
        # search (Voyager first); Voyager at Shipwreck, the controlled
        # Equinox at Debris, and Shipwreck said "already at".
        self.lua.execute("""
            local function at(name)
                local owner = { IsValid = function() return true end,
                    GetFullName = function() return "BP_Point_C /Game/M.M:PersistentLevel." .. name end }
                return { IsValid = function() return true end, GetOwner = function() return owner end }
            end
            local function actor(cls, point)
                return { IsValid = function() return true end, CurrentPOI = at(point),
                    GetFullName = function() return cls .. " /Game/M.M:PersistentLevel." .. cls .. "_1" end }
            end
            local voy, eq = actor("BP_SectorVoyager_Sandbox_C", "Shipwreck"), actor("BP_SectorEquinox_C", "Debris")
            FindAllOf = function(cls)
                if cls == "BP_SectorVoyager_Sandbox_C" then return { voy } end
                if cls == "BP_SectorEquinox_C" then return { eq } end
                return {}
            end
            FindFirstOf = function(cls)
                if cls == "STVJourneySubsystem" then
                    return { IsValid = function() return true end, ControlledShip = eq,
                        IsTravelling = function() return false end }
                end
            end
        """)
        ship_at_point = self.g.find(self.M, "ship_at_point")
        self.assertIsNotNone(ship_at_point)
        self.assertEqual(ship_at_point(), "/Game/M.M:PersistentLevel.Debris")


if __name__ == "__main__":
    unittest.main()
