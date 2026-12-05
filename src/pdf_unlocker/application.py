"""Qt application startup."""

import hashlib
import secrets
import sys
import tempfile
from pathlib import Path

from pdf_unlocker import __version__


def _run_packaging_smoke_test(qpdf_report: Path | None = None) -> int:
    """Exercise packaged Qt resources and a synthetic PDF unlock."""
    import pikepdf
    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtWidgets import QApplication

    from pdf_unlocker.config.settings import SettingsStore
    from pdf_unlocker.core.batch_processor import process_batch
    from pdf_unlocker.models import FileStatus
    from pdf_unlocker.ui.main_window import MainWindow

    application = QApplication.instance()
    if application is None:
        application = QApplication([sys.argv[0]])
    if not isinstance(application, QApplication):
        raise RuntimeError("The packaging smoke test requires QApplication.")

    application.setOrganizationName("PDF Unlocker")
    application.setApplicationName("PDF Unlocker")
    application.setApplicationVersion(__version__)

    with tempfile.TemporaryDirectory(prefix="pdf-unlocker-smoke-") as directory:
        root = Path(directory)
        settings = SettingsStore(
            QSettings(str(root / "settings.ini"), QSettings.Format.IniFormat)
        )
        window = MainWindow(settings=settings)
        if window.windowIcon().isNull() or not application.styleSheet():
            raise RuntimeError("Packaged application resources could not be loaded.")
        window.show()
        application.processEvents()
        if not window.isVisible():
            raise RuntimeError("Packaged application window did not become visible.")
        QTimer.singleShot(50, application.quit)
        if application.exec() != 0:
            raise RuntimeError("Packaged application event loop did not exit cleanly.")

        source = root / "synthetic.pdf"
        output_directory = root / "output"
        output_directory.mkdir()
        password = secrets.token_urlsafe(24)
        owner_password = secrets.token_urlsafe(24)
        with pikepdf.Pdf.new() as pdf:
            pdf.add_blank_page()
            pdf.save(
                source,
                encryption=pikepdf.Encryption(
                    owner=owner_password,
                    user=password,
                    R=6,
                ),
            )
        source_hash = hashlib.sha256(source.read_bytes()).digest()

        summary = process_batch((source,), output_directory, (password,))
        if summary.total != 1 or summary.unlocked != 1:
            raise RuntimeError("Packaged PDF decryption did not succeed.")
        destination = summary.results[0].destination
        if summary.results[0].status is not FileStatus.UNLOCKED:
            raise RuntimeError("Packaged PDF decryption returned an unexpected result.")
        if destination is None:
            raise RuntimeError("Packaged PDF decryption produced no output file.")
        if hashlib.sha256(source.read_bytes()).digest() != source_hash:
            raise RuntimeError("Packaged PDF decryption changed its source file.")
        with pikepdf.Pdf.open(destination) as unlocked:
            if unlocked.is_encrypted or len(unlocked.pages) != 1:
                raise RuntimeError("Packaged PDF output verification failed.")

        window.close()
        del window

    if qpdf_report is not None:
        with qpdf_report.open("x", encoding="utf-8") as report:
            report.write(pikepdf.__libqpdf_version__ + "\n")
    return 0


def main() -> int:
    """Create and run the desktop application."""
    if sys.argv[1:] == ["--packaging-smoke-test"]:
        return _run_packaging_smoke_test()
    if len(sys.argv) == 3 and sys.argv[1] == "--packaging-smoke-test":
        return _run_packaging_smoke_test(Path(sys.argv[2]))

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
