"""Inventory, local-only input, readiness and impact controls."""
from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)
from .views import show_example, Grid, SCHEMA, button, combo, display, layout, viewer
from .help import hint, details
from .workspace import DEFAULT
from .inventory import Dependencies, PackagePicker, new_id

COMMON_UPDATES = ["Automatic", "Check at app launch", "Manual"]
UPDATES = {"winget": ["WinGet", *COMMON_UPDATES], "portable": COMMON_UPDATES,
           "vendor": COMMON_UPDATES, "steam": ["Handled by Steam"]}


class InventoryDialog(QDialog):
    def __init__(self, window, ident="", copy=False):
        super().__init__(window)
        self.setWindowTitle("Shared inventory   /   " + ("Duplicate" if copy else "Edit" if ident else "Add"))
        self.resize(610, 680)
        self.apps = window.ws.shared["applications"]["apps"]
        self.old = self.apps.get(ident, {})
        self.editing = bool(ident and not copy)
        self.original_id = ident if self.editing else ""
        self.update_choices = {}
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Shared across computers. Review the impact before saving Default."))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        scroll.setWidget(page)
        box.addWidget(scroll)
        form = QFormLayout(page)
        self.inputs = {}
        for key, label in [("displayName", "Display name"), ("category", "Category"),
                           ("description", "Description"), ("method", "Install method"), ("package", "Package ID"),
                           ("update", "Update method"), ("website", "Website (HTTPS)"),
                           ("core", "Install by default"), ("startupSupported", "Supports login"),
                           ("login", "Start by default"),
                           ("requires", "Requires"), ("settings", "Settings dependency")]:
            val = self.old.get(key, "")
            if key in ("core", "login", "startupSupported"):
                w = QCheckBox()
                w.setChecked(self.old.get(key, key == "startupSupported"))
            elif key == "category":
                w = combo(sorted({a.get(key, "Other") for a in self.apps.values()} | {"Other"}))
                w.setEditable(True)
                w.setCurrentText(val or "Other")
            elif key in ("method", "settings"):
                w = combo(SCHEMA["app"][key].lstrip("?").split("|"))
                w.setCurrentText(val or ("none" if key == "settings" else "winget"))
            elif key == "description":
                w = QPlainTextEdit(val)
                w.setFixedHeight(72)
            elif key == "requires":
                w = Dependencies(self.apps, self.original_id, val or [])
            elif key == "update":
                w = combo([])
                w.setToolTip("Choose who checks for updates. App launch means opening the app, not signing in to Windows.")
            elif key == "package":
                self.packages = PackagePicker(self.inputs["displayName"], self.identifier, "" if copy else val)
                self.inputs[key] = self.packages.field
                self.packages.field.setAccessibleName(label)
                form.addRow(label, self.packages)
                continue
            elif key == "displayName":
                w = QLineEdit((val or ident) if self.editing else "")
            else:
                w = QLineEdit(val)
            if key == "category":
                show_example(w.lineEdit(), "app.category")
            elif isinstance(w, (QLineEdit, QPlainTextEdit)) and not w.isReadOnly():
                show_example(w, "app." + key)
            self.inputs[key] = w
            w.setAccessibleName(label)
            form.addRow(label, w)
        self.inputs["method"].currentTextChanged.connect(self.method_changed)
        self.method_changed(self.inputs["method"].currentText())
        self.finished.connect(lambda _: self.packages.cancel())
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def identifier(self):
        return self.original_id or new_id(self.inputs["displayName"].text(), self.apps)

    def method_changed(self, method):
        update = self.inputs["update"]
        if hasattr(self, "previous_method"):
            self.update_choices[self.previous_method] = update.currentData()
        self.previous_method = method
        self.packages.setEnabled(method == "winget")
        self.packages.reset()
        old = self.old.get("update") if method == self.old.get("method") else None
        selected = self.update_choices.get(method, old)
        update.clear()
        if method != "steam":
            update.addItem("Unspecified", "")
        for option in UPDATES[method]:
            update.addItem(option, option)
        if selected and method != "steam":
            if update.findData(selected) < 0:
                update.addItem(f"{selected} (existing)", selected)
            update.setCurrentIndex(update.findData(selected))
        update.setEnabled(method != "steam")

    def submit(self):
        name = self.inputs["displayName"].text().strip()
        self.ident = self.identifier()
        if not name or not self.ident:
            QMessageBox.warning(self, "Display name", "Enter a name with letters or numbers.")
            return
        if name != self.old.get("displayName", self.original_id) or not self.editing:
            if any(k != self.original_id and name.casefold() == a.get("displayName", k).casefold()
                   for k, a in self.apps.items()):
                QMessageBox.warning(self, "Display name", "This name already exists. Add a distinguishing word.")
                return
        self.record = deepcopy(self.old)
        if not self.editing:
            self.record.pop("function", None)
        for key, w in self.inputs.items():
            if key == "requires":
                value = list(w.selected)
            elif key == "package" and self.inputs["method"].currentText() != "winget":
                if self.editing and self.old["method"] == self.inputs["method"].currentText():
                    continue
                value = ""
            elif key == "update":
                value = w.currentData()
            elif key == "displayName" and name == self.ident and key not in self.old:
                continue
            elif isinstance(w, QCheckBox):
                value = w.isChecked()
                if key == "startupSupported" and value and key not in self.old:
                    continue
            elif isinstance(w, QPlainTextEdit):
                value = w.toPlainText().strip()
            else:
                value = (w.currentText() if hasattr(w, "currentText") else w.text()).strip()
            if value in ("", []) or (key == "settings" and value == "none" and key not in self.old):
                self.record.pop(key, None)
            else:
                self.record[key] = value
        self.accept()


class LocalPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.key = None
        box = layout()
        self.setLayout(box)
        bar = layout(True)
        self.scope = combo(["Common site", "This computer"])
        self.scope.activated.connect(lambda: window.guard(self.load))
        bar.addWidget(self.scope)
        self.state = QLabel()
        bar.addWidget(self.state)
        bar.addStretch()
        bar.addWidget(button("Save private", lambda: window.save_scope("private")))
        box.addLayout(bar)
        note = QLabel("Never enter passwords, tokens or keys. Use a non-secret alias such as ref:backup or choose an installation prompt.")
        note.setWordWrap(True)
        box.addWidget(note)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        box.addWidget(self.scroll)
        body = QWidget()
        self.scroll.setWidget(body)
        form = QFormLayout(body)
        self.inputs = {}
        for field, rule in SCHEMA["site"].items():
            if field == "prompt":
                continue
            line = QHBoxLayout()
            mode = combo(["Not supplied", "Local value", "Ask at install"])
            if rule in ("accounts", "cidrs"):
                value = QPlainTextEdit()
                value.setFixedHeight(64)
                value.textChanged.connect(self.record)
            else:
                value = QLineEdit()
                value.textEdited.connect(self.record)
            for control in (mode, value):
                control.setAccessibleName(field + (" source" if control == mode else " private value"))
                control.setToolTip(details("networking", "site." + field) or hint("site." + field))
                line.addWidget(control)
            show_example(value, "site." + field)
            mode.currentIndexChanged.connect(self.record)
            self.inputs[field] = mode, value
            label = QLabel(field + ("\nSensitive reference" if rule == "reference" else "\nPrivate local"))
            label.setToolTip(details("networking", "site." + field) or hint("site." + field))
            if rule in ("accounts", "cidrs"):
                label.setText(label.text() + " · One per line")
            form.addRow(label, line)
        box.addWidget(button("Refresh preview", window.preview))

    def load(self):
        self.key = None
        name = self.window.doc.data["name"]
        if name == DEFAULT:
            self.scope.setCurrentIndex(0)
        self.scope.setEnabled(name != DEFAULT)
        scoped = self.scope.currentIndex()
        key = f"computers/{name}.json" if scoped else "site.json"
        self.scroll.setEnabled(False)
        data = self.window.ws.local(key)
        for field, (mode, value) in self.inputs.items():
            val = data.get(field)
            mode.setItemText(0, "Use common site" if scoped else "Not supplied")
            mode.setCurrentIndex(2 if field in data.get("prompt", []) else 1 if field in data else 0)
            if isinstance(value, QPlainTextEdit):
                value.setPlainText("\n".join(val) if isinstance(val, list) and all(isinstance(i, str) for i in val) else "")
            else:
                value.setText(val if isinstance(val, str) else "")
            value.setEnabled(mode.currentIndex() == 1)
        self.key = key
        self.scroll.setEnabled(True)
        self.update_state()

    def update_state(self):
        ws = self.window.ws
        state = "Unsaved" if self.key in ws.private_dirty else "Saved outside Git" if ws.private_raw[self.key] is not None else "Not supplied"
        self.state.setText(f"local/{self.key}   ·   {state}")

    def record(self):
        if not self.key:
            return
        data = self.window.ws.private[self.key]
        for field, (mode, value) in self.inputs.items():
            if self.sender() not in (mode, value):
                continue
            value.setEnabled(mode.currentIndex() == 1)
            prompts = [k for k in data.get("prompt", []) if k != field] if isinstance(data.get("prompt"), list) else []
            data.pop(field, None)
            if mode.currentIndex() == 2:
                prompts.append(field)
            elif mode.currentIndex() == 1:
                if isinstance(value, QPlainTextEdit):
                    data[field] = [v.strip() for v in value.toPlainText().splitlines() if v.strip()]
                else:
                    data[field] = value.text().strip() or None
            if prompts:
                data["prompt"] = prompts
            else:
                data.pop("prompt", None)
        self.update_state()
        self.window.indicate()
        self.window.local_changed = True

    def focus_field(self, field):
        if field in self.inputs:
            self.scroll.ensureWidgetVisible(self.inputs[field][0])
            self.inputs[field][0].setFocus()


