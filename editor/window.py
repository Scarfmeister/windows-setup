"""On-demand profile editor. All validation and effective values come from Plan.ps1."""
import json
from copy import deepcopy
from .workspace import (Workspace, DEFAULT, resolve, shared_app, shared_choices, reset,
                        app_references, local_file, contents, encode)
from .publication import guard_public
from .pages import InventoryDialog, LocalPage, Readiness, impact_dialog
from .help import PAGES, entry, details, group_for
from pathlib import Path

from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QSizePolicy, QStackedWidget, QLabel, QListWidget, QLineEdit, QInputDialog,
    QMessageBox, QFileDialog, QMenu, QTabWidget, QCheckBox, QSplitter,
)
from .model import (
    ROOT, Document, names, new_profile, duplicate, plan, read, setting,
    preference, validate, atomic, inputs,
)
from .views import (
    SCHEMA, Grid, Applications, ValueDialog, layout, page, button, combo,
    hint, leaves, lookup, viewer, confirm, display,
)
from .gitview import GitView


class Job(QThread):
    def __init__(self, work):
        super().__init__()
        self.work = work
        self.error = None

    def run(self):
        try:
            self.result = self.work()
        except Exception as error:
            self.error = error


def differences(left, right, prefix=""):
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(set(left) | set(right)):
            yield from differences(left.get(key), right.get(key), prefix + key + ".")
    elif left != right:
        yield f"{prefix[:-1]}    {display(left)}  →  {display(right)}"


def effective(result):
    if not result.get("applications"):
        return {}
    return dict(result["settings"], machine=result["machine"],
                applications={a["id"]: {"selected": a["selected"], "login": a["login"]} for a in result["applications"]})


