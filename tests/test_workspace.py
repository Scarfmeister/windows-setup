"""Acceptance tests for shared defaults, privacy and local publication."""
import json
import shutil
import subprocess
from unittest.mock import patch

from test_editor import Fixture
from editor.model import ROOT, read, new_profile, setting, plan, preference, target
from editor.workspace import (
    Workspace, shared_app, shared_choices, app_references, resolve, reset, local_file,
)
from editor.help import RESOURCE, coverage, hint
from editor.publication import public_path, guard_public
from editor.repository import Repository


class Shared(Fixture):
    def test_default_impact_explicit_equal_mask_and_independent_login(self):
        ws = Workspace(self.root)
        doc = ws.get("TheMobileScarf")
        doc.edit(setting, "windows.longPaths", True)
        doc.edit(preference, ["Discord"], "Startup", "No")
        doc.save()
        before = {f: f.read_bytes() for f in (self.root / "profiles").glob("*")}
        ws.default.edit(setting, "windows.longPaths", False)
        ws.default.edit(shared_choices, ["Discord"], "Startup", "Yes")
        ws.default.edit(shared_choices, ["VLC"], "Install", "No")
        review = ws.prepare("default")
        self.assertFalse(review.errors)
        self.assertIn(("TheMobileScarf", "windows.longPaths", True, True, "Override"), review.rows)
        self.assertIn(("TheDeskScarf", "windows.longPaths", True, False, "Default"), review.rows)
        self.assertIn(("TheMobileScarf", "Discord / startup", False, False, "Override"), review.rows)
        self.assertIn(("TheDeskScarf", "Discord / startup", False, True, "Default"), review.rows)
        review.save()
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        self.assertFalse(ws.default.dirty)
        result = plan(self.root, "TheMobileScarf")
        self.assertTrue(result["settings"]["windows"]["longPaths"])
        self.assertNotIn("VLC", result["selected"])
        self.assertEqual(result, resolve(self.root, [ws.request(doc)])[0])
        self.assertTrue(plan(self.root, new_profile("Default"))["errors"])
        with self.assertRaises(ValueError):
            target(self.root, "DEFAULT")
        with self.assertRaises(ValueError):
            ws.default.save()

    def test_reset_preserves_roles_and_inventory_references(self):
        ws = Workspace(self.root)
        doc = ws.get("TheCommandScarf")
        storage = doc.data["storage"]
        doc.edit(setting, "windows.fastStartup", True)
        doc.edit(reset, "windows")
        self.assertTrue(doc.data["add"])
        self.assertEqual(doc.data["settings"], {})
        doc.edit(reset)
        self.assertEqual(doc.data["storage"], storage)
        self.assertTrue(doc.data["sshServer"])
        self.assertEqual(doc.data["name"], "TheCommandScarf")
        self.assertFalse(doc.data["add"])
        self.assertTrue(app_references("Steam", ws.shared, ws.profiles()))
        ws.default.edit(shared_app, "Steam", None)
        review = ws.prepare("inventory")
        self.assertTrue(review.errors)
        with self.assertRaises(ValueError):
            review.save()
        self.assertIn("Steam", read(ws.default.files["applications"])["apps"])

    def test_inventory_metadata_and_rollback(self):
        ws = Workspace(self.root)
        record = dict(displayName="Fixture app", core=False, login=False, method="vendor",
                      category="Custom", website="https://example.invalid/", description="one\ntwo")
        ws.default.edit(shared_app, "Fixture-App", record)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            ws.default.edit(shared_app, "fixture-app", record)
        ws.prepare("inventory").save()
        ws.default.edit(shared_app, "Fixture-App", None)
        ws.default.edit(setting, "maintenance.updates.featureDeferralDays", 0)
        review = ws.prepare("default")
        self.assertFalse(review.errors)
        before = self.snapshot()
        import os
        replace = os.replace
        calls = []
        def fail_second(src, dest):
            calls.append(dest)
            if len(calls) == 2:
                raise PermissionError
            replace(src, dest)
        with patch("editor.model.os.replace", side_effect=fail_second), self.assertRaises(ValueError):
            review.save()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(calls), 3)
        path = ws.default.files["maintenance"]
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "External"):
            review.save()

    def test_help_coverage_and_invalid_resources(self):
        self.assertFalse(coverage()["issues"])
        folder = self.root / "help"
        shutil.copytree(RESOURCE, folder)
        (folder / "pages.json").write_text('{"a":{},"a":{}}')
        (folder / "windows.json").write_text('{"orphan":{"short":"Unknown content"}}')
        (folder / "interface.json").write_text('{"Undo":{"tooltip":1}}')
        report = str(coverage(folder))
        for text in ("duplicate", "Orphan", "Missing settings", "Invalid interface", "Missing controls"):
            self.assertIn(text, report)
        self.assertIn("unknown.path", hint("unknown.path"))

    def test_private_scopes_reference_redaction_and_readiness(self):
        ws = Workspace(self.root)
        doc = ws.get("TheDeskScarf")
        common = ws.local("site.json")
        common.update(backupUNC=r"\\privatehost\archive", commandUNC=r"\\TheCommandScarf\Shared",
                      nasUNC=r"\\privatehost\data", backupCredential="ref:privateAlias")
        ws.local("computers/TheDeskScarf.json")["prompt"] = ["backupCredential"]
        review = ws.prepare("private")
        review.save()
        result = plan(self.root, "TheDeskScarf")
        self.assertFalse(result["errors"])
        self.assertIn("Blocked", result["readiness"]["status"])
        for index, row in enumerate(ws.shared["applications"]["apps"].values()):
            if row["method"] == "winget":
                row["package"] = f"Sample.App{index}"
        rows = resolve(self.root, [ws.request(doc), ws.request(ws.get("TheMobileScarf"))])
        self.assertIn("interactive", rows[0]["readiness"]["status"])
        self.assertIn("unattended", rows[1]["readiness"]["status"])
        common["password"] = "privateCanary"
        invalid = resolve(self.root, [ws.request(doc)])[0]
        self.assertTrue(invalid["errors"])
        for value in ("privatehost", "privateAlias", "privateCanary"):
            self.assertNotIn(value, json.dumps([rows, invalid, review.diff, result]))
        with self.assertRaises(ValueError):
            guard_public(self.root, json.dumps(common))
        with self.assertRaises(ValueError):
            ws.prepare("private").save()
        self.assertNotIn("privateCanary", (self.root / "local/site.json").read_text())

    def test_publication_is_scoped_and_private_files_ignored(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()
        git("init", "-b", "main")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        shutil.copyfile(ROOT / ".gitignore", self.root / ".gitignore")
        git("add", "config", "profiles", "sandbox", ".gitignore")
        git("commit", "-m", "Initial fixture")
        ws = Workspace(self.root)
        ws.local("site.json")["storageVolumeId"] = "privateCanary"
        ws.prepare("private").save()
        self.assertEqual(git("status", "--porcelain"), "")
        for key in ("site.json", "preferences.json", "computers/TheDeskScarf.json"):
            local_file(self.root, key, writing=True)
            with self.assertRaises(ValueError):
                public_path(self.root, "local/" + key)
        with self.assertRaises(ValueError):
            public_path(self.root, "config/private.json")
        ws.default.edit(shared_choices, ["Discord"], "Startup", "Yes")
        ws.prepare("inventory").save()
        path = "config/applications.json"
        other = self.root / "notes"
        other.write_text("unrelated")
        git("add", "notes")
        repo = Repository(self.root)
        reviewed = repo.review([path])
        self.assertNotIn("privateCanary", reviewed.diff)
        repo.commit(reviewed, "Shared startup")
        self.assertEqual(git("diff", "--cached", "--name-only"), "notes")
        raw = read(self.root / path)
        raw["apps"]["Discord"]["description"] = "privateCanary"
        (self.root / path).write_text(json.dumps(raw))
        with self.assertRaises(ValueError) as error:
            repo.review([path])
        self.assertNotIn("privateCanary", str(error.exception))