class Readiness(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        box = layout()
        self.setLayout(box)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        self.grid = Grid(["Requirement", "State", "Source", "Priority"], [260, 210, 160, 110])
        self.grid.cellActivated.connect(self.jump)
        box.addWidget(self.grid)
        self.export = button("Export checklist", lambda: window.guard(window.checklist))
        box.addWidget(self.export)

    def load(self, result, shared):
        report = result.get("readiness", {})
        rows = report.get("items", [])
        status = report.get("status", "Blocked by configuration problems")
        if not report and not shared:
            rows = [dict(field="Check validation", status="Invalid configuration", source="Review")]
        if shared:
            self.summary.setText("Default is a shared template. Select a computer to check readiness.")
        else:
            self.summary.setText(f"{status}    ·    {report.get('remaining', 1)} remaining    ·    Enter opens a field")
        self.export.setEnabled(bool(report) and not shared)
        self.grid.fill([[i["field"], i["status"], i["source"] or "Not supplied",
                         "Required" if i.get("required", True) else "Optional"] for i in rows])
        self.grid.sortItems(1)

    def jump(self, row, col):
        w = self.window
        field = self.grid.key(row)
        if field in SCHEMA["site"]:
            w.private.scope.setCurrentIndex(int(self.grid.item(row, 2).text() != "site"))
            w.nav.open("private")
            w.private.focus_field(field)
        elif self.grid.item(row, 2).text() == "Application ID":
            w.locate("applications", field)
        else:
            w.nav.open("review")


def impact_dialog(parent, review, preview=False):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Review shared changes")
    dialog.resize(min(1100, parent.width()), min(710, parent.height()))
    box = QVBoxLayout(dialog)
    box.addWidget(QLabel(f"{len(review.names)} saved computers checked    ·    {len(review.errors)} errors"))
    tabs = QTabWidget()
    box.addWidget(tabs)
    impact = QWidget()
    content = QVBoxLayout(impact)
    changed = QCheckBox("Effective changes only")
    content.addWidget(changed)
    table = Grid(["Computer", "Setting", "Previous", "Proposed", "Source"], [155, 240, 190, 190, 150])
    table.density = "Comfortable"
    content.addWidget(table)
    def refresh():
        table.fill([[name, path, display(a), display(b), source] for name, path, a, b, source in review.rows
                    if not changed.isChecked() or (a != b and source != "Shared metadata")])
    changed.toggled.connect(refresh)
    refresh()
    tabs.addTab(impact, "Computer impact")
    for label, text in (("Exact public diff", review.diff), ("Validation", "\n".join(review.errors) or "No errors")):
        view = viewer()
        view.setPlainText(text)
        tabs.addTab(view, label)
    from .catalog import review_text
    notes = viewer()
    notes.setLineWrapMode(notes.LineWrapMode.WidgetWidth)
    notes.setPlainText("\n\n".join(
        review_text(name, [dict(path=k, previous=a, proposed=b, source=src)
                           for pc, k, a, b, src in review.rows if pc == name], assessment)
        for name, assessment in review.assessments.items()))
    tabs.addTab(notes, "Planning notes")
    if review.errors:
        tabs.setCurrentWidget(view)
    controls = QDialogButtonBox(QDialogButtonBox.Cancel)
    if not preview and not review.errors:
        controls.addButton("Save reviewed files", QDialogButtonBox.AcceptRole)
    controls.accepted.connect(dialog.accept)
    controls.rejected.connect(dialog.reject)
    box.addWidget(controls)
    return dialog.exec() == QDialog.Accepted