class Window(QMainWindow):
    def __init__(self, root=ROOT):
        super().__init__()
        self.resize(1260, 795)
        self.setMinimumSize(780, 510)
        self.doc = None
        self.job = None
        self.current = {}
        self.original = {}
        self.defaults = {}
        self.dark = QApplication.palette().window().color().lightness() < 128
        body, box = page()
        self.setCentralWidget(body)
        box.setContentsMargins(12, 10, 12, 8)
        top = layout(True)
        self.selector = combo([])
        self.selector.setMinimumWidth(164)
        self.selector.activated.connect(self.switch)
        menu_button = button("Profile", lambda: None)
        menu = QMenu(menu_button)
        menu_button.setMenu(menu)
        for title, key, action in [
            ("New from core…", "Ctrl+N", lambda: self.create("New")),
            ("Duplicate…", "Ctrl+D", lambda: self.create("Duplicate")),
            ("Save as…", "Ctrl+Shift+S", lambda: self.create("Save as")),
            ("Rename…", "F2", self.rename), ("Revert / reopen", "F5", self.revert),
            ("Import profile…", "Ctrl+I", self.import_profile),
            ("Export resolved plan…", "Ctrl+E", self.export),
            ("Open setup folder…", "Ctrl+O", self.folder),
        ]:
            a = QAction(title, self)
            a.setShortcut(key)
            a.triggered.connect(lambda checked=False, f=action: self.guard(f))
            menu.addAction(a)
            self.addAction(a)
        self.state = QLabel()
        self.actions_menu = menu
        self.local_changed = False
        self.preferences = {}
        self.undo = button("Undo", lambda: self.history(False), "Ctrl+Z")
        self.redo = button("Redo", lambda: self.history(True), "Ctrl+Y")
        self.save = button("Save…", self.save_file, "Ctrl+S")
        self.save.setObjectName("primary")
        self.theme = button("Theme", self.toggle)
        for w in (self.selector, menu_button, self.state):
            top.addWidget(w)
        top.addStretch()
        self.more = button("Save all", lambda: self.save_scope("all"))
        for w in (self.undo, self.redo, self.theme, self.save, self.more):
            top.addWidget(w)
        box.addLayout(top)
        content = layout(True)
        side = layout()
        self.nav = QListWidget()
        self.nav.setFixedWidth(180)
        self.nav.addItems(["Applications", "Windows", "Network & storage", "Maintenance",
                           "Setup media", "Review", "Git", "Private", "Readiness"])
        for i, key in enumerate(PAGES):
            self.nav.item(i).setToolTip(details("pages", key))
        side.addWidget(self.nav)
        self.git_label = QLabel()
        self.git_label.setFixedWidth(169)
        self.git_label.setWordWrap(True)
        self.pending = QLabel()
        self.pending.setFixedWidth(180)
        self.pending.setWordWrap(True)
        side.addWidget(self.pending)
        side.addWidget(self.git_label)
        side.addWidget(button("Review changes", lambda: self.nav.setCurrentRow(5)))
        content.addLayout(side)
        self.stack = QStackedWidget()
        main = layout()
        content.addLayout(main, 1)
        self.title = QLabel()
        self.title.setObjectName("title")
        self.intro = QLabel()
        self.intro.setWordWrap(True)
        main.addWidget(self.title)
        main.addWidget(self.intro)
        self.tools, toolbar = page()
        self.density = combo(["Compact", "Comfortable", "Expanded"])
        self.density.currentTextChanged.connect(self.resize_rows)
        self.density.setToolTip(details("interface", "Row display"))
        self.default_link = button("Go to Default", self.go_default)
        self.promote = button("Promote", lambda: self.guard(self.promote_selected))
        self.section_reset = button("Reset section", lambda: self.reset_scope(False))
        self.all_reset = button("Reset all", lambda: self.reset_scope(True))
        line = layout(True)
        for control in (self.density, button("Toggle row", self.expand_row, "Ctrl+L"),
                        button("Expand all", lambda: self.resize_rows("Expanded")),
                        button("Collapse all", lambda: self.resize_rows("Compact"))):
            line.addWidget(control)
        line.addStretch()
        line.addWidget(self.default_link)
        line.addWidget(self.promote)
        line.addWidget(self.section_reset)
        line.addWidget(self.all_reset)
        toolbar.addLayout(line)
        main.addWidget(self.tools)
        main.addWidget(self.stack, 1)
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        main.addWidget(self.legend)
        box.addLayout(content, 1)
        self.apps = Applications(self.app_choice)
        self.management = []
        for title in ("Add", "Edit", "Duplicate", "Remove", "Categories", "Impact", "Save inventory"):
            b = button(title, lambda t=title: self.guard(lambda: self.inventory(t)))
            self.management.append(b)
            self.apps.manage.addWidget(b)
        self.apps.manage.addStretch()
        self.stack.addWidget(self.apps)
        self.build_settings()
        self.build_review()
        self.git = GitView(self)
        self.stack.addWidget(self.git)
        self.private = LocalPage(self)
        self.ready = Readiness(self)
        self.stack.addWidget(self.private)
        self.stack.addWidget(self.ready)
        for control, key in ((self.selector, "Profile selector"), (self.apps.query, "Search"),
                             (self.query, "Search"), (self.apps.category, "Category"),
                             (self.apps.filter, "Filters"), (self.apps.group, "Group")):
            control.setToolTip(details("interface", key))
            control.setAccessibleName(key)
        self.apps.group.toggled.connect(lambda: setattr(self, "preferences_changed", True))
        self.apps.grid.setAccessibleName("Application preferences")
        self.grid.setAccessibleName("Configuration settings")
        self.status = button("Checking…", lambda: self.nav.setCurrentRow(5))
        self.location = QLabel()
        self.location.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.location.setMinimumWidth(0)
        self.location.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        bottom = layout(True)
        bottom.addWidget(self.status)
        bottom.addWidget(self.location, 1)
        box.addLayout(bottom)
        self.nav.currentRowChanged.connect(self.navigate)
        self.nav.setCurrentRow(0)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.search)
        for i in range(9):
            QShortcut(QKeySequence(f"Alt+{i+1}"), self, activated=lambda n=i: self.nav.setCurrentRow(n))
        self.style()
        self.open_root(root)

    def build_settings(self):
        widget, box = page()
        self.stack.addWidget(widget)
        bar = layout(True)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search this section   Ctrl+F")
        self.modified = QCheckBox("Overrides only")
        self.different = QCheckBox("Different from Default")
        self.different.toggled.connect(self.settings_rows)
        self.query.textChanged.connect(self.settings_rows)
        self.modified.toggled.connect(self.settings_rows)
        bar.addWidget(self.query)
        bar.addWidget(self.modified)
        bar.addWidget(self.different)
        box.addLayout(bar)
        self.grid = Grid(["Setting", "Choice", "Effective", "Default", "Source", "Section"],
                         [215, 102, 155, 155, 118, 190])
        self.grid.changed.connect(lambda key, col, val: self.change(setting, key, val, val is None))
        self.grid.sortItems(5)
        self.grid.itemSelectionChanged.connect(self.describe)
        self.grid.cellActivated.connect(self.edit_setting)
        box.addWidget(self.grid)
        self.explain = QLabel()
        self.explain.setWordWrap(True)
        box.addWidget(self.explain)
        bar = layout(True)
        self.edit_btn = button("Edit value…", self.edit_setting)
        self.reset_btn = button("Use default", self.reset_setting)
        bar.addWidget(self.edit_btn)
        bar.addWidget(self.reset_btn)
        self.bulk_yes = button("Enable selected", lambda: self.bulk(True))
        self.bulk_no = button("Disable selected", lambda: self.bulk(False))
        bar.addWidget(self.bulk_yes)
        bar.addWidget(self.bulk_no)
        bar.addStretch()
        box.addLayout(bar)
        self.fields = {}
        for key in ("windows", "network", "maintenance", "media"):
            self.fields.update(leaves(SCHEMA[key], key + "."))
        self.fields.update({"machine." + k: SCHEMA["profile"][k]
                            for k in ("hostShare", "sshServer", "rdpHost", "storage", "localLlm")})

    def build_review(self):
        widget, box = page()
        self.stack.addWidget(widget)
        bar = layout(True)
        self.other = combo([])
        bar.addWidget(QLabel("Desired configuration"))
        bar.addWidget(button("Refresh preview", self.preview))
        bar.addStretch()
        bar.addWidget(button("Impact", lambda: self.save_scope("default", True)))
        bar.addWidget(self.other)
        bar.addWidget(button("Compare", self.compare))
        box.addLayout(bar)
        split = QSplitter(Qt.Vertical)
        self.messages = QListWidget()
        self.messages.itemActivated.connect(self.jump)
        split.addWidget(self.messages)
        self.tabs = QTabWidget()
        self.views = {}
        for name in ("File diff", "Effective changes", "Overrides", "Resolved JSON", "Compare"):
            self.views[name] = viewer()
            self.tabs.addTab(self.views[name], name)
        split.addWidget(self.tabs)
        split.setSizes([160, 430])
        box.addWidget(split)

    def style(self):
        bg, panel, ink, line, alt, accent, selected = (
            ("#161d27", "#202a37", "#edf2f7", "#39485b", "#253141", "#11776e", "#285e74")
            if self.dark else ("#edf1f5", "#ffffff", "#17293a", "#ced8e2", "#f5f8fb", "#07695e", "#cce8f2"))
        self.setStyleSheet(f"""
            QWidget {{background:{bg};color:{ink};font:10pt "Segoe UI";}}
            QLabel#title {{font-size:13pt;font-weight:600;}}
            QLineEdit,QComboBox,QSpinBox,QPushButton,QMenu,QAbstractItemView,QPlainTextEdit {{
                background:{panel};border:1px solid {line};border-radius:4px;
                selection-background-color:{selected};selection-color:{ink};}}
            QLineEdit,QPushButton,QComboBox,QSpinBox {{padding:5px 9px;min-height:19px;}}
            QAbstractItemView {{alternate-background-color:{alt};}}
            QTableView::indicator:unchecked, QCheckBox::indicator:unchecked {{
                border:1px solid #74899d;border-radius:2px;background:{panel};width:12px;height:12px;
            }}
            QHeaderView::section {{background:{alt};padding:6px;border:0;border-right:1px solid {line};
                border-bottom:1px solid {line};font-weight:600;}}
            QListWidget::item,QMenu::item {{padding:8px;}}
            QListWidget::item:selected,QMenu::item:selected,QPushButton:hover {{background:{selected};}}
            QPushButton#primary:enabled {{background:{accent};color:white;font-weight:600;}}
            QPushButton:disabled,QComboBox:disabled {{color:#85909c;}}
            QPlainTextEdit {{font:10pt Consolas; padding:6px;}}
            QTabBar::tab {{padding:7px;background:{alt};}}
            QTabBar::tab:selected {{background:{selected};}}
            *:focus {{border:1px solid #4098bd;}}
        """)

    def toggle(self):
        self.dark = not self.dark
        self.style()
        self.preferences_changed = True

    def error(self, message):
        dlg = QMessageBox(QMessageBox.Warning, "Windows Setup", "", parent=self)
        dlg.setTextFormat(Qt.PlainText)
        dlg.setText(str(message))
        dlg.exec()

    def guard(self, action):
        if self.job:
            return
        try:
            action()
        except Exception as error:
            self.error(error)

    def run(self, work, success):
        if self.job:
            return
        focus = QApplication.focusWidget()
        self.job = Job(work)
        self.centralWidget().setEnabled(False)
        self.status.setText("Working…")
        def finished():
            job, self.job = self.job, None
            self.centralWidget().setEnabled(True)
            if focus and focus.isVisible() and focus.isEnabled():
                focus.setFocus()
            self.indicate()
            job.deleteLater()
            if job.error:
                self.error(job.error)
            else:
                self.guard(lambda: success(job.result))
        self.job.finished.connect(finished)
        self.job.start()

    def discard(self):
        return not self.doc or not self.ws.dirty or QMessageBox.question(
            self, "Unsaved changes", "Discard all unsaved computer, shared and private drafts?", QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No) == QMessageBox.Yes

    def closeEvent(self, event):
        if self.job or not self.discard():
            event.ignore()
        else:
            if getattr(self, "preferences_changed", False):
                self.remember()
            event.accept()

    def folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Setup folder", str(self.root))
        if folder and self.discard():
            self.open_root(Path(folder))

    def open_root(self, root):
        root = root.resolve()
        files = names(root)
        workspace = Workspace(root)
        first = workspace.get(files[0] if files else DEFAULT)
        self.root = root
        self.preferences_changed = False
        self.ws = workspace
        self.defaults = self.ws.shared
        self.local_changed = False
        self.location.setText(root.name + "   ·   Hover for full path")
        self.location.setToolTip(str(root))
        self.git.refresh()
        self.use(first)
        try:
            self.preferences = read(local_file(root, "preferences.json"))
        except (OSError, ValueError):
            self.preferences = {}
        self.dark = self.preferences.get("dark", self.dark) is True
        self.style()
        self.density.setCurrentText(str(self.preferences.get("density", "Compact")))
        self.apps.group.setChecked(self.preferences.get("group", False) is True)
        self.preferences_changed = False

    @property
    def shared(self):
        return self.doc is self.ws.default

    def switch(self):
        name = self.selector.currentText()
        self.selector.setCurrentText(self.doc.data["name"])
        if name != self.doc.data["name"]:
            self.guard(lambda: self.use(self.ws.get(name)))

    def use(self, doc):
        if doc is not self.ws.default and doc not in self.ws.docs:
            self.ws.docs.append(doc)
        self.doc = doc
        self.original = {}
        self.current = {}
        self.preview()

    def revert(self):
        if self.doc.dirty and QMessageBox.question(self, "Reopen", "Discard this draft only?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        if self.shared:
            self.ws.default = type(self.doc)(self.root)
            self.use(self.ws.default)
        else:
            new = Document.open(self.root, self.doc.path.stem) if self.doc.path else self.ws.default
            self.ws.docs.remove(self.doc)
            self.use(new)

    def ask_name(self, title):
        name, ok = QInputDialog.getText(self, title, "Unique computer name (up to 15 characters)")
        if ok:
            Document(self.root, new_profile(name)).destination()
            if any(d.data["name"].casefold() == name.casefold() for d in self.ws.docs):
                raise ValueError("That name already has an open draft.")
            return name

    def create(self, mode):
        if self.shared and mode != "New":
            raise ValueError("Create a computer with New from core.")
        if mode != "New" and self.doc.read_only:
            raise ValueError("Unsupported version. Read only.")
        name = self.ask_name(mode)
        if not name:
            return
        if mode != "New" and QMessageBox.question(
                self, mode, "Use current draft as a copy? Storage, share overrides and inbound roles "
                "will be cleared. Review access again. Your source draft stays open.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        data = new_profile(name) if mode == "New" else duplicate(self.doc.data, name)
        self.use(Document(self.root, data))
        self.save_as_pending = mode == "Save as"

    def rename(self):
        if self.shared:
            raise ValueError("Default cannot be renamed.")
        name = self.ask_name("Rename on next save")
        if name:
            self.change(lambda d: d.update(name=name))

    def import_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import profile", "", "Profiles (*.json)")
        if path:
            raw = Path(path).read_bytes()
            from .model import decode
            data = decode(raw)
            def loaded(_):
                doc = Document(self.root, data)
                doc.destination()
                if QMessageBox.question(self, "Review imported roles",
                                        "Review storage, access and share ownership before saving. Continue?") == QMessageBox.Yes:
                    self.use(doc)
            self.run(lambda: validate(self.root, raw), loaded)

    def export(self):
        if self.shared or self.current.get("errors") or not self.current:
            raise ValueError("Fix validation errors before export.")
        guard_public(self.root, json.dumps(self.current, ensure_ascii=False), self.ws.private.values())
        path, _ = QFileDialog.getSaveFileName(self, "Export a new file", "resolved.json", "JSON (*.json)")
        if path:
            dest = Path(path).resolve()
            if any((self.root / d) in dest.parents for d in ("profiles", "config", "local", ".git")):
                raise ValueError("Export outside configuration and Git folders.")
            atomic(dest, json.dumps(self.current, indent=2, ensure_ascii=False).encode(), lambda _: None, False)

    def save_file(self):
        self.save_scope("default" if self.shared else "profile")

    def save_scope(self, mode, preview=False):
        if self.job:
            return
        def reviewed(review):
            if review.keys:
                ok = impact_dialog(self, review, preview)
            elif review.errors:
                return self.error("\n".join(review.errors))
            else:
                ok = confirm(self, "Review changes", review.diff, "Save locally")
            if ok and not preview:
                self.run(review.save, saved)
        def saved(_):
            self.git.refresh()
            self.original = {}
            self.preview()
        self.run(lambda: self.ws.prepare(mode, self.doc), reviewed)

    def change(self, action, *args):
        if self.job or self.doc.read_only:
            return
        self.doc.edit(action, *args)
        self.preview()

    def history(self, forward):
        self.doc.history(forward)
        self.preview()

    def preview(self):
        if self.job:
            return
        self.local_changed = False
        self.defaults = self.ws.shared
        name = self.doc.data["name"]
        pending = [d.data["name"] for d in self.ws.docs]
        renamed = {d.path.stem for d in self.ws.docs if d.path and d.data["name"] != d.path.stem}
        choices = [DEFAULT] + sorted((set(names(self.root)) | set(pending)) - renamed)
        self.selector.clear()
        self.selector.addItems(choices)
        font = self.selector.font()
        font.setBold(True)
        self.selector.setItemData(0, font, Qt.FontRole)
        self.selector.setItemData(0, "Shared template · never a deployment target", Qt.ToolTipRole)
        self.selector.setCurrentText(name)
        self.other.clear()
        self.other.addItems([x for x in choices if x != name])
        self.current = {}
        self.indicate()
        def compute():
            requests = [self.ws.request(self.doc)]
            if not self.original and (self.doc.dirty or self.ws.default.dirty):
                if self.shared:
                    requests.append(dict(template=True))
                else:
                    requests.append(dict(pc=self.doc.saved if self.doc.path else new_profile(name)))
            results = resolve(self.root, requests)
            return results[0], self.original or results[-1]
        self.run(compute, self.render)

    def indicate(self):
        if not self.doc:
            return
        doc = self.doc
        state = "Read only" if doc.read_only else "Unsaved" if doc.dirty else "Saved"
        self.state.setText(("Shared  ·  " if self.shared else "") + state)
        self.setWindowTitle(f"{doc.data['name']}  ·  {state}  —  Windows Setup")
        self.undo.setEnabled(bool(doc.undo))
        self.redo.setEnabled(bool(doc.redo))
        result = self.current
        self.save.setText("Save Default" if self.shared else "Save profile")
        self.save.setToolTip(details("interface", self.save.text()) + "   Ctrl+S")
        self.save.setEnabled(bool(doc.dirty and result and not result["errors"] and not doc.read_only))
        self.more.setEnabled(self.ws.dirty)
        self.status.setText("   ·   ".join(f"{len(result.get(k, []))} {k}" for k in ("errors", "warnings", "unresolved")))
        drafts = [d.data["name"] for d in [self.ws.default] + self.ws.docs if d.dirty]
        private = "Private edits pending" if self.ws.private_dirty else (
            "Private saved locally" if any(i["status"] == "Saved locally" for i in
                                         result.get("readiness", {}).get("items", [])) else "Private inputs not shown")
        self.pending.setText(("Unsaved  " + ", ".join(drafts) if drafts else "Public files saved") + "\n" + private)
        self.pending.setMaximumHeight(100)
        self.pending.setToolTip(self.pending.text())
        for action in self.actions_menu.actions():
            if action.text().startswith(("Rename", "Duplicate", "Save as", "Export")):
                action.setEnabled(not self.shared and not doc.read_only)
        for b in self.management:
            b.setVisible(self.shared)
        for b in (self.default_link, self.promote, self.section_reset, self.all_reset, self.modified, self.different, self.reset_btn):
            b.setVisible(not self.shared)
        self.legend.setText("Shared repository   ·   Checked = On     Empty = Off     Machine roles and private values are separate."
                            if self.shared else "Computer profile   ·   Checked = Yes     Empty = No     Partial = Use default     Space toggles a checkbox.")

    def render(self, pair):
        self.current, self.original = pair
        result = self.current
        self.indicate()
        self.grid.setColumnHidden(3, self.shared)
        self.apps.grid.setColumnHidden(5, self.shared)
        self.apps.load(result, self.shared)
        ready = deepcopy(result)
        for row in ready.get("readiness", {}).get("items", []):
            file = "site.json" if row["source"] == "site" else f"computers/{self.doc.data['name']}.json"
            if row["status"] == "Saved locally" and file in self.ws.private_dirty:
                row["status"] = "Local draft"
        self.ready.load(ready, self.shared)
        if self.nav.currentRow() == 7:
            self.private.load()
        self.apps.setEnabled(not self.doc.read_only)
        self.messages.clear()
        for category in ("errors", "unresolved", "warnings"):
            for text in result.get(category, []):
                self.messages.addItem(f"{category.upper()}    {text}")
                self.messages.item(self.messages.count()-1).setToolTip(text)
        diffs = [d.diff() for d in [self.ws.default] + self.ws.docs if d.dirty]
        if self.ws.private_dirty:
            diffs.append("Private changes pending. Contents hidden.")
        self.views["File diff"].setPlainText("\n".join(diffs) or "No unsaved changes")
        delta = list(differences(effective(self.original), effective(result))) if result.get("settings") else []
        self.views["Effective changes"].setPlainText(
            "Saved → draft   ·   Effective application choices\n\n" + ("\n".join(delta) or "No effective changes"))
        overrides = []
        for path in result.get("overrides", []):
            overrides.append(f"{path}    {display(lookup(self.defaults, path))}  →  {display(lookup(result['settings'], path))}")
        for a in result.get("applications", []):
            if (a["install"], a["startup"]) != ("Inherit", "Inherit"):
                overrides.append(f"{a['id']}    Install {a['core']} → {a['install'].replace('Inherit','Default')}    Login {a['defaultLogin']} → {a['startup'].replace('Inherit','Default')}")
        self.views["Overrides"].setPlainText("\n".join(overrides) or "No explicit overrides")
        visible = deepcopy(result)
        for row in visible.get("applications", []):
            for key in ("install", "startup"):
                if row[key] == "Inherit":
                    row[key] = "Default"
        self.views["Resolved JSON"].setPlainText(json.dumps(visible, ensure_ascii=False, indent=2))
        self.views["Compare"].clear()
        self.settings_rows()
        if self.doc.read_only or not result.get("settings"):
            self.nav.setCurrentRow(5)
            self.tabs.setCurrentIndex(0)
            if self.doc.read_only:
                self.views["File diff"].setPlainText(self.doc.raw.decode("utf-8-sig"))
            elif self.doc.undo:
                self.messages.addItem("Undo the invalid edit with Ctrl+Z to restore the previous preview.")
        if getattr(self, "save_as_pending", False):
            self.save_as_pending = False
            self.save_file()

    def compare(self):
        name = self.other.currentText()
        if not name:
            return self.error("No other profile available.")
        def compute():
            other = resolve(self.root, [self.ws.request(self.ws.get(name))])[0]
            left, right = effective(self.current), effective(other)
            if self.shared or name == DEFAULT:
                left.pop("machine", None)
                right.pop("machine", None)
            lines = [f"{self.doc.data['name']} → {name}", *other["errors"], *differences(left, right)]
            return "\n".join(lines)
        def show(text):
            self.views["Compare"].setPlainText(text)
            self.tabs.setCurrentIndex(4)
        self.run(compute, show)

    def navigate(self, index):
        self.stack.setCurrentIndex([0, 1, 1, 1, 1, 2, 3, 4, 5][index])
        page_info = entry("pages", PAGES[index])
        self.title.setText(page_info.get("category", "Configuration") + "   /   " + page_info.get("title", self.nav.item(index).text()))
        self.intro.setText(page_info.get("short", "Review configuration before saving."))
        self.tools.setVisible(index < 5)
        self.legend.setVisible(index < 5)
        if index == 7:
            self.guard(self.private.load)
        elif self.local_changed:
            self.preview()
        if 1 <= index <= 4:
            self.query.clear()
            self.settings_rows()
        if index == 6:
            self.git.refresh()

    def search(self):
        query = self.apps.query if self.nav.currentRow() == 0 else self.query
        query.setFocus()
        query.selectAll()

    def jump(self, item):
        text = item.text()
        for path in sorted(self.fields, key=len, reverse=True):
            if path.removeprefix("machine.") in text:
                self.modified.setChecked(False)
                self.nav.setCurrentRow({"windows": 1, "network": 2, "machine": 2,
                                        "maintenance": 3, "media": 4}[path.split(".")[0]])
                self.query.setText(path)
                self.grid.selectRow(0)
                self.grid.setFocus()
                return
        self.nav.setCurrentRow(0)
        self.apps.filter.setCurrentIndex(7 if "overlap" in text else 5 if "ERROR" in text else 6)
        self.apps.query.clear()

    def settings_rows(self):
        idx = self.nav.currentRow()
        if not 1 <= idx <= 4 or not self.doc:
            return
        prefixes = [(), ("windows.", "machine.localLlm"), ("network.", "machine."),
                    ("maintenance.",), ("media.",)][idx]
        result = self.current
        rows, keys, checks, tips = [], [], {}, {}
        def pretty(value):
            if isinstance(value, list):
                return "\n".join(map(str, value)) or "None"
            if isinstance(value, dict):
                return "\n".join(f"{k}   {pretty(v)}" for k, v in value.items())
            if isinstance(value, bool):
                return "Yes" if value else "No"
            return "None" if value is None else str(value)
        for path, rule in self.fields.items():
            if not path.startswith(prefixes) or (idx == 2 and path == "machine.localLlm"):
                continue
            machine = path.startswith("machine.")
            if machine and self.shared:
                continue
            overridden = path in result.get("overrides", [])
            if not self.shared and self.modified.isChecked() and not overridden:
                continue
            try:
                value = lookup(result, path if machine else "settings." + path)
                default = None if machine else lookup(self.defaults, path)
            except (KeyError, TypeError):
                continue
            if not self.shared and self.different.isChecked() and (machine or default == value):
                continue
            record = entry(group_for(path), path)
            title = record.get("title", path)
            section = path.rsplit(".", 1)[0]
            source = "Computer" if machine else "Shared" if self.shared else "Override" if overridden else DEFAULT
            if self.query.text().casefold() not in (path + title + pretty(value) + hint(path)).casefold():
                continue
            choice = pretty(value) if machine or self.shared or overridden else "Default"
            if isinstance(value, bool):
                tri = not machine and not self.shared and rule == "bool"
                checks[path, 1] = (None if tri and not overridden else value, tri, rule == "bool")
                if rule != "bool":
                    choice = "Fixed"
            elif self.shared or machine:
                choice = "Edit…"
            tips[path, 0] = details(group_for(path), path) or path
            keys.append(path)
            rows.append([title, choice, pretty(value), "—" if machine else pretty(default), source, section])
        self.grid.fill(rows, keys=keys, checks=checks, tips=tips)
        self.describe()

    def describe(self):
        selected = self.grid.selected()
        path = selected[0] if selected else ""
        self.explain.setText((path + "   /   " + hint(path)) if path else "Select a setting for details. Press Enter to edit.")
        self.edit_btn.setEnabled(len(selected) == 1 and not self.doc.read_only)
        self.reset_btn.setEnabled(any(p in self.current.get("overrides", []) for p in selected))
        for control in (self.bulk_yes, self.bulk_no):
            control.setEnabled(bool(selected) and all(self.fields[p] == "bool" for p in selected))

    def edit_setting(self):
        if not self.edit_btn.isEnabled():
            return
        path = self.grid.selected()[0]
        value = lookup(self.current, path if path.startswith("machine.") else "settings." + path)
        dialog = ValueDialog(self, path, self.fields[path], value)
        if dialog.exec():
            self.change(setting, path, dialog.value, self.fields[path] == "bool" and dialog.value is None)

    def bulk(self, value=None):
        paths = self.grid.selected()
        def apply(data):
            for path in paths:
                if value is not None or path in self.current.get("overrides", []):
                    setting(data, path, value, value is None)
        self.change(apply)

    def reset_setting(self):
        self.bulk()

    def reset_scope(self, everything):
        section = None if everything else ["applications", "windows", "network", "maintenance", "media"][self.nav.currentRow()]
        if not self.shared and not self.doc.read_only and QMessageBox.question(self, "Use default", f"Reset {section or 'all shared choices'} to Default? Machine fields stay unchanged.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            self.change(reset, section)

    def app_choice(self, ids, field, choice):
        self.change(shared_choices if self.shared else preference, ids, field, choice)

    def go_default(self):
        app = self.nav.currentRow() == 0
        selection = (self.apps.grid if app else self.grid).selected()
        if not app and selection and selection[0].startswith("machine."):
            return self.error("This setting belongs to a computer only.")
        self.use(self.ws.default)
        if selection:
            if app:
                self.apps.filter.setCurrentIndex(0)
                self.apps.query.setText(selection[0])
            else:
                self.query.setText(selection[0])

    def promote_selected(self):
        app = self.nav.currentRow() == 0
        selected = (self.apps.grid if app else self.grid).selected()
        if not selected or any(k.startswith("machine.") for k in selected):
            return self.error("Select one or more shared settings.")
        def promote(data):
            for key in selected:
                if app:
                    field = self.apps.field.currentText()
                    row = self.apps.rows[key]
                    if field == "Startup" and not (row["selected"] and row["supported"]):
                        raise ValueError("Select an application with available startup controls.")
                    value = row["selected" if field == "Install" else "login"]
                    shared_choices(data, [key], field, "Yes" if value else "No")
                else:
                    setting(data, key, deepcopy(lookup(self.current["settings"], key)))
        title = self.apps.field.currentText() if app else "settings"
        if QMessageBox.question(self, "Promote to Default", f"Copy {title} to the shared draft? Local overrides stay explicit.") == QMessageBox.Yes:
            self.ws.default.edit(promote)
            self.go_default()

    def inventory(self, action):
        if not self.shared:
            return
        selected = self.apps.grid.selected()
        apps = self.ws.shared["applications"]["apps"]
        if action in ("Impact", "Save inventory"):
            return self.save_scope("default" if action == "Impact" else "inventory", action == "Impact")
        if action == "Categories":
            cats = sorted({a.get("category", "Other") for a in apps.values()})
            old, ok = QInputDialog.getItem(self, "Rename category", "Shared label", cats, 0, False)
            if ok:
                new, ok = QInputDialog.getText(self, "Rename category", "New or existing label")
                if ok and new.strip():
                    def rename(data):
                        for app in data["settings"]["applications"]["apps"].values():
                            if app.get("category", "Other") == old:
                                app["category"] = new.strip()
                    self.change(rename)
            return
        if action != "Add" and len(selected) != 1:
            raise ValueError("Select one application first.")
        key = "" if action == "Add" else selected[0]
        if action == "Remove":
            refs = app_references(key, self.ws.shared, self.ws.profiles(True))
            if refs:
                raise ValueError("Resolve references before removing this ID.\n" + "\n".join(refs))
            if QMessageBox.question(self, "Remove shared record",
                    f"Remove {key} from the inventory draft for all computers? No uninstall will occur.",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
                self.change(shared_app, key, None)
        else:
            dialog = InventoryDialog(self, key, action == "Duplicate")
            if dialog.exec():
                self.change(shared_app, dialog.ident, dialog.record)

    def checklist(self):
        rows = self.current["readiness"]["items"]
        lines = ["Installation inputs • configuration only"]
        for row in rows:
            if row["status"] in ("During installation", "Missing required", "Unresolved dependency"):
                lines.append("[ ] " + row["field"] + " — " + row["status"])
            elif row["status"] == "Invalid configuration":
                lines.append("[ ] Resolve configuration errors in Review")
        path, _ = QFileDialog.getSaveFileName(self, "Save checklist", "checklist.txt", "Text (*.txt)")
        if path:
            dest = Path(path).resolve()
            if dest.suffix.lower() != ".txt" or any((self.root / d) in dest.parents for d in ("profiles","config","local",".git")):
                raise ValueError("Choose a new text file outside configuration folders.")
            guard_public(self.root, "\n".join(lines), self.ws.private.values())
            atomic(dest, ("\n".join(lines) + "\n").encode(), lambda _: None, False)

    def expand_row(self):
        (self.apps.grid if self.nav.currentRow() == 0 else self.grid).toggle_row()

    def resize_rows(self, density):
        self.density.blockSignals(True)
        self.density.setCurrentText(density)
        self.density.blockSignals(False)
        for grid in (self.grid, self.apps.grid, self.ready.grid):
            grid.density = density
            grid.expanded.clear()
            grid.heights()
        self.preferences_changed = True

    def remember(self):
        if not hasattr(self, "root") or getattr(self, "loading", False):
            return
        try:
            path = local_file(self.root, "preferences.json", writing=True)
            raw = contents(path)
            settings = dict(self.preferences, dark=self.dark, density=self.density.currentText(),
                            group=self.apps.group.isChecked())
            def check(tmp):
                if contents(path) != raw:
                    raise ValueError("Preferences changed.")
            path.parent.mkdir(exist_ok=True)
            atomic(path, encode(settings), check, raw is not None)
            self.preferences = settings
        except (ValueError, OSError):
            self.location.setText("Preferences are session-only. Check local permissions or Git exclusion.")
