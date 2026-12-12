"""patch_check --fields: fields and enum values the mod uses that a game patch
removed from a class still in the dump.

Patch 2.3 (2026-12-09) replaced the save window's bIsSandbox with GameMode;
--hooks (functions and events) stayed clean and the mod's write failed in its
pcall without a word.
"""
import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("patch_check", ROOT / "tools" / "patch_check.py")
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)

SAVE_OLD = """
UCLASS()
class USTVLoadSectorSaveWindow : public UUserWidget {
public:
    UPROPERTY(EditAnywhere)
    bool bIsSandbox;
    UPROPERTY(EditAnywhere)
    int32 ProfileIndex;
    UFUNCTION()
    void OnSaveSlotsChanged();
};
"""
SAVE_NEW = SAVE_OLD.replace("bool bIsSandbox;", "ESTVGameModeType GameMode;")
ENUM_OLD = """
UENUM()
enum class ESTVMainMenuContentPanelItems : uint8 {
    NONE,
    CampaignProfiles,
    SandboxSaves,
};
"""
ENUM_NEW = ENUM_OLD.replace("    SandboxSaves,\n", "")
OTHER = "class UOther : public UObject {\n    UPROPERTY()\n    float Widthish;\n};\n"


def zip_of(folder, name, files):
    p = Path(folder) / name
    with zipfile.ZipFile(p, "w") as z:
        for stem, text in files.items():
            z.writestr(f"UHTHeaderDump/STVoyager/Public/{stem}.h", text)
    return p


class FieldCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.used = {"bIsSandbox": ["focus.lua"], "ProfileIndex": ["focus.lua"],
                     "SandboxSaves": ["focus.lua"], "Widthish": ["ship.lua"]}

    def check(self, old, new):
        o = zip_of(self.tmp.name, "old.zip", old)
        n = zip_of(self.tmp.name, "new.zip", new)
        return pc.check_fields(pc.header_texts(o), pc.header_texts(n), self.used)

    def test_renamed_field_is_reported(self):
        gone = self.check({"STVLoadSectorSaveWindow": SAVE_OLD}, {"STVLoadSectorSaveWindow": SAVE_NEW})
        self.assertEqual([g[0] for g in gone], ["bIsSandbox"])
        self.assertEqual(gone[0][1], ["STVLoadSectorSaveWindow"])
        self.assertEqual(gone[0][2], ["focus.lua"])

    def test_removed_enum_value_is_reported(self):
        gone = self.check({"ESTVMainMenuContentPanelItems": ENUM_OLD}, {"ESTVMainMenuContentPanelItems": ENUM_NEW})
        self.assertEqual([g[0] for g in gone], ["SandboxSaves"])

    def test_same_dump_reports_nothing(self):
        # Negative twin: no change, nothing reported.
        files = {"STVLoadSectorSaveWindow": SAVE_OLD, "ESTVMainMenuContentPanelItems": ENUM_OLD}
        self.assertEqual(self.check(files, files), [])

    def test_class_missing_from_new_dump_is_not_a_removal(self):
        # A dump holds only classes loaded when it was taken.
        self.assertEqual(self.check({"STVLoadSectorSaveWindow": SAVE_OLD, "Other": OTHER},
                                    {"STVLoadSectorSaveWindow": SAVE_OLD}), [])

    def test_field_moved_to_another_class_is_not_a_removal(self):
        moved = OTHER.replace("float Widthish;", "float Widthish;\n    bool bIsSandbox;")
        self.assertEqual(self.check({"STVLoadSectorSaveWindow": SAVE_OLD, "Other": OTHER},
                                    {"STVLoadSectorSaveWindow": SAVE_NEW, "Other": moved}), [])

    def test_unused_removed_field_is_not_reported(self):
        self.used.pop("bIsSandbox")
        self.assertEqual(self.check({"STVLoadSectorSaveWindow": SAVE_OLD}, {"STVLoadSectorSaveWindow": SAVE_NEW}), [])

    def test_lua_names_found(self):
        src = 'w.bIsSandbox = true\nlocal x = b.GameMode\npanel("CampaignProfiles", 3)\nb:GetName()\nlocal s = "Hello world"\n'
        names = pc.names_in_lua_text(src)
        self.assertIn("bIsSandbox", names)
        self.assertIn("GameMode", names)
        self.assertIn("CampaignProfiles", names)
        self.assertNotIn("GetName", names)
        self.assertNotIn("Hello world", names)


if __name__ == "__main__":
    unittest.main()
