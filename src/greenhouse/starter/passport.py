"""Сборщик паспортов"""

from ..common.event_process import EventProcess
from ..common.protocol import (
    ARCHIVE,
    ARCHIVE_PUT,
    ARCHIVE_STORED,
    CONTROLLER,
    PASSPORT,
    PASSPORT_BUILD,
    PASSPORT_DONE,
    request_fields,
)

from .cycle import cycle_refusal, cycle_summary


class PassportBuilder(EventProcess):
    def __init__(self, queues_dir, log_level):
        super().__init__("[ПАСПОРТ]", queues_dir, PASSPORT, PASSPORT, log_level)

    def handle(self, event):
        data = event.parameters
        fields = request_fields(data)

        if event.operation == PASSPORT_BUILD:
            self._build(fields, data)
        elif event.operation == ARCHIVE_STORED:
            passport = data.get("passport")

            if isinstance(passport, dict):
                summary = {
                    key: value
                    for key, value in passport.items()
                    if key not in ("session_id", "finished_tick")
                }

                self.emit(
                    CONTROLLER,
                    PASSPORT_DONE,
                    {
                        **fields,
                        "reason": None,
                        "summary": summary,
                        "passport": passport,
                    },
                )

    # Проверить порядок и статусы шагов, рассчитать расход, отправить в архив
    def _build(self, fields, data):
        profile = data.get("profile")
        steps = data.get("steps")
        cycle_id = data.get("cycle_id")

        if not isinstance(profile, dict) or not isinstance(cycle_id, str):
            self.emit(
                CONTROLLER,
                PASSPORT_DONE,
                {**fields, "reason": "incomplete_cycle", "summary": {}},
            )
            return

        summary = cycle_summary(profile["name"], steps, data.get("water_l"), cycle_id)
        reason = cycle_refusal(profile, steps)

        if reason is not None:
            self.emit(
                CONTROLLER,
                PASSPORT_DONE,
                {**fields, "reason": reason, "summary": summary},
            )
            return

        passport = {
            "session_id": fields["session_id"],
            "finished_tick": fields["tick"],
            **summary,
        }

        self.emit(
            ARCHIVE, ARCHIVE_PUT, {**fields, "cycle_id": cycle_id, "passport": passport}
        )
