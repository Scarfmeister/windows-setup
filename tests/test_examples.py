"""Run the field editors with synthetic data and no planner process."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QWidget

from editor.help import example, SETTINGS
from editor.views import SCHEMA, StorageForm, ValueDialog, lookup
from editor.pages import InventoryDialog, LocalPage
from editor.window import ask_text
from editor.gitview import GitView


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_all_text_and_numeric_settings(self):
        for key in SETTINGS:
            rule = lookup(SCHEMA, key.replace("machine.", "profile.", 1))
            if key == "site.prompt":
                continue
            if rule in ("text", "list", "sandbox", "path", "computer", "segment", "folders",
                        "unc", "accounts", "cidrs", "nullable", "reference", "hours") or ".." in rule:
                self.assertTrue(example(key), key)

    def test_values_are_unchanged(self):
        for path, rule, value in [("network.share.path", "path", ""),
                                  ("windows.pdfReader", "text", "Custom Reader"),
                                  ("maintenance.audit.daily", "list", []),
                                  ("windows.python.commands", "list", ["python"])]:
            dialog = ValueDialog(None, path, rule, value)
            self.assertEqual(dialog.control.placeholderText(), example(path))
            self.assertIn(example(path), dialog.control.toolTip())
            dialog.submit()
            self.assertEqual(dialog.value, value)

    def test_other_forms(self):
        owner = QWidget()
        owner.ws = type("Workspace", (), {"shared": {"applications": {"apps": {}}}})()
        owner.preview = lambda: None
        forms = [InventoryDialog(owner), LocalPage(owner), StorageForm("volume", None), GitView(owner)]
        for form in forms:
            for field in form.findChildren(QLineEdit) + form.findChildren(QPlainTextEdit):
                if field.isReadOnly():
                    continue
                self.assertIn("Example", field.placeholderText(), field.accessibleName())
                if isinstance(field, QPlainTextEdit):
                    self.assertEqual(field.toPlainText(), "")
                elif field.text() != "Other":
                    self.assertEqual(field.text(), "")

    def test_cancel_name(self):
        seen = []
        def cancel():
            dialog = self.app.activeModalWidget()
            seen.append(dialog.findChild(QLineEdit).placeholderText())
            dialog.reject()
        QTimer.singleShot(0, cancel)
        self.assertEqual(ask_text(None, "Name", "Computer", "profile.name"), ("", False))
        self.assertEqual(seen, [example("profile.name")])
