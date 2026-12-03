"""Qt-independent cooperative cancellation primitive."""

from threading import Event


class CancellationToken:
    """Thread-safe cancellation signal checked at safe operation boundaries."""

    def __init__(self) -> None:
        self._event = Event()

    def cancel(self) -> None:
        """Request cancellation of work that has not passed its next checkpoint."""
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        """Whether cancellation has been requested."""
        return self._event.is_set()
