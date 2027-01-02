"""Inventory controls. Only an explicit search starts a WinGet process."""
import os
import re
import shutil
import unicodedata

from PySide6.QtCore import QProcess, QSignalBlocker, QTimer, Qt
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton, QVBoxLayout, QWidget

from .views import layout, show_example


def new_id(name, apps):
    clean = unicodedata.normalize("NFKC", name)
    base = "".join(c for c in clean if ord(c) <= 65535 and (c.isalnum() or c in "+#-_."))
    base = base.lstrip("+#-_.")[:96]
    used = {key.casefold() for key in apps}
    candidate = base
    number = 1
    while candidate.casefold() in used:
        number += 1
        suffix = f"-{number}"
        candidate = base[:96-len(suffix)] + suffix
    return candidate


def package_ids(output):
    """Read the ID column of the WinGet results table. Ignore truncated rows."""
    lines = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", output).splitlines()
    ids = {}
    for index, line in enumerate(lines):
        if index and re.fullmatch(r"-{5,}", line.strip()):
            header = re.search(r"\bId\s+", lines[index-1], re.I)
            if not header:
                continue
            for row in lines[index+1:]:
                # WinGet pads columns by console width. Do not guess ambiguous IDs.
                width = 0
                start = 0
                while start < len(row) and width < header.start():
                    width += 2 if unicodedata.east_asian_width(row[start]) in "WF" else 1
                    start += 1
                if width != header.start() or start < 1 or len(row) <= start or not row[start-1].isspace():
                    continue
                value = row[start:].split(" ", 1)[0]
                if re.fullmatch(r"[\w+-]+(?:\.[\w+-]+)+", value, re.ASCII):
                    ids.setdefault(value.casefold(), value)
            break
    return list(ids.values())


class PackagePicker(QWidget):
    def __init__(self, name, identifier, initial):
        super().__init__()
        self.name, self.identifier = name, identifier
        self.field = QComboBox()
        self.field.setEditable(True)
        self.field.setInsertPolicy(QComboBox.NoInsert)
        self.field.setCompleter(None)
        self.field.setEditText(initial)
        show_example(self.field.lineEdit(), "app.package")
        self.find = QPushButton("Find packages")
        self.find.setAutoDefault(False)
        self.find.setToolTip("Search the WinGet community source by display name and internal ID. No software is installed.")
        self.note = QLabel()
        self.note.setWordWrap(True)
        box = layout()
        self.setLayout(box)
        row = layout(True)
        row.addWidget(self.field, 1)
        row.addWidget(self.find)
        box.addLayout(row)
        box.addWidget(self.note)
        self.process = None
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.timeout)
        self.find.clicked.connect(self.search)
        self.name.textChanged.connect(self.reset)
        self.reset()

    def reset(self):
        self.cancel()
        self.replace([])
        self.note.setText("Select a result or enter the exact WinGet ID." if self.isEnabled()
                          else "Package ID applies only to WinGet.")
        self.find.setEnabled(bool(self.name.text().strip()))

    def replace(self, ids):
        text = self.field.currentText()
        with QSignalBlocker(self.field):
            self.field.clear()
            self.field.addItems(ids)
            self.field.setCurrentIndex(-1)
            self.field.setEditText(text)

    def cancel(self):
        self.timer.stop()
        proc, self.process = self.process, None
        if proc is not None:
            proc.kill()
            proc.deleteLater()

    def timeout(self):
        self.cancel()
        self.find.setEnabled(True)
        self.note.setText("Search timed out. Retry or enter the package ID manually.")

    def search(self):
        self.cancel()
        search_path = os.pathsep.join(p for p in os.get_exec_path() if os.path.isabs(p))
        self.exe = shutil.which("winget.exe", path=search_path)
        if not self.exe:
            self.note.setText("WinGet is unavailable. Enter the package ID manually.")
            return
        self.queries = list(dict.fromkeys([self.name.text().strip(), self.identifier()]))
        self.queries = [q for q in self.queries if q and not q.startswith("-")]
        self.find.setEnabled(False)
        self.note.setText("Searching WinGet…")
        self.results = {}
        self.next_query()

    def next_query(self):
        if not self.queries:
            self.find.setEnabled(True)
            self.replace(list(self.results.values()))
            if self.results:
                self.note.setText(f"{len(self.results)} matches. Select an ID or type your own.")
                if self.isVisible():
                    self.field.showPopup()
            else:
                self.note.setText("No usable results. Check WinGet and the name, or enter an ID manually.")
            return
        proc = QProcess(self)
        self.process = proc
        proc.finished.connect(lambda code, status: self.complete(proc, code))
        proc.errorOccurred.connect(lambda error: self.complete(proc, -1))
        self.timer.start(15000)
        proc.start(self.exe, ["search", "--query", self.queries.pop(0), "--source", "winget",
                              "--count", "30", "--disable-interactivity"])

    def complete(self, proc, code):
        if proc is not self.process:
            return
        self.process = None
        self.timer.stop()
        if code == 0:
            for item in package_ids(bytes(proc.readAllStandardOutput()).decode("utf-8", "replace")):
                self.results.setdefault(item.casefold(), item)
        proc.deleteLater()
        self.next_query()


class Dependencies(QWidget):
    def __init__(self, apps, own, selected):
        super().__init__()
        self.apps, self.own = apps, own
        self.selected = list(selected)
        self.picker = QComboBox()
        self.picker.setAccessibleName("Add required application")
        self.picker.setToolTip("Choose an existing app. This records a requirement without selecting the app for installation.")
        self.picker.activated.connect(self.add)
        box = layout()
        self.setLayout(box)
        box.addWidget(self.picker)
        self.rows = QVBoxLayout()
        box.addLayout(self.rows)
        self.refresh()

    def label(self, key):
        name = self.apps.get(key, {}).get("displayName", key)
        return name if name == key else f"{name} ({key})"

    def refresh(self):
        self.picker.clear()
        self.picker.addItem("Add a requirement…")
        for key in sorted(self.apps, key=lambda k: self.label(k).casefold()):
            if key != self.own and key not in self.selected:
                self.picker.addItem(self.label(key), key)
        while self.rows.count():
            old = self.rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for key in self.selected:
            row = QWidget()
            line = layout(True)
            row.setLayout(line)
            label = QLabel(self.label(key))
            label.setTextFormat(Qt.PlainText)
            line.addWidget(label, 1)
            remove = QPushButton("Remove")
            remove.setAutoDefault(False)
            remove.setAccessibleName("Remove requirement " + self.label(key))
            remove.clicked.connect(lambda checked=False, k=key: self.remove(k))
            line.addWidget(remove)
            self.rows.addWidget(row)

    def add(self, index):
        key = self.picker.itemData(index)
        if key and key != self.own and key not in self.selected:
            self.selected.append(key)
            self.refresh()

    def remove(self, key):
        self.selected.remove(key)
        self.refresh()
