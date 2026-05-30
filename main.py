
from __future__ import annotations

import sys

from PyQt6.QtCore import Qt, QCoreApplication

QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

try:
    from PyQt6 import QtWebEngineWidgets 
except Exception:
    pass

from PyQt6.QtWidgets import QApplication 

from src.ui import MainWindow 

def main() -> int:
    """Запускает приложение и возвращает код выхода."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
