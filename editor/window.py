"""On-demand profile editor. All validation and effective values come from Plan.ps1."""
import json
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
                applications={a["id"]: [a["selected"], a["login"]] for a in result["applications"]})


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
        self.undo = button("Undo", lambda: self.history(False), "Ctrl+Z")
        self.redo = button("Redo", lambda: self.history(True), "Ctrl+Y")
        self.save = button("Save…", self.save_file, "Ctrl+S")
        self.save.setObjectName("primary")
        self.theme = button("Theme", self.toggle)
        for w in (self.selector, menu_button, self.state):
            top.addWidget(w)
        top.addStretch()
        for w in (self.undo, self.redo, self.theme, self.save):
            top.addWidget(w)
        box.addLayout(top)
        content = layout(True)
        side = layout()
        self.nav = QListWidget()
        self.nav.setFixedWidth(169)
        self.nav.addItems(["Applications", "Windows", "Network & storage", "Maintenance",
                           "Setup media", "Review", "Git"])
        side.addWidget(self.nav)
        self.git_label = QLabel()
        self.git_label.setFixedWidth(169)
        self.git_label.setWordWrap(True)
        side.addWidget(self.git_label)
        content.addLayout(side)
        self.stack = QStackedWidget()
        content.addWidget(self.stack, 1)
        box.addLayout(content, 1)
        self.apps = Applications(lambda *args: self.change(preference, *args))
        self.stack.addWidget(self.apps)
        self.build_settings()
        self.build_review()
        self.git = GitView(self)
        self.stack.addWidget(self.git)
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
        for i in range(7):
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
        self.query.textChanged.connect(self.settings_rows)
        self.modified.toggled.connect(self.settings_rows)
        bar.addWidget(self.query)
        bar.addWidget(self.modified)
        box.addLayout(bar)
        self.grid = Grid(["Setting", "Effective value", "Source", "Default"],
                         [360, 210, 100, 210])
        self.grid.setSelectionMode(Grid.SelectionMode.SingleSelection)
        self.grid.itemSelectionChanged.connect(self.describe)
        self.grid.cellActivated.connect(self.edit_setting)
        box.addWidget(self.grid)
        self.explain = QLabel()
        self.explain.setWordWrap(True)
        box.addWidget(self.explain)
        bar = layout(True)
        self.edit_btn = button("Edit value…", self.edit_setting)
        self.reset_btn = button("Reset to inherited", self.reset_setting)
        bar.addWidget(self.edit_btn)
        bar.addWidget(self.reset_btn)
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
            QLineEdit,QComboBox,QSpinBox,QPushButton,QMenu,QAbstractItemView,QPlainTextEdit {{
                background:{panel};border:1px solid {line};border-radius:4px;
                selection-background-color:{selected};selection-color:{ink};}}
            QLineEdit,QPushButton,QComboBox,QSpinBox {{padding:5px 9px;min-height:19px;}}
            QAbstractItemView {{alternate-background-color:{alt};}}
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
        self.job = Job(work)
        self.centralWidget().setEnabled(False)
        self.status.setText("Working…")
        def finished():
            job, self.job = self.job, None
            self.centralWidget().setEnabled(True)
            self.indicate()
            job.deleteLater()
            if job.error:
                self.error(job.error)
            else:
                self.guard(lambda: success(job.result))
        self.job.finished.connect(finished)
        self.job.start()

    def discard(self):
        return not self.doc or not self.doc.dirty or QMessageBox.question(
            self, "Unsaved changes", "Discard the current draft?", QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No) == QMessageBox.Yes

    def closeEvent(self, event):
        if self.job or not self.discard():
            event.ignore()
        else:
            event.accept()

    def folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Setup folder", str(self.root))
        if folder and self.discard():
            self.open_root(Path(folder))

    def open_root(self, root):
        root = root.resolve()
        files = names(root)
        defaults = {k: read(root / "config" / (k + ".json"))
                    for k in ("windows", "network", "maintenance", "media")}
        doc = Document.open(root, files[0]) if files else Document(root, new_profile("NewPC"))
        self.root, self.defaults = root, defaults
        self.location.setText(str(root))
        self.location.setToolTip(str(root))
        self.git.refresh()
        self.use(doc)

    def switch(self):
        name = self.selector.currentText()
        self.selector.setCurrentText(self.doc.data["name"])
        if name != self.doc.data["name"] and self.discard():
            self.guard(lambda: self.use(Document.open(self.root, name)))

    def use(self, doc):
        self.doc = doc
        self.original = {}
        self.current = {}
        self.apps.query.clear()
        self.apps.filter.setCurrentIndex(0)
        self.preview()

    def revert(self):
        if self.discard():
            if self.doc.path:
                self.use(Document.open(self.root, self.doc.path.stem))
            else:
                self.open_root(self.root)

    def ask_name(self, title):
        name, ok = QInputDialog.getText(self, title, "Unique computer name (up to 15 characters)")
        if ok:
            Document(self.root, new_profile(name)).destination()
            return name

    def create(self, mode):
        if mode == "New" and not self.discard():
            return
        if mode != "New" and self.doc.read_only:
            raise ValueError("Unsupported version. Read only.")
        name = self.ask_name(mode)
        if not name:
            return
        if mode != "New" and QMessageBox.question(
                self, mode, "Use current draft as a copy? Storage, share overrides and inbound roles "
                "will be cleared. Review access again. Unsaved edits will only remain in the copy.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        data = new_profile(name) if mode == "New" else duplicate(self.doc.data, name)
        self.use(Document(self.root, data))
        self.save_as_pending = mode == "Save as"

    def rename(self):
        name = self.ask_name("Rename on next save")
        if name:
            self.change(lambda d: d.update(name=name))

    def import_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import profile", "", "Profiles (*.json)")
        if path and self.discard():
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
        if self.current.get("errors") or not self.current:
            raise ValueError("Fix validation errors before export.")
        path, _ = QFileDialog.getSaveFileName(self, "Export a new file", "resolved.json", "JSON (*.json)")
        if path:
            dest = Path(path).resolve()
            if any((self.root / d) in dest.parents for d in ("profiles", "config", "local", ".git")):
                raise ValueError("Export outside configuration and Git folders.")
            atomic(dest, json.dumps(self.current, indent=2, ensure_ascii=False).encode(), lambda _: None, False)

    def save_file(self):
        if self.job or not self.save.isEnabled():
            return
        if confirm(self, "Review exact profile changes", self.doc.diff(), "Save locally"):
            def saved(_):
                self.git.refresh()
                self.use(self.doc)
            self.run(lambda: self.doc.save(self.reviewed_inputs), saved)

    def change(self, action, *args):
        self.doc.edit(action, *args)
        self.preview()

    def history(self, forward):
        self.doc.history(forward)
        self.preview()

    def preview(self):
        stamp = inputs(self.root)
        if stamp != getattr(self, "reviewed_inputs", None):
            self.defaults = {key: read(self.root / "config" / (key + ".json")) for key in self.defaults}
            self.original = {}
        self.reviewed_inputs = stamp
        names_here = names(self.root)
        name = self.doc.data["name"]
        self.selector.clear()
        self.selector.addItems(list(dict.fromkeys([name] + names_here)))
        self.other.clear()
        self.other.addItems([x for x in names_here if x != name])
        self.current = {}
        self.indicate()
        def compute():
            current = plan(self.root, self.doc.data)
            baseline = self.original or (current if not self.doc.dirty else
                                         plan(self.root, self.doc.saved if self.doc.path else new_profile(name)))
            if inputs(self.root) != stamp:
                raise ValueError("Planner inputs changed. Refresh the preview.")
            return current, baseline
        self.run(compute, self.render)

    def indicate(self):
        if not self.doc:
            return
        doc = self.doc
        state = "Read only" if doc.read_only else "Unsaved" if doc.dirty else "Saved"
        self.state.setText(state)
        self.setWindowTitle(f"{doc.data['name']}  ·  {state}  —  Windows Setup")
        self.undo.setEnabled(bool(doc.undo))
        self.redo.setEnabled(bool(doc.redo))
        result = self.current
        self.save.setEnabled(bool(doc.dirty and result and not result["errors"] and not doc.read_only))
        self.status.setText("   ·   ".join(f"{len(result.get(k, []))} {k}" for k in ("errors", "warnings", "unresolved")))

    def render(self, pair):
        self.current, self.original = pair
        result = self.current
        self.indicate()
        self.apps.load(result)
        self.apps.setEnabled(not self.doc.read_only)
        self.messages.clear()
        for category in ("errors", "unresolved", "warnings"):
            for text in result.get(category, []):
                self.messages.addItem(f"{category.upper()}    {text}")
                self.messages.item(self.messages.count()-1).setToolTip(text)
        self.views["File diff"].setPlainText(self.doc.diff() or "No unsaved changes")
        delta = list(differences(effective(self.original), effective(result))) if result.get("settings") else []
        self.views["Effective changes"].setPlainText(
            "Saved → draft   ·   Application values [selected, login]\n\n" + ("\n".join(delta) or "No effective changes"))
        overrides = []
        for path in result.get("overrides", []):
            overrides.append(f"{path}    {display(lookup(self.defaults, path))}  →  {display(lookup(result['settings'], path))}")
        for a in result.get("applications", []):
            if (a["install"], a["startup"]) != ("Inherit", "Inherit"):
                overrides.append(f"{a['id']}    Install {a['core']} → {a['install']}    Login {a['defaultLogin']} → {a['startup']}")
        self.views["Overrides"].setPlainText("\n".join(overrides) or "All shared settings inherited")
        self.views["Resolved JSON"].setPlainText(json.dumps(result, ensure_ascii=False, indent=2))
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
        def compared(result):
            lines = [f"{self.doc.data['name']} → {name}", *result["errors"]]
            lines.extend(f"{d['path']}    {display(d['from'])}  →  {display(d['to'])}"
                         for d in result.get("differences", []))
            self.views["Compare"].setPlainText("\n".join(lines))
            self.tabs.setCurrentIndex(4)
        self.run(lambda: plan(self.root, self.doc.data, name), compared)

    def navigate(self, index):
        self.stack.setCurrentIndex([0, 1, 1, 1, 1, 2, 3][index])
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
        rows = []
        for path in self.fields:
            if not path.startswith(prefixes) or (idx == 2 and path == "machine.localLlm"):
                continue
            machine = path.startswith("machine.")
            overridden = path in result.get("overrides", [])
            if self.modified.isChecked() and not overridden and not machine:
                continue
            try:
                val = display(lookup(result, path if machine else "settings." + path))
                default = "—" if machine else display(lookup(self.defaults, path))
            except (KeyError, TypeError):
                continue
            source = "Machine" if machine else "Override" if overridden else "Inherited"
            if self.query.text().casefold() in (path + val + hint(path)).casefold():
                rows.append([path, val, source, default])
        self.grid.fill(rows)
        self.describe()

    def describe(self):
        selected = self.grid.selected()
        path = selected[0] if selected else ""
        self.explain.setText((path + "   /   " + hint(path)) if path else "Select a setting for details. Press Enter to edit.")
        self.edit_btn.setEnabled(bool(path) and not self.doc.read_only)
        self.reset_btn.setEnabled(path in self.current.get("overrides", []))

    def edit_setting(self):
        if not self.edit_btn.isEnabled():
            return
        path = self.grid.selected()[0]
        value = lookup(self.current, path if path.startswith("machine.") else "settings." + path)
        dialog = ValueDialog(self, path, self.fields[path], value)
        if dialog.exec():
            self.change(setting, path, dialog.value)

    def reset_setting(self):
        self.change(setting, self.grid.selected()[0], None, True)
