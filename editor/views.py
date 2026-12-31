"""Dense Qt tables and schema-driven value controls."""
import json
import string
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from .model import ROOT, read

SCHEMA = read(ROOT / "planner/schema.json")
HELP = {
    "windows.longPaths": "Allow long paths for compatible programs. Test legacy applications.",
    "windows.contextMenu": "File Explorer context menu style. Leave the Windows default to preserve current behavior.",
    "windows.pdfReader": "Enter an exact selected inventory ID. Default app associations need user review.",
    "windows.sandbox": "Needs virtualization and may require restart. Development shares writable host files.",
    "windows.python": "Installer must be selected. Verify both commands outside virtual environments.",
    "windows.powerToys": "Select PowerToys to use modules. Clipboard and file sharing cross computers.",
    "windows.disable": "Privacy and background preferences. Each entry needs a supported policy.",
    "windows.removeAfterReview": "Review candidates only. Verify backups before removing software.",
    "windows.protect": "Keep the shared protections. Preserve security, servicing and driver dependencies.",
    "windows.services": "Preserve services. Login choices are separate. Generic disable lists are forbidden.",
    "windows": "Windows preference. Machine policies and optional features may require elevation and restart.",
    "network.drives": "Replace the complete mapping. Use each letter once. Actual UNC paths stay private.",
    "network.share": "Owner must host the share on matching storage. Keep private users outside profiles.",
    "network": "Use trusted private networks and named users only. Test keys and alternate access first.",
    "machine.storage": "Select an existing volume. Verify its private ID before future use. Formatting is always off.",
    "machine": "Machine role. Inbound access needs explicit trusted networks and users in local/site.json.",
    "maintenance.backup": "Use a private UNC reference. Test recovery separately. No drive mappings for tasks.",
    "maintenance.updates.activeHoursLocal": "Local start and end hours, 0–23. Overnight ranges are allowed.",
    "maintenance.updates": "Update preferences may need machine policy. Restart requires approval.",
    "maintenance.report": "Future notifications. Keep tokens and private report destinations out of profiles.",
    "maintenance": "Planned audit or maintenance preference. No tasks run here.",
    "media": "Future setup media preference. Use a protected local path and keep manual disk selection.",
}


def hint(path: str) -> str:
    return next((text for prefix, text in HELP.items() if path.startswith(prefix)), "")


def layout(row=False):
    box = QHBoxLayout() if row else QVBoxLayout()
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(7)
    return box


def page():
    widget = QWidget()
    box = layout()
    widget.setLayout(box)
    return widget, box


def button(label, action, shortcut=None):
    b = QPushButton(label)
    b.clicked.connect(lambda: action())
    if shortcut:
        b.setShortcut(shortcut)
        b.setToolTip(shortcut)
    return b


def combo(items):
    box = QComboBox()
    box.addItems(items)
    return box


def viewer():
    text = QPlainTextEdit()
    text.setReadOnly(True)
    text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    return text


def confirm(parent, title, text, action):
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    box = QVBoxLayout(dlg)
    content = viewer()
    content.setPlainText(text)
    box.addWidget(content)
    controls = QDialogButtonBox(QDialogButtonBox.Cancel)
    controls.addButton(action, QDialogButtonBox.AcceptRole)
    controls.accepted.connect(dlg.accept)
    controls.rejected.connect(dlg.reject)
    box.addWidget(controls)
    dlg.resize(min(900, parent.width()), min(640, parent.height()))
    return dlg.exec() == QDialog.Accepted


