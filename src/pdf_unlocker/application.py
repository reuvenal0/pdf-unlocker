"""Qt application startup."""

import sys

from pdf_unlocker import __version__


def main() -> int:
    """Create and run the desktop application."""
    from PySide6.QtWidgets import QApplication

    from pdf_unlocker.ui.main_window import MainWindow

    application = QApplication.instance()
    if application is None:
        application = QApplication(sys.argv)

    application.setOrganizationName("PDF Unlocker")
    application.setApplicationName("PDF Unlocker")
    application.setApplicationVersion(__version__)

    window = MainWindow()
    window.show()
    return application.exec()
