"""Entry point for the Sekiro Save Manager & Binary Save Analyzer."""

from __future__ import annotations

import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication

from sekiro_manager import APP_NAME, APP_ORG
from sekiro_manager.ui import MainWindow, SEKIRO_QSS, create_app_icon


def main() -> int:
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ORG)
    app.setWindowIcon(create_app_icon(64))
    app.setStyleSheet(SEKIRO_QSS)

    window = MainWindow(app=app)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