def display(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def leaves(schema: dict, prefix=""):
    for key, rule in schema.items():
        if key == "version":
            continue
        path = prefix + key
        if isinstance(rule, dict):
            yield from leaves(rule, path + ".")
        else:
            yield path, rule


def lookup(obj, path):
    for part in path.split("."):
        obj = obj[part]
    return obj


class Grid(QTableWidget):
    def __init__(self, headers, widths):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.setEditTriggers(self.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(self.SelectionBehavior.SelectRows)
        self.setSelectionMode(self.SelectionMode.ExtendedSelection)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(31)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionsMovable(True)
        self.setHorizontalScrollMode(self.ScrollMode.ScrollPerPixel)
        for i, width in enumerate(widths):
            self.setColumnWidth(i, width)
        self.sortItems(0)
        self.setSortingEnabled(True)

    def selected(self):
        return [index.data() for index in self.selectionModel().selectedRows()]

    def fill(self, rows):
        selected = set(self.selected())
        self.setSortingEnabled(False)
        self.setRowCount(0)
        for i, values in enumerate(rows):
            self.insertRow(i)
            for j, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                self.setItem(i, j, cell)
                if values[0] in selected:
                    cell.setSelected(True)
        self.setSortingEnabled(True)


class StorageForm(QWidget):
    def __init__(self, rule, value):
        super().__init__()
        self.rule = rule
        form = QFormLayout(self)
        letters = [c for c in string.ascii_uppercase if c != "C"]
        if rule == "drives":
            self.mappings = {}
            for ref, kind in SCHEMA["site"].items():
                if kind == "unc":
                    picker = combo(["Unmapped"] + letters)
                    for letter, key in value.items():
                        if key == ref:
                            picker.setCurrentText(letter)
                    form.addRow(ref, picker)
                    self.mappings[ref] = picker
        else:
            self.managed = QCheckBox("Manage existing storage")
            self.managed.setChecked(value is not None)
            form.addRow(self.managed)
            self.letter = combo(letters)
            self.label = QLineEdit()
            self.folders = QPlainTextEdit()
            if value:
                self.letter.setCurrentText(value["letter"])
                self.label.setText(value["label"])
                self.folders.setPlainText("\n".join(value["folders"]))
            for label, control in (("Letter", self.letter), ("Volume label", self.label),
                                   ("Folders\nOne per line", self.folders)):
                form.addRow(label, control)
                self.managed.toggled.connect(control.setEnabled)
                control.setEnabled(self.managed.isChecked())

    def result(self):
        if self.rule == "drives":
            result = {}
            for ref, picker in self.mappings.items():
                letter = picker.currentText()
                if picker.currentIndex():
                    if letter in result:
                        raise ValueError(f"Drive {letter} is assigned twice.")
                    result[letter] = ref
            return result
        if self.managed.isChecked():
            return dict(letter=self.letter.currentText(), label=self.label.text(),
                        folders=self.folders.toPlainText().splitlines(), format=False)
        return None


class ValueDialog(QDialog):
    def __init__(self, parent, path, rule, value):
        super().__init__(parent)
        self.setWindowTitle(path)
        self.rule = rule
        self.resize(530, 180)
        box = QVBoxLayout(self)
        desc = QLabel(hint(path))
        desc.setWordWrap(True)
        box.addWidget(desc)
        self.inputs = []
        if rule in ("bool", "true", "false"):
            control = QCheckBox("Enabled")
            control.setChecked(value)
            control.setEnabled(rule == "bool")
        elif "|" in rule or rule.startswith("="):
            control = combo(rule.lstrip("=").split("|"))
            control.setCurrentText(value)
        elif rule == "hours" or ".." in rule:
            low, high = (0, 23) if rule == "hours" else map(int, rule.split(".."))
            for val in (value if rule == "hours" else [value]):
                control = QSpinBox()
                control.setRange(low, high)
                control.setValue(val)
                box.addWidget(control)
                self.inputs.append(control)
        elif rule in ("volume", "drives"):
            control = StorageForm(rule, value)
            self.resize(530, 420 if rule == "volume" else 255)
        elif rule in ("list", "sandbox", "empty"):
            self.resize(530, 390)
            box.addWidget(QLabel("One item per line"))
            control = QPlainTextEdit("\n".join(value))
            control.setReadOnly(rule == "empty")
        else:
            control = QLineEdit(value)
            control.setPlaceholderText("C:\\Folder" if rule == "path" else rule)
        self.control = control
        if not self.inputs:
            box.addWidget(control)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def submit(self):
        c = self.control
        try:
            if isinstance(c, StorageForm):
                self.value = c.result()
            elif isinstance(c, QPlainTextEdit):
                self.value = [x.strip() for x in c.toPlainText().splitlines() if x.strip()]
            elif self.inputs:
                numbers = [s.value() for s in self.inputs]
                self.value = numbers if self.rule == "hours" else numbers[0]
            elif isinstance(c, QComboBox):
                self.value = c.currentText()
            elif isinstance(c, QCheckBox):
                self.value = c.isChecked()
            else:
                self.value = c.text()
            self.accept()
        except ValueError as error:
            QMessageBox.warning(self, "Check the setting", str(error))


class Applications(QWidget):
    def __init__(self, edit):
        super().__init__()
        self.edit = edit
        self.rows = {}
        box = layout()
        self.setLayout(box)
        bar = layout(True)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search inventory   Ctrl+F")
        self.filter = combo(["All applications", "Selected", "Excluded", "Startup", "Modified",
                             "Conflicts", "Missing information", "Overlaps"])
        self.count = QLabel()
        for w in (self.query, self.filter, self.count):
            bar.addWidget(w)
        box.addLayout(bar)
        self.grid = Grid(["Application", "Install", "Selected", "Startup", "At login", "Validation",
                          "Method", "Package ID", "Update", "Source", "Description", "Overlap"],
                         [190, 82, 84, 108, 82, 157, 87, 120, 115, 150, 210, 155])
        box.addWidget(self.grid)
        self.note = QLabel()
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        bar = layout(True)
        self.field = combo(["Install", "Startup"])
        self.choice = combo(["Inherit", "Yes", "No"])
        self.apply = button("Set selected", self.change)
        for w in (QLabel("Bulk edit"), self.field, self.choice, self.apply):
            bar.addWidget(w)
        bar.addStretch()
        self.reset = button("Reset startup", lambda: edit(self.grid.selected(), "Startup", "Inherit"))
        bar.addWidget(self.reset)
        box.addLayout(bar)
        self.query.textChanged.connect(self.refresh)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.grid.itemSelectionChanged.connect(self.selection)
        self.field.currentIndexChanged.connect(self.selection)
        self.grid.cellDoubleClicked.connect(self.quick)

    def quick(self, row, col):
        self.field.setCurrentIndex(int(col in (3, 4)))
        if self.apply.isEnabled():
            self.choice.setFocus()
            self.choice.showPopup()

    def selection(self):
        items = [self.rows[k] for k in self.grid.selected() if k in self.rows]
        startup = self.field.currentIndex() == 1
        allowed = all(a["selected"] and a["supported"] for a in items)
        self.choice.setEnabled(not startup or allowed)
        self.apply.setEnabled(bool(items) and (not startup or allowed))
        self.reset.setEnabled(any(a["startup"] != "Inherit" for a in items))
        note = "Select rows to edit. Exclusion never removes software. Login is independent of services."
        if items:
            a = items[0]
            note = (f"{len(items)} selected   •   {a['description'] or a['id']}   •   "
                    f"Shared defaults   Install {a['core']}   /   Login {a['defaultLogin']}")
            if not allowed:
                note += "   •   Startup unavailable for unsupported or unselected apps."
        self.note.setText(note)

    def change(self):
        self.edit(self.grid.selected(), self.field.currentText(), self.choice.currentText())

    def refresh(self):
        result = []
        for a in self.rows.values():
            modified = a["install"] != "Inherit" or a["startup"] != "Inherit"
            missing = a["missingPackage"] or not a["update"] or not a["description"]
            flags = (True, a["selected"], a["install"] == "No", a["login"], modified,
                     a["issues"], missing, a["overlap"])
            status = "; ".join(a["issues"]) or ("Missing ID" if a["missingPackage"] else
                     "Update unknown" if not a["update"] else "OK")
            values = [a["id"], a["install"], "Yes" if a["selected"] else "No",
                      a["startup"] if a["supported"] else "Unsupported",
                      ("Yes" if a["login"] else "No") if a["selected"] and a["supported"] else "—",
                      status, a["method"], a["package"] or "—", a["update"] or "Unverified",
                      "Profile + shared" if modified else "Shared", a["description"] or "—", a["overlap"]]
            if flags[self.filter.currentIndex()] and self.query.text().casefold() in " ".join(values).casefold():
                result.append(values)
        self.grid.fill(result)
        self.count.setText(f"{len(result)} / {len(self.rows)}")
        self.selection()

    def load(self, plan):
        self.rows = {}
        for a in plan.get("applications", []):
            group = a["function"]
            overlap = group if group and a["selected"] and any(
                s.startswith(group + " - ") for s in plan["overlaps"]) else ""
            self.rows[a["id"]] = dict(a, overlap=overlap)
        self.refresh()
