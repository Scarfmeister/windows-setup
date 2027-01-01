"""Check the shipped English help without Qt or a Windows host."""
import unittest

from editor import help as catalog
from editor.model import ROOT, read


class HelpTextTests(unittest.TestCase):
    def test_inventory_summaries(self):
        for key, app in read(ROOT / "config/applications.json")["apps"].items():
            with self.subTest(key=key):
                self.assertEqual(app["description"], catalog.entry("applications", key)["short"])

    def test_rendered_help(self):
        self.assertEqual(catalog.coverage()["issues"], [])
        for (group, key), record in catalog.DATA.items():
            with self.subTest(group=group, key=key):
                tip = record["tooltip"]
                self.assertNotEqual(tip, record.get("short"))
                self.assertIn(tip, catalog.details(group, key))
                if group != "interface":
                    self.assertIn(record["short"], catalog.details(group, key))
