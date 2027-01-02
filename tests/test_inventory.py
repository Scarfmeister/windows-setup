"""Exercise the dialog offline. No WinGet installation or network access required."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from editor.inventory import new_id, package_ids
from editor.pages import InventoryDialog
from editor.model import ROOT, read


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.owner = QWidget()
        self.apps = read(ROOT / "config/applications.json")["apps"]
        self.owner.ws = SimpleNamespace(shared={"applications": {"apps": self.apps}})
        self.addCleanup(self.owner.deleteLater)

    def test_ids(self):
        self.assertEqual(new_id("  My / App! ", {"myapp": {}, "MyApp-2": {}}), "MyApp-3")
        self.assertEqual(new_id("C++", {}), "C++")
        self.assertEqual(new_id(" !! ", {}), "")
        self.assertEqual(len(new_id("X"*120, {"X"*96: {}})), 96)
        d = InventoryDialog(self.owner, "Discord", copy=True)
        d.inputs["displayName"].setText("Chat Tool!")
        d.submit()
        self.assertEqual(d.ident, "ChatTool")
        self.assertEqual(d.record["displayName"], "Chat Tool!")

    def test_rename_and_existing_ids(self):
        for key in self.apps:
            d = InventoryDialog(self.owner, key)
            self.assertEqual(d.identifier(), key)
            self.assertNotIn("function", d.inputs)
            d.deleteLater()
        d = InventoryDialog(self.owner, "KDE Connect")
        d.inputs["displayName"].setText("Phone transfer")
        d.submit()
        self.assertEqual(d.ident, "KDE Connect")

    def test_methods(self):
        d = InventoryDialog(self.owner)
        f = d.inputs
        f["displayName"].setText("My App")
        f["package"].setEditText("Example.App")
        f["update"].setCurrentText("WinGet")
        for method in ("vendor", "portable"):
            f["method"].setCurrentText(method)
            self.assertFalse(f["package"].isEnabled())
            self.assertEqual(f["update"].findText("WinGet"), -1)
            self.assertGreaterEqual(f["update"].findText("Check at app launch"), 0)
        f["method"].setCurrentText("winget")
        self.assertEqual(f["package"].currentText(), "Example.App")
        self.assertEqual(f["update"].currentText(), "WinGet")
        f["method"].setCurrentText("steam")
        d.submit()
        self.assertNotIn("package", d.record)
        self.assertEqual(d.record["update"], "Handled by Steam")

    def test_requires(self):
        d = InventoryDialog(self.owner, "Discord")
        req = d.inputs["requires"]
        self.assertLess(req.picker.findData("Discord"), 0)
        req.picker.activated.emit(req.picker.findData("Steam"))
        self.assertLess(req.picker.findData("Steam"), 0)
        self.assertEqual(req.selected, ["Steam"])
        req.rows.itemAt(0).widget().findChild(QPushButton).click()
        self.assertEqual(req.selected, [])
        req.picker.activated.emit(req.picker.findData("Firefox"))
        d.submit()
        self.assertEqual(d.record["requires"], ["Firefox"])

    def test_search_arguments_and_stale_results(self):
        from unittest.mock import MagicMock
        d = InventoryDialog(self.owner)
        d.inputs["displayName"].setText("My App")
        picker = d.packages
        first, second = MagicMock(), MagicMock()
        with patch("editor.inventory.shutil.which", return_value="winget.exe"), patch(
                "editor.inventory.QProcess", side_effect=[first, second]):
            picker.search()
            self.assertEqual(first.start.call_args.args[1], ["search", "--query", "My App",
                             "--source", "winget", "--count", "30", "--disable-interactivity"])
            first.readAllStandardOutput.return_value = b"Name    Id          Version\n--------------------\nDemo    Demo.Test   1.0\n"
            picker.complete(first, 0)
            self.assertEqual(second.start.call_args.args[1][2], "MyApp")
            d.inputs["displayName"].setText("Other")
            picker.complete(second, 0)
            self.assertEqual(picker.field.count(), 0)
            self.assertTrue(picker.find.isEnabled())

    def test_search_and_manual_id(self):
        output = ("Loading...\rName         Id              Version\n"
                  "-------------------------------------\n"
                  "Player       VideoLAN.VLC    3.0\n"
                  "Player beta  Example.Beta    2.0\n"
                  "Other        Example.Trunc…  1.0\n")
        ids = package_ids(output)
        self.assertEqual(ids, ["VideoLAN.VLC", "Example.Beta"])
        self.assertEqual(package_ids("No matches"), [])
        d = InventoryDialog(self.owner)
        d.inputs["displayName"].setText("My App")
        d.packages.field.setEditText("My.App")
        d.packages.replace(ids)
        self.assertEqual(d.packages.field.currentText(), "My.App")
        with patch("editor.inventory.shutil.which", return_value=None):
            d.packages.find.click()
        self.assertIn("unavailable", d.packages.note.text())
        d.submit()
        self.assertEqual(d.record["package"], "My.App")
