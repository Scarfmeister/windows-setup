"""Build a complete synthetic checkout and exercise the real planner and Qt editor."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from statistics import median

ROOT = Path(__file__).resolve().parents[1]


def fixture(root):
    for folder in ("editor", "planner", "resources", "config", "profiles", "sandbox"):
        shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "Plan.ps1", root)
    files = [root / k for k in ("planner/schema.json", "planner/catalog.json", "config/windows.json",
                                "resources/help/en-US/windows.json")]
    schema, book, windows, help_text = objects = [json.loads(p.read_text(encoding="utf8")) for p in files]
    for number in range(500):
        field = f"example{number:03}"
        key = "windows." + field
        schema["windows"][field] = "bool"
        windows[field] = False
        book["settings"][key] = dict(page="windows", section="Example", order=1000 + number,
                                     support="Supported", editions=["Lab"], minBuild=2)
        help_text[key] = dict(title=f"Example option {number}", short="Synthetic test preference.",
                              tooltip="Use the test preference to measure catalog performance.")
    for path, data in zip(files, objects):
        path.write_text(json.dumps(data, indent=2), encoding="utf8")


def run():
    start = time.perf_counter()
    sys.path.insert(0, str(Path.cwd()))
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtCore import Qt
    from editor.window import Window
    from editor.model import ROOT as checkout, setting, plan
    from editor.help import coverage
    from editor.workspace import resolve
    assert checkout == Path.cwd() and not coverage()["issues"]
    app = QApplication([])
    app.setStyle("Fusion")
    window = Window(checkout)
    errors = []
    window.error = errors.append
    window.show()

    def wait():
        limit = time.monotonic() + 40
        while window.job:
            app.processEvents()
            time.sleep(.005)
            assert time.monotonic() < limit
        app.processEvents()
        assert not errors and not window.current["errors"], (errors, window.current["errors"])

    def measure(name, fn, count=1):
        values = []
        for _ in range(count):
            then = time.perf_counter()
            fn()
            wait()
            values.append((time.perf_counter() - then) * 1000)
        print(name, round(median(values), 1), "ms", flush=True)

    wait()
    print(len(window.fields), "grid settings. Startup ms", round((time.perf_counter()-start)*1000), flush=True)
    path = "windows.example499"
    measure("navigate roundtrip", lambda: (window.nav.open("updates"), window.nav.open("windows")), 3)
    assert window.grid.rowCount() > 500
    measure("global search", lambda: (window.finder.clear(), window.finder.setText(path)), 10)
    window.finder.choose(window.finder.results.currentItem())
    assert window.grid.selected() == [path]
    measure("filter + clear", lambda: (window.query.setText("example49"), window.query.clear()), 5)
    window.locate("windows", path)
    cell = window.grid.item(window.grid.currentRow(), 1)
    assert cell.checkState() == Qt.PartiallyChecked
    cell.setCheckState(Qt.Checked)
    wait()
    assert window.current["settings"]["windows"]["example499"] is True
    assert path in window.views["Planning notes"].toPlainText()
    measure("repeated edit", lambda: window.change(setting, path, not window.doc.data["settings"]["windows"]["example499"]), 3)
    measure("profile switch", lambda: window.use(window.ws.get("TheDeskScarf")))
    measure("validate and resolve cold", lambda: plan(checkout, "TheDeskScarf"), 2)
    request = window.ws.request(window.doc)
    results = resolve(checkout, [dict(request, target=dict(edition=edition, build=3)) for edition in ("Lab", "Other")])
    assert [r["assessment"][path]["compatibility"] for r in results] == ["Supported", "Unsupported"]
    window.discard = lambda: True
    window.close()
    app.processEvents()
    if sys.platform == "win32":
        import ctypes
        # Peak working set of this test process only. No host or hardware inventory.
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak", ctypes.c_size_t),
                        ("other", ctypes.c_size_t * 7)]
        counters = Counters()
        ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),
                                                   ctypes.byref(counters), ctypes.sizeof(counters)):
            print("Peak editor MiB", round(counters.peak / 2**20, 1))


if __name__ == "__main__":
    if "--child" in sys.argv:
        run()
    else:
        with TemporaryDirectory() as tmp:
            fixture(Path(tmp))
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--child"], cwd=tmp, check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
