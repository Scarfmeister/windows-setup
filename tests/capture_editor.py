"""Windows screenshot smoke test with a temporary, entirely synthetic workspace."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from editor.model import ROOT, new_profile, read, setting
from editor.window import Window
from editor.pages import InventoryDialog, impact_dialog

OUT = ROOT / "build" / "milestone-1d"
OUT.mkdir(parents=True, exist_ok=True)
app = QApplication([])
app.setStyle("Fusion")
print("Qt platform", app.platformName())


def wait():
    limit = time.monotonic() + 40
    while window.job:
        app.processEvents()
        time.sleep(.01)
        assert time.monotonic() < limit
    app.processEvents()
    assert not errors, errors


def capture(widget, name):
    wait()
    capture = widget.grab()
    capture.save(str(OUT / f"{name}.png"))
    capture.scaledToWidth(min(1080, widget.width()), Qt.SmoothTransformation).save(str(OUT / f"{name}-preview.png"))
    print(name, widget.width(), widget.height(), widget.devicePixelRatioF())


with TemporaryDirectory() as temp:
    root = Path(temp).resolve() / "Demo workspace"
    for folder in ("config", "sandbox"):
        shutil.copytree(ROOT / folder, root / folder)
    (root / "profiles").mkdir()
    for name in ("Studio", "Workstation", "Notebook"):
        data = new_profile(name)
        if name == "Studio":
            data["add"] = ["OBS Studio"]
            data["loginOverrides"] = {"Discord": True}
        if name == "Workstation":
            data.update(hostShare=True, storage=dict(letter="S", label="Demo", folders=["Shared"], format=False))
            setting(data, "windows.longPaths", True)
        (root / f"profiles/{name}.json").write_text(json.dumps(data, indent=2))
    path = root / "config/network.json"
    network = read(path)
    network["share"]["owner"] = "Workstation"
    path.write_text(json.dumps(network, indent=2))
    errors = []
    window = Window(root)
    window.error = errors.append
    window.setAttribute(Qt.WA_ShowWithoutActivating)
    window.resize(1280, 800)
    window.show()
    wait()
    window.selector.setCurrentText("Studio")
    window.switch()
    wait()
    if window.dark:
        window.toggle()
    window.setMinimumSize(1920, 1080)
    window.resize(1920, 1080)
    capture(window, "applications")
    window.setMinimumSize(780, 510)
    window.resize(1366, 768)
    window.nav.open("windows")
    window.locate("windows", "windows.longPaths")
    window.toggle()
    capture(window, "windows")
    window.finder.start()
    window.finder.setText("backup")
    capture(window, "search")
    window.finder.clear()
    window.setMinimumSize(3440, 1440)
    window.resize(3440, 1440)
    window.locate("updates", "maintenance.updates.activeHoursLocal")
    capture(window, "ultrawide")
    window.setMinimumSize(780, 510)
    window.resize(1366, 768)
    window.nav.open("private")
    window.private.scope.setCurrentIndex(1)
    window.private.load()
    window.private.inputs["backupCredential"][0].setCurrentIndex(2)
    capture(window, "private")
    window.nav.open("readiness")
    capture(window, "readiness")
    window.nav.open("applications")
    window.selector.setCurrentText("Default")
    window.switch()
    wait()
    window.apps.group.setChecked(True)
    window.toggle()
    capture(window, "default")
    dialog = InventoryDialog(window, "Discord")
    dialog.setAttribute(Qt.WA_ShowWithoutActivating)
    dialog.show()
    capture(dialog, "inventory")
    dialog.reject()
    window.change(setting, "windows.longPaths", False)
    wait()
    review = window.ws.prepare("default")
    assert not review.errors
    def snapshot():
        dlg = app.activeModalWidget()
        if dlg:
            capture(dlg, "impact")
            dlg.reject()
    QTimer.singleShot(200, snapshot)
    QTimer.singleShot(2500, lambda: app.activeModalWidget() and app.activeModalWidget().reject())
    impact_dialog(window, review, preview=True)
    window.setMinimumSize(1920, 1080)
    window.resize(1920, 1080)
    window.nav.open("review")
    window.tabs.setCurrentWidget(window.views["Planning notes"])
    capture(window, "planning")
    window.setMinimumSize(780, 510)
    window.resize(940, 620)
    window.nav.open("maintenance")
    capture(window, "laptop")
    window.discard = lambda: True
    window.close()
    app.processEvents()
