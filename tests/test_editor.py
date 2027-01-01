"""Run with the editor environment. All writable data is disposable."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from editor.model import (
    ROOT, Document, duplicate, names, new_profile, plan, preference, read, setting, validate, inputs,
)
from editor.repository import Repository
from editor.window import Window
from editor.views import ValueDialog, StorageForm


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "checkout"
        for folder in ("config", "profiles", "sandbox"):
            shutil.copytree(ROOT / folder, self.root / folder)

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}


class Profiles(Fixture):
    def test_stale_inputs_and_new_profile_defaults(self):
        doc = Document(self.root, new_profile("Fresh"))
        stamp = inputs(self.root)
        window = self.root / "config/windows.json"
        window.write_text(json.dumps(dict(read(window), longPaths=False)))
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            doc.save(stamp)
        doc.save(inputs(self.root))
        result = plan(self.root, "Fresh")
        self.assertFalse(result["settings"]["windows"]["longPaths"])
        self.assertEqual(result["selected"], plan(self.root, "TheMobileScarf")["selected"])

    def test_copy_migrate_reset_save_and_rename(self):
        before = self.snapshot()
        src = Document.open(self.root, "TheCommandScarf")
        doc = Document(self.root, duplicate(src.data, "Studio"))
        self.assertFalse(doc.data["sshServer"])
        self.assertIsNone(doc.data["storage"])
        doc.edit(setting, "windows.longPaths", False)
        doc.edit(preference, ["Discord"], "Startup", "Yes")
        doc.edit(setting, "maintenance.updates.featureDeferralDays", 0)
        self.assertIn('+"', doc.diff().replace(" ", ""))
        doc.save()
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        reopened = Document.open(self.root, "Studio")
        self.assertEqual(doc.data, reopened.data)
        self.assertEqual(src.data["add"], reopened.data["add"])
        self.assertTrue(reopened.data["loginOverrides"]["Discord"])
        config = self.root / "config/windows.json"
        shared = read(config)
        shared["fastStartup"] = True
        config.write_text(json.dumps(shared))
        result = plan(self.root, "Studio")["settings"]["windows"]
        self.assertTrue(result["fastStartup"])
        self.assertFalse(result["longPaths"])
        reopened.edit(setting, "windows.longPaths", None, True)
        reopened.edit(lambda data: data.update(name="Studio2"))
        reopened.save()
        self.assertNotIn("Studio", names(self.root))
        self.assertTrue(plan(self.root, "Studio2")["settings"]["windows"]["longPaths"])

    def test_external_edit_collision_and_atomic_failure(self):
        doc = Document(self.root, new_profile("TestPC"))
        doc.save()
        with self.assertRaisesRegex(ValueError, "already exists"):
            Document(self.root, new_profile("testpc")).save()
        doc.edit(setting, "network.drives", {"C": "nasUNC"})
        with self.assertRaisesRegex(ValueError, "invalid"):
            doc.save()
        doc.history(False)
        doc.edit(setting, "windows.longPaths", False)
        with patch("editor.model.os.replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            doc.save()
        self.assertEqual(doc.raw, doc.path.read_bytes())
        external = doc.raw + b"\n"
        doc.path.write_bytes(external)
        with self.assertRaisesRegex(ValueError, "External"):
            doc.save()
        self.assertEqual(external, doc.path.read_bytes())
        with self.assertRaises(ValueError):
            Document(self.root, new_profile("../bad")).destination()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate(self.root, b'{"name":"a","NAME":"b"}')

    def test_invalid_override_and_unknown_version(self):
        doc = Document(self.root, new_profile("NewPC"))
        doc.edit(setting, "windows.longPaths", 0)
        self.assertIn("longPaths", plan(self.root, doc.data)["errors"][0])
        doc.data.update(version=99, future="keep")
        path = self.root / "profiles/NewPC.json"
        path.write_text(json.dumps(doc.data))
        unknown = Document.open(self.root, "NewPC")
        self.assertTrue(unknown.read_only)
        with self.assertRaises(ValueError):
            unknown.save()
        self.assertEqual(read(path), doc.data)


class LocalGit(Fixture):
    def git(self, *args, cwd=None):
        return subprocess.check_output(["git", *args], cwd=cwd or self.root, text=True,
                                       stderr=None).strip()

    def setUp(self):
        super().setUp()
        self.remote = self.root.parent / "remote.git"
        self.git("init", "--bare", "-b", "main", str(self.remote))
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("add", "config", "profiles", "sandbox")
        self.git("commit", "-m", "Base")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "origin", "main")
        self.repo = Repository(self.root)
        self.path = "profiles/Studio.json"
        self.file = self.root / self.path
        self.file.write_text(json.dumps(new_profile("Studio")) + "\n")

    def test_selective_commit_outgoing_and_rejection(self):
        other = self.root / "notes.txt"
        other.write_text("staged")
        self.git("add", "notes.txt")
        other.write_text("unstaged")
        self.repo.commit(self.repo.review([self.path]), "New studio")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "notes.txt")
        self.assertEqual(self.git("show", ":notes.txt"), "staged")
        self.assertEqual(other.read_text(), "unstaged")
        self.assertEqual(self.git("show", "--format=", "--name-only"), self.path)
        self.file.write_text(json.dumps(dict(new_profile("Studio"), localLlm=True)))
        self.repo.commit(self.repo.review([self.path]), "Change studio")
        out = self.repo.outgoing("origin", "main")
        self.assertEqual(out.history.count(self.path), 2)
        self.repo.push(out)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.remote), out.head)

        self.file.write_text(json.dumps(new_profile("Studio")))
        self.repo.commit(self.repo.review([self.path]), "Next")
        review = self.repo.outgoing("origin", "main")
        saved = self.file.read_bytes()
        self.git("config", "receive.denyCurrentBranch", "refuse", cwd=self.remote)
        self.git("config", "core.bare", "false", cwd=self.remote)
        with self.assertRaisesRegex(ValueError, "rejected"):
            self.repo.push(review)
        self.git("config", "core.bare", "true", cwd=self.remote)
        self.assertEqual(self.git("rev-parse", "HEAD"), review.head)
        self.assertEqual(self.file.read_bytes(), saved)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.remote), out.head)
        peer = self.root.parent / "peer"
        self.git("clone", str(self.remote), str(peer))
        self.git("-c", "user.name=Peer", "-c", "user.email=p@example.invalid", "commit",
                 "--allow-empty", "-m", "Remote change", cwd=peer)
        self.git("push", "origin", "main", cwd=peer)
        with self.assertRaisesRegex(ValueError, "advanced"):
            self.repo.push(review)

    def test_rename_and_stale_review_on_new_branch(self):
        review = self.repo.review([self.path])
        self.file.write_text(json.dumps(dict(new_profile("Studio"), sshServer=True)))
        with self.assertRaisesRegex(ValueError, "changed"):
            self.repo.commit(review, "Stale")
        old = "profiles/TheMobileScarf.json"
        (self.root / old).unlink()
        self.repo.commit(self.repo.review([old, self.path]), "Rename mobile")
        outgoing = self.repo.outgoing("origin", "profiles")
        self.assertIn(old, outgoing.history)
        self.assertIn(self.path, outgoing.history)
        self.repo.push(outgoing)
        self.assertEqual(outgoing.head, self.git("rev-parse", "refs/heads/profiles", cwd=self.remote))

    def test_offline_authentication_partial_stage_and_private_path(self):
        self.git("add", self.path)
        self.file.write_text(json.dumps(dict(new_profile("Studio"), sshServer=True)))
        with self.assertRaisesRegex(ValueError, "partially"):
            self.repo.review([self.path])
        (self.root / "private.txt").write_text("fixture")
        self.git("add", "private.txt")
        self.git("commit", "-m", "Unexpected file")
        with self.assertRaisesRegex(ValueError, "Unexpected path"):
            self.repo.outgoing("origin", "main")
        self.git("remote", "set-url", "origin", str(self.root.parent / "absent.git"))
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.repo.outgoing("origin", "main")
        failure = subprocess.CompletedProcess([], 128, b"", b"authentication failed SECRET")
        with patch("subprocess.run", return_value=failure):
            with self.assertRaisesRegex(ValueError, "Authentication failed") as result:
                self.repo.run("push")
            self.assertNotIn("SECRET", str(result.exception))


class Desktop(Fixture):
    def test_storage_and_mapping_controls(self):
        storage = self.window.current["machine"]["storage"]
        volume = StorageForm("volume", storage)
        self.assertEqual(volume.result(), storage)
        volume.managed.setChecked(False)
        self.assertIsNone(volume.result())
        drives = self.window.current["settings"]["network"]["drives"]
        mappings = StorageForm("drives", drives)
        self.assertEqual(mappings.result(), drives)
        mappings.mappings["nasUNC"].setCurrentText("B")
        with self.assertRaisesRegex(ValueError, "twice"):
            mappings.result()

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        fonts = Path(os.environ.get("WINDIR", "")) / "Fonts"
        for font in ("segoeui", "segoeuib", "consola"):
            if (fonts / (font + ".ttf")).exists():
                QFontDatabase.addApplicationFont(str(fonts / (font + ".ttf")))

    def wait(self):
        limit = time.monotonic() + 45
        while self.window.job:
            self.app.processEvents()
            time.sleep(.01)
            self.assertLess(time.monotonic(), limit)
        self.app.processEvents()
        self.assertFalse(self.errors, self.errors)

    def setUp(self):
        super().setUp()
        self.errors = []
        self.window = Window(self.root)
        self.window.error = self.errors.append
        self.window.show()
        self.wait()

    def tearDown(self):
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            self.window.close()
        self.assertFalse(self.window.isVisible())

    def test_launch_switch_keyboard_layout_and_equivalence(self):
        w = self.window
        before = self.snapshot()
        self.assertFalse(w.git.commit_button.isEnabled())
        self.assertFalse(w.git.push_button.isEnabled())
        for name in names(self.root):
            w.selector.setCurrentText(name)
            w.switch()
            self.wait()
            self.assertEqual(w.current, plan(self.root, name))
            self.assertEqual(w.apps.grid.rowCount(), 42)
        for width, height in [(900, 580), (1920, 1080), (3440, 1440)]:
            w.resize(width, height)
            w.toggle()
            for i in w.nav.pages:
                w.nav.open(i)
                self.app.processEvents()
                self.assertLessEqual(w.save.geometry().right(), w.width())
                self.assertGreater(w.stack.width(), 500)
                if os.getenv("EDITOR_SCREENSHOTS") and width == 1920:
                    folder = ROOT / "build/screens"
                    folder.mkdir(parents=True, exist_ok=True)
                    w.grab().save(str(folder / f"view{i}.png"))
        w.activateWindow()
        w.nav.open("applications")
        QTest.keyClick(w, Qt.Key_F, Qt.ControlModifier)
        self.app.processEvents()
        self.assertTrue(w.apps.query.hasFocus())
        self.assertEqual(self.snapshot(), before)

    def test_catalog_navigation_search_and_preferences(self):
        from editor.help import SETTINGS, PAGES
        w = self.window
        w.activateWindow()
        self.app.processEvents()
        self.assertEqual(set(w.nav.pages), set(PAGES))
        self.assertEqual(set(w.current["assessment"]), set(SETTINGS))
        child = w.session.process
        w.nav.groups["Maintenance"].setExpanded(False)
        w.apps.query.setFocus()
        QTest.keyClick(w, Qt.Key_K, Qt.ControlModifier)
        self.assertTrue(w.finder.hasFocus())
        QTest.keyClicks(w.finder, "activeHoursLocal")
        self.assertIn("maintenance.updates.activeHoursLocal", w.finder.results.item(0).text())
        QTest.keyClick(w.finder, Qt.Key_Return)
        self.assertEqual(w.nav.active, "updates")
        self.assertTrue(w.nav.groups["Maintenance"].isExpanded())
        self.assertEqual(w.grid.selected(), ["maintenance.updates.activeHoursLocal"])
        self.assertIn("Compatibility", w.panel.toPlainText())
        self.assertIn("Deployment missing", w.panel.toPlainText())
        QTest.keyClick(w, Qt.Key_Left, Qt.AltModifier)
        self.assertEqual(w.nav.active, "applications")
        QTest.keyClick(w, Qt.Key_Right, Qt.AltModifier)
        self.assertEqual(w.grid.selected(), ["maintenance.updates.activeHoursLocal"])
        w.finder.start()
        w.finder.setText("Discord")
        self.assertEqual(w.finder.results.currentItem().data(Qt.UserRole)[1], "Discord")
        w.apps.group.setChecked(True)
        w.apps.grid.collapsed.add("Communication")
        w.apps.category.setCurrentText("Gaming")
        QTest.keyClick(w.finder, Qt.Key_Return)
        self.assertEqual(w.apps.grid.selected(), ["Discord"])
        self.assertFalse(w.apps.grid.isRowHidden(w.apps.grid.currentRow()))
        w.locate("private", "site.sshUsers")
        self.assertTrue(w.private.inputs["sshUsers"][0].hasFocus())
        w.finder.start()
        w.finder.setText("Engineering and CAD")
        self.assertEqual(w.finder.results.item(0).data(Qt.UserRole)[1], "KiCad")
        QTest.keyClick(w.finder, Qt.Key_Escape)
        self.assertFalse(w.finder.results.isVisible())
        self.assertEqual(w.nav.active, "private")
        self.assertIs(w.session.process, child)
        w.nav.groups["Performance"].setExpanded(False)
        w.show_details.setChecked(False)
        w.remember()
        prefs = read(self.root / "local/preferences.json")
        self.assertEqual(prefs["page"], "private")
        self.assertFalse(prefs["details"])
        self.assertIn("Performance", prefs["collapsed"])
        w.close()
        self.assertIsNotNone(child.poll())

    def test_catalog_policy_controls_scope_reset_and_review(self):
        w = self.window
        w.locate("network", "network.share.guest")
        self.assertFalse(w.edit_btn.isEnabled())
        self.assertFalse(w.grid.item(w.grid.currentRow(), 1).flags() & Qt.ItemIsUserCheckable)
        w.locate("network", "machine.sshServer")
        self.assertFalse(w.grid.item(w.grid.currentRow(), 1).flags() & Qt.ItemIsUserTristate)
        self.assertFalse(w.promote.isEnabled())
        w.change(setting, "windows.longPaths", True)
        self.wait()
        notes = w.views["Planning notes"].toPlainText()
        for text in ("Override", "longPaths", "Administrator", "Compatibility", "Risk", "Reversible"):
            self.assertIn(text, notes)
        w.change(setting, "windows.fastStartup", True)
        self.wait()
        w.locate("power", "windows.fastStartup")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            w.reset_scope(False)
            self.wait()
        self.assertEqual(w.doc.data["settings"], {"windows": {"longPaths": True}})
        self.assertTrue(w.doc.data["sshServer"])
        w.locate("windows", "windows.longPaths")
        w.go_default()
        self.wait()
        self.assertTrue(w.shared)
        self.assertEqual(w.grid.selected(), ["windows.longPaths"])
        w.locate("network", "machine.sshServer")
        self.wait()
        self.assertFalse(w.shared)
        self.assertEqual(w.grid.selected(), ["machine.sshServer"])
        self.assertTrue(w.doc.dirty)

    def test_bulk_edit_migrate_save_reopen_and_history(self):
        w = self.window
        w.use(Document(self.root, duplicate(w.doc.data, "CopyPC")))
        self.wait()
        w.apps.query.setText("Discord")
        w.apps.grid.selectRow(0)
        w.apps.field.setCurrentText("Startup")
        w.apps.choice.setCurrentText("Yes")
        w.apps.apply.click()
        self.wait()
        self.assertTrue(w.doc.data["loginOverrides"]["Discord"])
        w.nav.open("windows")
        w.query.setText("windows.longPaths")
        w.grid.selectRow(0)
        with patch.object(ValueDialog, "exec", lambda dlg: setattr(dlg, "value", False) or 1):
            w.edit_setting()
        self.wait()
        self.assertFalse(w.current["settings"]["windows"]["longPaths"])
        self.assertIn("longPaths", w.doc.diff())
        w.history(False)
        self.wait()
        self.assertTrue(w.current["settings"]["windows"]["longPaths"])
        w.history(True)
        self.wait()
        with patch("editor.window.confirm", return_value=True):
            w.save_file()
            self.wait()
        w.revert()
        self.wait()
        self.assertFalse(w.doc.dirty)
        self.assertFalse(w.current["settings"]["windows"]["longPaths"])
        self.assertTrue(w.doc.data["loginOverrides"]["Discord"])
        self.assertTrue(w.current["unresolved"])

    def test_import_export_compare_and_excluded_startup(self):
        w = self.window
        path = self.root.parent / "Import.json"
        path.write_text(json.dumps(new_profile("Import")))
        with patch("editor.window.QFileDialog.getOpenFileName", return_value=(str(path), "")), \
                patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            w.import_profile()
            self.wait()
        self.assertEqual(w.doc.data["name"], "Import")
        w.change(preference, ["Discord", "KDE Connect"], "Install", "No")
        self.wait()
        w.apps.filter.setCurrentText("Excluded")
        self.assertEqual(w.apps.grid.rowCount(), 2)
        w.apps.grid.selectAll()
        w.apps.field.setCurrentText("Startup")
        self.assertFalse(w.apps.apply.isEnabled())
        w.compare()
        self.wait()
        self.assertIn("Discord.selected", w.views["Compare"].toPlainText())
        export = self.root.parent / "plan.json"
        with patch("editor.window.QFileDialog.getSaveFileName", return_value=(str(export), "")):
            w.export()
        self.assertEqual(read(export), w.current)

    def test_default_controls_keyboard_promotion_and_draft_switch(self):
        w = self.window
        self.assertEqual(w.selector.itemText(0), "Default")
        w.nav.open("windows")
        w.query.setText("windows.longPaths")
        g = w.grid
        self.assertEqual(g.item(0, 1).checkState(), Qt.PartiallyChecked)
        for state, value in ((Qt.Checked, True), (Qt.Unchecked, False), (Qt.PartiallyChecked, None)):
            g.setCurrentCell(0, 1)
            QTest.keyClick(g, Qt.Key_Space)
            self.wait()
            self.assertEqual(g.item(0, 1).checkState(), state)
            self.assertIs(w.doc.data["settings"].get("windows", {}).get("longPaths"), value)
        w.change(setting, "windows.longPaths", False)
        self.wait()
        g.selectRow(0)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            w.promote_selected()
            self.wait()
        self.assertTrue(w.shared)
        self.assertFalse(g.item(0, 1).flags() & Qt.ItemIsUserTristate)
        self.assertFalse(w.current["settings"]["windows"]["longPaths"])
        self.assertIn("Unsaved", w.pending.text())
        with self.assertRaises(ValueError):
            w.rename()
        w.selector.setCurrentText("TheCommandScarf")
        w.switch()
        self.wait()
        self.assertFalse(w.doc.data["settings"]["windows"]["longPaths"])
        self.assertTrue(w.ws.default.dirty)
        self.assertTrue(w.doc.dirty)
        with patch("editor.window.impact_dialog", return_value=True):
            w.save_scope("all")
            self.wait()
        self.assertFalse(w.ws.dirty)
        self.assertEqual(w.current, plan(self.root, "TheCommandScarf"))

    def test_categories_mouse_group_and_large_wrapped_table(self):
        w = self.window
        apps = w.apps
        apps.category.setCurrentText("Gaming")
        self.assertGreater(apps.grid.rowCount(), 0)
        self.assertLess(apps.grid.rowCount(), 42)
        apps.category.setCurrentIndex(0)
        apps.query.setText("Join voice calls")
        g = apps.grid
        self.assertEqual(g.key(0), "Discord")
        item = g.item(0, 3)
        rect = g.visualItemRect(item)
        pos = rect.center()
        pos.setX(rect.left() + 9)
        QTest.mouseClick(g.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
        self.wait()
        self.assertTrue(w.doc.data["loginOverrides"]["Discord"])
        self.assertNotIn("Discord", w.doc.data["add"])
        apps.query.clear()
        apps.group.setChecked(True)
        self.assertTrue(g.groups)
        g.group_click(0, 0)
        self.assertTrue(g.isRowHidden(1))
        apps.group.setChecked(False)
        rows = [dict(w.current["applications"][0], id=f"App{i}", displayName=f"App{i}",
                     description="First line\n" + "Long description " * 20) for i in range(300)]
        apps.load(dict(applications=rows, overlaps=[]))
        self.assertEqual(g.rowCount(), 300)
        g.setCurrentCell(0, 0)
        g.toggle_row()
        self.assertGreater(g.rowHeight(0), 32)
        previous = g.rowHeight(0)
        g.setColumnWidth(7, 130)
        QTest.qWait(250)
        self.assertGreater(g.rowHeight(0), previous)
        w.resize_rows("Comfortable")
        self.assertLessEqual(g.rowHeight(0), 65)
        w.remember()
        self.assertEqual(read(self.root / "local/preferences.json")["density"], "Comfortable")

    def test_private_and_readiness_controls(self):
        w = self.window
        w.nav.open("private")
        p = w.private
        p.scope.setCurrentIndex(1)
        p.load()
        mode, value = p.inputs["backupCredential"]
        mode.setCurrentIndex(2)
        self.assertIn("Private edits pending", w.pending.text())
        with patch("editor.window.confirm", return_value=True):
            w.save_scope("private")
            self.wait()
        self.assertFalse(w.ws.private_dirty)
        w.nav.open("readiness")
        row = next(i for i in range(w.ready.grid.rowCount()) if w.ready.grid.key(i) == "backupCredential")
        self.assertEqual(w.ready.grid.item(row, 1).text(), "During installation")
        file = self.root.parent / "checklist.txt"
        with patch("editor.window.QFileDialog.getSaveFileName", return_value=(str(file), "")):
            w.checklist()
        self.assertIn("backupCredential", file.read_text(encoding="utf-8"))
        w.ready.jump(row, 0)
        self.assertEqual(w.nav.active, "private")

    def test_inventory_dialog_and_default_application_checks(self):
        from editor.pages import InventoryDialog
        from editor.workspace import shared_app
        w = self.window
        w.selector.setCurrentIndex(0)
        w.switch()
        self.wait()
        g = w.apps.grid
        self.assertFalse(g.item(0, 1).flags() & Qt.ItemIsUserTristate)
        w.apps.query.setText("Discord")
        g.setCurrentCell(0, 3)
        QTest.keyClick(g, Qt.Key_Space)
        self.wait()
        self.assertTrue(w.ws.shared["applications"]["apps"]["Discord"]["login"])
        dialog = InventoryDialog(w, "Discord", copy=True)
        dialog.inputs["id"].setText("ChatFixture")
        dialog.inputs["displayName"].setText("Test chat")
        dialog.inputs["category"].setCurrentText("New category")
        dialog.submit()
        w.change(shared_app, dialog.ident, dialog.record)
        self.wait()
        w.apps.query.clear()
        w.apps.category.setCurrentText("New category")
        self.assertEqual(g.key(0), "ChatFixture")
        g.selectRow(0)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            w.inventory("Remove")
            self.wait()
        self.assertNotIn("ChatFixture", w.ws.shared["applications"]["apps"])

    def test_git_buttons_in_disposable_checkout(self):
        w = self.window
        remote = self.root.parent / "ui.git"
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()
        git("init", "-b", "main")
        git("config", "user.name", "Qt fixture")
        git("config", "user.email", "qt@example.invalid")
        git("add", "profiles", "config", "sandbox")
        git("commit", "-m", "Fixture")
        git("init", "--bare", "-b", "main", str(remote))
        git("remote", "add", "origin", str(remote))
        git("push", "origin", "main")
        Document(self.root, new_profile("ExtraPC")).save()
        w.nav.open("git")
        view = w.git
        self.assertEqual(view.files.count(), 1)
        view.files.setCurrentRow(0)
        self.wait()
        self.assertIn("ExtraPC", view.diff.toPlainText())
        view.files.item(0).setCheckState(Qt.Checked)
        view.message.setText("Review ExtraPC")
        with patch("editor.gitview.confirm", return_value=True) as review:
            view.commit_button.click()
            self.wait()
            self.assertEqual(view.files.count(), 0)
            self.assertEqual(git("log", "-1", "--format=%s"), "Review ExtraPC")
            view.push_button.click()
            self.wait()
            self.assertEqual(review.call_count, 2)
        self.assertEqual(git("rev-parse", "HEAD"), git("--git-dir=" + str(remote), "rev-parse", "HEAD"))
