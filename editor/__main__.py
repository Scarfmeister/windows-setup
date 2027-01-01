import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from .model import ROOT

app = QApplication(sys.argv)
app.setStyle("Fusion")
try:
    from .window import Window
    window = Window(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
except Exception as error:
    message = QMessageBox()
    message.setWindowTitle("Cannot open editor or settings catalog")
    message.setTextFormat(Qt.PlainText)
    message.setText(str(error))
    message.exec()
    sys.exit(1)
window.show()
sys.exit(app.exec())
