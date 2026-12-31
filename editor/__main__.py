import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox

from .model import ROOT
from .window import Window

app = QApplication(sys.argv)
app.setStyle("Fusion")
try:
    window = Window(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
except Exception as error:
    QMessageBox.critical(None, "Cannot open setup folder", str(error))
    sys.exit(1)
window.show()
sys.exit(app.exec())
