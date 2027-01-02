"""Dense Qt tables and schema-driven value controls."""
import json
import string
from PySide6.QtCore import Qt, Signal, QTimer, QItemSelectionModel
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QTableWidget,
    QStyledItemDelegate, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .model import ROOT, read

SCHEMA = read(ROOT / "planner/schema.json")
from .help import hint, entry, details, example


def show_example(control, key):
    """Keep the example available after typing without editing the field."""
    text = example(key)
    if text:
        control.setPlaceholderText(text)
        control.setAccessibleDescription(text)
        control.setToolTip("\n".join(filter(None, (control.toolTip(), text))))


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
    tip = entry("interface", label.rstrip("…")).get("tooltip", "")
    b.setToolTip("  ".join(filter(None, [tip, shortcut])))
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


def lookup(obj, path):
    for part in path.split("."):
        obj = obj[part]
    return obj



class SettingTitle(QStyledItemDelegate):
    """Keep compact titles intact while exposing descriptions in expanded rows."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        grid = self.parent()
        if not grid.isColumnHidden(6) or (grid.density == "Compact" and index.data(Qt.UserRole) not in grid.expanded):
            option.text = index.data().splitlines()[0]


class Grid(QTableWidget):
    """Native item checks keep even large inventories free of per-cell widgets."""
    changed = Signal(str, int, object)

    def __init__(self, headers, widths):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.setEditTriggers(self.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(self.SelectionBehavior.SelectRows)
        self.setSelectionMode(self.SelectionMode.ExtendedSelection)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(True)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(32)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionsMovable(True)
        self.setHorizontalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.density = "Compact"
        self.expanded = set()
        self.collapsed = set()
        self.groups = {}
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.heights)
        for i, width in enumerate(widths):
            self.setColumnWidth(i, width)
        self.sortItems(0)
        self.setSortingEnabled(True)
        self.horizontalHeader().sectionResized.connect(lambda: self.timer.start(120))
        self.horizontalHeader().sortIndicatorChanged.connect(lambda: self.timer.start(0))
        self.itemChanged.connect(self.check_changed)
        self.cellClicked.connect(self.group_click)
        self.setToolTip("Space changes a checkbox. Ctrl+Space expands a row. Enter opens a section.")

    def key(self, row):
        item = self.item(row, 0)
        return item.data(Qt.UserRole) if item else None

    def selected(self):
        return [self.key(i.row()) for i in self.selectionModel().selectedRows() if self.key(i.row())]

    def reveal(self, key, focus=True):
        for row in range(self.rowCount()):
            if self.key(row) == key:
                self.setCurrentCell(row, 0)
                self.selectRow(row)
                self.scrollToItem(self.item(row, 0), self.ScrollHint.EnsureVisible)
                if focus:
                    self.setFocus()
                return

    def fill(self, rows, *, keys=None, checks=None, sections=None, tips=None):
        selected = set(self.selected())
        current, col = self.key(self.currentRow()), self.currentColumn()
        v, h = self.verticalScrollBar().value(), self.horizontalScrollBar().value()
        self.setUpdatesEnabled(False)
        self.blockSignals(True)
        self.setSortingEnabled(False)
        self.clearSpans()
        self.setRowCount(0)
        self.groups.clear()
        previous = None
        self.setRowCount(len(rows) + (len(set(sections)) if sections else 0))
        i = 0
        for index, values in enumerate(rows):
            if sections and sections[index] != previous:
                previous = sections[index]
                self.groups[i] = previous
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                self.setItem(i, 0, item)
                self.setSpan(i, 0, 1, len(values))
                i += 1
            key = keys[index] if keys else values[0]
            for j, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip((tips or {}).get((key, j), str(value)))
                cell.setData(Qt.UserRole, key)
                if (key, j) in (checks or {}):
                    state, tri, enabled = checks[key, j]
                    flags = cell.flags() | Qt.ItemIsUserCheckable
                    if tri:
                        flags |= Qt.ItemIsUserTristate
                    if not enabled:
                        flags &= ~Qt.ItemIsUserCheckable
                    cell.setFlags(flags)
                    cell.setCheckState(Qt.PartiallyChecked if state is None else
                                       Qt.Checked if state else Qt.Unchecked)
                    label = f"{values[0]} {self.horizontalHeaderItem(j).text()} {value}"
                    cell.setData(Qt.AccessibleTextRole, label)
                    cell.setToolTip(label + "\nSpace or click to change." if enabled else label + "\nUnavailable")
                self.setItem(i, j, cell)
            i += 1
        self.setSortingEnabled(not sections)
        for i in range(self.rowCount()):
            key = self.key(i)
            if current and key == current:
                self.setCurrentCell(i, max(0, col), QItemSelectionModel.NoUpdate)
            if key in selected:
                for j in range(self.columnCount()):
                    self.item(i, j).setSelected(True)
        self.heights()
        self.verticalScrollBar().setValue(v)
        self.horizontalScrollBar().setValue(h)
        self.blockSignals(False)
        self.setUpdatesEnabled(True)

    def check_changed(self, item):
        if item.data(Qt.CheckStateRole) is not None and item.flags() & Qt.ItemIsUserCheckable:
            state = item.checkState()
            self.changed.emit(item.data(Qt.UserRole), item.column(),
                              None if state == Qt.PartiallyChecked else state == Qt.Checked)

    def group_click(self, row, col):
        if row in self.groups:
            self.collapsed.symmetric_difference_update([self.groups[row]])
            self.heights()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and event.modifiers() & Qt.ControlModifier:
            self.toggle_row()
        elif self.currentRow() in self.groups and event.key() in (Qt.Key_Return, Qt.Key_Space):
            self.group_click(self.currentRow(), 0)
        else:
            super().keyPressEvent(event)

    def toggle_row(self):
        key = self.key(self.currentRow())
        if key:
            self.expanded.symmetric_difference_update([key])
            self.height_for(self.currentRow())

    def height_for(self, i):
        full = (self.density == "Expanded") != (self.key(i) in self.expanded)
        value = 32
        if full or self.density == "Comfortable":
            value = max(value, self.sizeHintForRow(i) + 4)
            if not full:
                value = min(65, value)
        if self.rowHeight(i) != value:
            self.setRowHeight(i, value)

    def heights(self):
        hidden = False
        for i in range(self.rowCount()):
            if i in self.groups:
                section = self.groups[i]
                hidden = section in self.collapsed
                self.item(i, 0).setText(("  +   " if hidden else "  −   ") + section)
                self.setRowHidden(i, False)
                self.setRowHeight(i, 32)
            else:
                self.setRowHidden(i, hidden)
                if hidden:
                    for j in range(self.columnCount()):
                        self.item(i, j).setSelected(False)
                else:
                    self.height_for(i)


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
            show_example(self.label, "volume.label")
            show_example(self.folders, "volume.folders")
            if value:
                self.letter.setCurrentText(value["letter"])
                self.label.setText(value["label"])
                self.folders.setPlainText("\n".join(value["folders"]))
            for label, control in (("Letter", self.letter), ("Volume label", self.label),
                                   ("Folders\nOne per line", self.folders)):
                form.addRow(label, control)
                self.managed.toggled.connect(control.setEnabled)
                control.setEnabled(self.managed.isChecked())

            self.policy = QLabel("Format volume   /   Fixed off")
            self.policy.setFocusPolicy(Qt.StrongFocus)
            self.policy.setToolTip(details("storage", "volume.format"))
            form.addRow(self.policy)

    def focus_field(self, field):
        control = self.policy if field == "format" else getattr(self, field)
        control.setToolTip(details("storage", "volume." + field))
        control.setStyleSheet("border: 2px solid #4098bd;")
        (control if control.isEnabled() else self.managed).setFocus()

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
            if rule == "bool" and not path.startswith("machine.") and not parent.shared:
                control.setTristate()
                if path not in parent.current["overrides"]:
                    control.setCheckState(Qt.PartiallyChecked)
                else:
                    control.setChecked(value)
            else:
                control.setChecked(value)
            control.setEnabled(rule == "bool")
        elif "|" in rule or rule.startswith("="):
            control = combo(rule.lstrip("=").split("|"))
            control.setCurrentText(value)
        elif rule == "hours" or ".." in rule:
            low, high = (0, 23) if rule == "hours" else map(int, rule.split(".."))
            for val in (value if rule == "hours" else [value]):
                if rule == "hours":
                    box.addWidget(QLabel("End hour" if self.inputs else "Start hour"))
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
        if isinstance(control, (QLineEdit, QPlainTextEdit)) and not control.isReadOnly():
            show_example(control, path)
        if example(path):
            sample = QLabel(example(path).replace("\n", "  ·  "))
            sample.setTextFormat(Qt.PlainText)
            sample.setWordWrap(True)
            box.addWidget(sample)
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
                self.value = None if c.checkState() == Qt.PartiallyChecked else c.isChecked()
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
        self.shared = False
        box = layout()
        self.setLayout(box)
        self.manage = layout(True)
        box.addLayout(self.manage)
        bar = layout(True)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search apps or categories, e.g. Gaming   Ctrl+F")
        self.filter = combo(["All applications", "Selected", "Excluded", "Startup", "Overrides only",
                             "Conflicts", "Missing information", "Overlaps", "Different from Default"])
        self.category = combo(["All categories"])
        self.category.setMaximumWidth(225)
        self.group = QCheckBox("Group")
        self.count = QLabel()
        for w in (self.query, self.category, self.filter, self.group, self.count):
            bar.addWidget(w)
        box.addLayout(bar)
        self.grid = Grid(["Application", "Install", "Planned", "Startup", "At login", "Default¹",
                          "Category", "Description", "Validation", "Method", "Package ID", "Update",
                          "Source", "Overlap", "Stable ID", "Website"],
                         [174, 96, 78, 96, 78, 102, 162, 260, 160, 85, 130, 110, 140, 155, 160, 200])
        self.grid.horizontalHeaderItem(1).setToolTip(details("interface", "Install"))
        self.grid.horizontalHeaderItem(3).setToolTip(details("interface", "Startup"))
        self.grid.horizontalHeaderItem(5).setToolTip("Shared install / startup")
        box.addWidget(self.grid)
        self.note = QLabel()
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        self.note.setMaximumHeight(52)
        box.addWidget(self.note)
        bar = layout(True)
        self.field = combo(["Install", "Startup"])
        self.choice = combo(["Use default", "Yes", "No"])
        self.apply = button("Set selected", self.change)
        for w in (QLabel("Bulk edit"), self.field, self.choice, self.apply):
            bar.addWidget(w)
        bar.addStretch()
        self.reset = button("Reset startup", lambda: edit(self.grid.selected(), "Startup", "Use default"))
        bar.addWidget(self.reset)
        box.addLayout(bar)
        self.query.textChanged.connect(self.refresh)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.category.currentIndexChanged.connect(self.refresh)
        self.group.toggled.connect(self.refresh)
        self.grid.itemSelectionChanged.connect(self.selection)
        self.field.currentIndexChanged.connect(self.selection)
        self.grid.changed.connect(lambda key, col, value: self.edit(
            [key], "Install" if col == 1 else "Startup",
            "Use default" if value is None else "Yes" if value else "No"))

    def selection(self):
        items = [self.rows[k] for k in self.grid.selected() if k in self.rows]
        startup = self.field.currentIndex() == 1
        allowed = all((self.shared or a["selected"]) and a["supported"] for a in items)
        self.choice.setEnabled(not startup or allowed)
        self.apply.setEnabled(bool(items) and (not startup or allowed))
        self.reset.setEnabled(not self.shared and any(a["startup"] != "Inherit" for a in items))
        note = ("Shared installation and startup choices apply to all computers using Default." if self.shared
                else "¹ Default shows install / startup. Login is independent of services.")
        if items:
            a = items[0]
            note += f"   •   {len(items)} selected   •   {(a['description'] or a['id'])[:130]}"
            if not allowed:
                note += "   •   Startup unavailable."
        self.note.setText(note)

    def change(self):
        self.edit(self.grid.selected(), self.field.currentText(), self.choice.currentText())

    def refresh(self):
        rows, keys, checks, tips, sections = [], [], {}, {}, []
        def yn(value):
            return "Yes" if value else "No"
        values = list(self.rows.values())
        if self.group.isChecked():
            values.sort(key=lambda a: (a["category"], a["displayName"]))
        for a in values:
            key = a["id"]
            if self.category.currentIndex() > 0 and a["category"] != self.category.currentText():
                continue
            modified = a["install"] != "Inherit" or a["startup"] != "Inherit"
            missing = a["missingPackage"] or not a["update"] or not a["description"]
            differs = a["selected"] != a["core"] or a["login"] != (a["core"] and a["defaultLogin"])
            flags = (True, a["selected"], a["install"] == "No", a["login"], modified,
                     a["issues"], missing, a["overlap"], differs)
            status = "; ".join(a["issues"]) or ("Missing ID" if a["missingPackage"] else
                     "Update unknown" if not a["update"] else "OK")
            def choice(field, default):
                return yn(a[default]) if self.shared else ("Default" if a[field] == "Inherit" else a[field])
            desc = a["description"] or entry("applications", key).get("short", "No description")
            row = [a["displayName"], choice("install", "core"), yn(a["selected"]),
                   choice("startup", "defaultLogin") if a["supported"] else "N/A",
                   yn(a["login"]) if a["selected"] and a["supported"] else "—",
                   f"{yn(a['core'])} / {yn(a['defaultLogin'])}", a["category"], desc, status,
                   a["method"], a["package"] or "—", a["update"] or "Unverified",
                   "Computer + Default" if modified else "Default", a["overlap"], key, a["website"] or "—"]
            if flags[self.filter.currentIndex()] and self.query.text().casefold() in " ".join(row).casefold():
                keys.append(key)
                rows.append(row)
                sections.append(a["category"])
                tips[key, 0] = details("applications", key) or desc
                tips[key, 7] = tips[key, 0] if desc == entry("applications", key).get("short") else desc
                for col in (1, 3):
                    if col == 3 and not a["supported"]:
                        continue
                    checks[key, col] = (None if row[col] == "Default" else row[col] == "Yes",
                                        not self.shared, col == 1 or self.shared or a["selected"])
        self.grid.fill(rows, keys=keys, checks=checks, tips=tips,
                       sections=sections if self.group.isChecked() else None)
        self.count.setText(f"{len(rows)} / {len(self.rows)}")
        self.selection()

    def load(self, plan, shared=False):
        if self.shared != shared:
            self.choice.clear()
            self.choice.addItems(([] if shared else ["Use default"]) + ["Yes", "No"])
        self.shared = shared
        self.reset.setVisible(not shared)
        self.rows = {}
        for a in plan.get("applications", []):
            group = a["function"]
            overlap = group if group and a["selected"] and any(
                s.startswith(group + " - ") for s in plan["overlaps"]) else ""
            self.rows[a["id"]] = dict(a, overlap=overlap)
        previous = self.category.currentText()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItems(["All categories"] + sorted({a["category"] for a in self.rows.values()}))
        self.category.setCurrentText(previous)
        self.category.blockSignals(False)
        self.refresh()
