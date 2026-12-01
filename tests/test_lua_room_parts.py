"""Room window Blueprint parts are read by name, never as obj.Field.

Two crashes on 2026-11-30 (Casey's play, 14:15 Navigational Deflector,
19:03 Hydroponics Bay) were UE4SS reading a field of a room window's
Blueprint widget: its property cache, keyed by class, can go stale when such
a class is unloaded and loaded again (Fable and GPT read both dumps). The mod
now finds these parts through the widget tree by name (rooms.parts_of). A
rough text check: each listed part may only be read from a variable set by
parts_of(...) or straight off a parts_of(...) call.
"""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROOMS = ROOT / "mod" / "VoyagerAccess" / "Scripts" / "rooms.lua"

PARTS = """NoRequirementYet_Crafting_Overlay ResourceAmount ResourceIcon Paused_IMG ProdOnHold_Container
RemainigCyclesCount_Text Selected_TXT CraftingCostRoot Duration ResourceImg Amount CraftingButton
ResearchName HeroPlaque HeroNameText HeroRoomText HeroStatSheet AttributeValue AttributeIcon
Text_ShuttleType RequiredCycles_Text StatusInfoText RemainingTextBlock ResourceImage CombatAllyName
AllyCombatPower DismissBtn_TXT PatientName Conditions RecoveryTime Image_75 EfficiencyReport
HullRepairEffectText WBP_ResourceChangeDisplay AmountText CurrentHullValue HullValuePerCycle CrewName
Condition Workplace CrewCount TradeOfferIndex DurationText remainingText ExpireTimeTextBox
TradeBlockedText ButtonName FillPercentBar WidgetSwitcher DescriptionText""".split()

ASSIGN = re.compile(r"local\s+(\w+)\s*=[^=\n]*\bparts_of\(")
READ = re.compile(r"(\)|\b\w+)\.(" + "|".join(PARTS) + r")\b")


def problems(src):
    allowed = set(ASSIGN.findall(src))
    out = []
    for n, line in enumerate(src.splitlines(), 1):
        code = line.split("--", 1)[0]
        for m in READ.finditer(code):
            owner = m.group(1)
            if owner == ")":
                before = code[:m.start() + 1]
                if "parts_of(" in before or "texts_under(" in before:
                    continue
            elif owner in allowed or owner in ("by", "M"):
                continue
            out.append(f"{n}: {owner}.{m.group(2)}")
    return out


class RoomPartsTests(unittest.TestCase):
    def test_check_can_fail(self):
        old = subprocess.run(["git", "show", "208a13b:mod/VoyagerAccess/Scripts/rooms.lua"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout
        self.assertTrue(old, "could not read the released rooms.lua")
        self.assertIn("lab.NoRequirementYet_Crafting_Overlay", " ".join(problems(old)))

    def test_room_parts_read_by_name(self):
        self.assertEqual(problems(ROOMS.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
