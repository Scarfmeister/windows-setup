"""Page IDs route both the tree and offline search. No configuration values are indexed."""
from PySide6.QtCore import Qt, Signal, QEvent, QPoint, QTimer
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import QApplication, QTreeWidget, QTreeWidgetItem, QLineEdit, QListWidget, QListWidgetItem

from .help import PAGES, SETTINGS, details, entry, group_for


class Navigation(QTreeWidget):
    changed = Signal(str)

    def __init__(self, window):
        super().__init__()
        self.setHeaderHidden(True)
        self.setAccessibleName("Pages")
        self.setIndentation(14)
        self.setFixedWidth(226)
        self.setUniformRowHeights(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setExpandsOnDoubleClick(False)
        self.groups, self.pages = {}, {}
        self.active = None
        self.back, self.forward = [], []
        for key, meta in PAGES.items():
            group = meta["category"]
            if group not in self.groups:
                header = self.groups[group] = QTreeWidgetItem(self, [group])
                font = header.font(0)
                font.setBold(True)
                header.setFont(0, font)
                header.setExpanded(True)
                header.setFlags(Qt.ItemIsEnabled)
            item = self.pages[key] = QTreeWidgetItem(self.groups[group], [meta["title"]])
            item.setData(0, Qt.UserRole, key)
            hint = details("pages", key)
            if "shortcut" in meta:
                keyseq = f"Alt+{meta['shortcut']}"
                hint += "\n" + keyseq
                QShortcut(QKeySequence(keyseq), window, activated=lambda k=key: self.open(k))
            item.setToolTip(0, hint)
        self.currentItemChanged.connect(self.selected_page)
        self.itemClicked.connect(self.toggle_header)
        for seq, undo, redo in (("Alt+Left", self.back, self.forward), ("Alt+Right", self.forward, self.back)):
            QShortcut(QKeySequence(seq), window, activated=lambda a=undo, b=redo: self.travel(a, b))

    def toggle_header(self, item, column):
        if not item.parent():
            item.setExpanded(not item.isExpanded())

    def selected_page(self, item, old):
        if item and item.parent():
            self.open(item.data(0, Qt.UserRole))

    def open(self, key, record=True):
        item = self.pages[key]
        item.parent().setExpanded(True)
        if self.active != key:
            if record and self.active:
                self.back.append(self.active)
                self.forward.clear()
            self.active = key
            self.setCurrentItem(item)
            self.changed.emit(key)
        self.scrollToItem(item)

    def travel(self, undo, redo):
        if undo:
            redo.append(self.active)
            self.open(undo.pop(), False)


def search_index(apps):
    def index(page, key, title, section, description):
        meta = PAGES[page]
        context = "  /  ".join(dict.fromkeys([meta["category"], meta["title"], section]))
        label = f"{title}    ·    {context}" + (f"    ·    {key}" if key and key != title else "")
        return (page, key, label, title.casefold(), key.casefold(), (label + " " + description).casefold())

    for page, meta in PAGES.items():
        yield index(page, "", meta["title"], meta["title"], details("pages", page))
    for key, meta in SETTINGS.items():
        group = group_for(key)
        yield index(meta["page"], key, entry(group, key).get("title", key), meta["section"], details(group, key))
    for key, app in apps.items():
        yield index("applications", key, app.get("displayName", key), app.get("category", "Other"),
                    (app.get("description") or "") + " " + details("applications", key))


class Finder(QLineEdit):
    chosen = Signal(str, str)

    def __init__(self, body):
        super().__init__(body)
        self.setPlaceholderText("Find settings or apps, e.g. Firefox    Ctrl+K")
        self.setAccessibleName("Global search")
        self.setClearButtonEnabled(True)
        self.setMaximumWidth(580)
        self.index = []
        self.results = QListWidget(body)
        self.results.setAccessibleName("Search results")
        self.results.hide()
        self.previous_focus = None
        self.textChanged.connect(self.match)
        self.results.itemClicked.connect(self.choose)
        self.results.installEventFilter(self)
        self.installEventFilter(self)

    def start(self):
        if not self.hasFocus():
            self.previous_focus = QApplication.focusWidget()
        self.setFocus()
        self.selectAll()
        self.match(self.text())

    def match(self, text):
        needle = text.strip().casefold()
        self.results.clear()
        if not needle:
            self.results.hide()
            return
        words = needle.split()
        hits = []
        for page, key, label, title, path, full in self.index:
            if all(word in full for word in words):
                score = 0 if needle in (title, path) else 1 if title.startswith(needle) else 2 if needle in path else 3
                hits.append((score, label, page, key))
        for _, label, page, key in sorted(hits):
            item = QListWidgetItem(label, self.results)
            item.setToolTip(label)
            item.setData(Qt.UserRole, (page, key))
        if hits:
            self.results.setCurrentRow(0)
        else:
            QListWidgetItem("No matching settings or applications", self.results)
        point = self.mapTo(self.parentWidget(), QPoint(0, self.height() + 3))
        width = min(850, self.parentWidget().width() - 24)
        self.results.setGeometry(min(point.x(), self.parentWidget().width() - width - 12),
                                 point.y(), width, min(350, 40 * self.results.count() + 5))
        self.results.show()
        self.results.raise_()

    def choose(self, item):
        if item and item.data(Qt.UserRole):
            page, key = item.data(Qt.UserRole)
            self.clear()
            self.chosen.emit(page, key)

    def hide_if_outside(self):
        if not self.hasFocus() and not self.results.hasFocus():
            self.clear()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.FocusOut:
            QTimer.singleShot(0, self.hide_if_outside)
        if event.type() == QEvent.KeyPress and self.results.isVisible():
            key = event.key()
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self.choose(self.results.currentItem())
                return True
            if key == Qt.Key_Escape:
                self.clear()
                if self.previous_focus and self.previous_focus.isVisible():
                    self.previous_focus.setFocus()
                return True
            if key in (Qt.Key_Down, Qt.Key_Up):
                row = self.results.currentRow() + (1 if key == Qt.Key_Down else -1)
                self.results.setCurrentRow(max(0, min(self.results.count()-1, row)))
                return True
        return super().eventFilter(obj, event)
