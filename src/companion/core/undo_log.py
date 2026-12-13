import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)


class UndoLog:
    """What one try at a reply saved before sending, and how to take it back.

    Each step that saves something before the reply is sent adds how to
    take that back. When a new text drops the try, everything it saved is
    taken back, newest first, so the dropped try leaves no trace: no
    Direction record, Understanding, plan, Journey memory or state change.
    """

    def __init__(self) -> None:
        """Start with nothing saved."""
        self._undos: list[Callable[[], None]] = []

    def add(self, undo: Callable[[], None]) -> None:
        """Note how to take back something the try just saved.

        Args:
            undo: Takes it back.
        """
        self._undos.append(undo)

    def take_back(self) -> None:
        """Take back everything the try saved, newest first.

        One that fails is logged and the rest are still taken back.
        """
        undos, self._undos = self._undos, []
        for undo in reversed(undos):
            try:
                undo()
            except Exception:
                logger.exception("Could not take back what a dropped reply saved")
