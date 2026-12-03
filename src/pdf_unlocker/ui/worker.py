"""Qt worker that runs the synchronous batch processor off the GUI thread."""

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from pdf_unlocker.core.batch_processor import process_batch
from pdf_unlocker.core.cancellation import CancellationToken
from pdf_unlocker.models import ProcessingResult


class BatchWorker(QObject):
    """Run one batch and communicate only through queued Qt signals."""

    batch_started = Signal(int)
    file_started = Signal(object)
    file_completed = Signal(object)
    progress_updated = Signal(int, int)
    batch_completed = Signal(object)
    failed = Signal()
    finished = Signal()

    def __init__(
        self,
        inputs: tuple[Path, ...],
        output_directory: Path,
        passwords: tuple[str, ...],
        recursive: bool,
        cancellation_token: CancellationToken,
    ) -> None:
        super().__init__()
        self._inputs = inputs
        self._output_directory = output_directory
        self._passwords = passwords
        self._recursive = recursive
        self._cancellation_token = cancellation_token

    @Slot()
    def run(self) -> None:
        try:
            summary = process_batch(
                self._inputs,
                self._output_directory,
                self._passwords,
                recursive=self._recursive,
                cancellation_token=self._cancellation_token,
                batch_started_callback=self.batch_started.emit,
                file_started_callback=self.file_started.emit,
                progress_callback=self._progress,
            )
        except Exception:
            self.failed.emit()
        else:
            self.batch_completed.emit(summary)
        finally:
            self._passwords = ()
            self.finished.emit()

    def _progress(
        self,
        completed: int,
        total: int,
        result: ProcessingResult,
    ) -> None:
        self.file_completed.emit(result)
        self.progress_updated.emit(completed, total)
