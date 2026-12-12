from ..common.archive import PassportArchive
from ..common.protocol import ARCHIVE_PUT, PASSPORT


class StarterArchive(PassportArchive):
    def __init__(self, queues_dir, log_level):
        super().__init__(queues_dir, log_level, writer=PASSPORT)

    def handle(self, event):
        """Игнорировать неверные записи, остальное обрабатывать"""
        if event.operation == ARCHIVE_PUT:
            data = event.parameters

            if not isinstance(data.get("cycle_id"), str) or not isinstance(
                data.get("passport"), dict
            ):
                return

        super().handle(event)
