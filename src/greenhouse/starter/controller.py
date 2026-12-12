"""Ранний контроллер объединяет профили, планирование и оформление паспорта."""

from dataclasses import dataclass

from ..common.care import valid_number
from ..common.event_process import EventProcess
from ..common.protocol import (
    CARE_BEGIN,
    CARE_RESULT,
    CONTROLLER,
    CYCLE_START,
    PASSPORT,
    PASSPORT_BUILD,
    PASSPORT_DONE,
    IRRIGATION_REQUEST,
    PRODUCT_REPLY,
    PROFILE_ADD,
    PROFILE_COMMAND,
    PROFILE_LIST,
    PROFILE_REMOVE,
    PROFILE_RESULT,
    PROFILES,
    SIMULATOR,
    UI,
    request_fields,
    request_key,
)

from .cycle import cycle_summary

COMMON_FIELDS = ("session_id", "request_id", "tick")


@dataclass
class PendingCareRequest:
    key: tuple[str, str]
    command: str
    litres: int | float | None = None
    profile: dict | None = None
    stage: str = "profile"


class StarterController(EventProcess):
    def __init__(self, queues_dir, log_level):
        super().__init__("[УХОД]", queues_dir, CONTROLLER, CONTROLLER, log_level)

    def run(self):
        self.replies = {}
        self.pending = None

        super().run()

    def handle(self, event):
        """Разделить результаты других модулей и команды пульта"""
        data = event.parameters
        fields = request_fields(data)
        operation = event.operation

        if operation == PROFILE_RESULT:
            self._profile_result(fields, data)
        elif operation in (CARE_RESULT, PASSPORT_DONE):
            self._handle_confirmation(operation, fields, data)
        else:
            self._handle_command(operation, fields, data)

    def _handle_confirmation(self, operation, fields, data):
        """Принять подтверждение ожидаемого запроса на соответствующем этапе ухода"""
        pending = self.pending

        if pending is None or pending.key != request_key(fields):
            return

        if operation == CARE_RESULT and pending.stage == "care":
            self._care_result(fields, data)
        elif operation == PASSPORT_DONE and pending.stage == "passport":
            details = dict(data.get("summary") or {})

            if "passport" in data:
                details["passport"] = data["passport"]

            self._complete(fields, data.get("reason"), **details)

    def _handle_command(self, operation, fields, data):
        """Вернуть сохранённый ответ на повтор или передать новую команду дальше"""
        key = request_key(fields)

        if key in self.replies:
            self.emit(UI, PRODUCT_REPLY, self.replies[key])
        elif self.pending is not None and self.pending.key == key:
            return
        elif operation in (PROFILE_LIST, PROFILE_ADD, PROFILE_REMOVE):
            self._ask_profiles(fields, operation, data)
        elif operation in (CYCLE_START, IRRIGATION_REQUEST):
            self._start_care(fields, key, operation, data)

    def _reply(self, fields, operation, reason=None, **details):
        reply = {
            **fields,
            "command": operation,
            "accepted": reason is None,
            "reason": reason,
            **details,
        }

        self.replies[request_key(fields)] = reply

        self.emit(UI, PRODUCT_REPLY, reply)

    def _ask_profiles(self, fields, operation, data):
        """Передать сервису профилей параметры команды без служебных полей"""
        params = {
            name: value for name, value in data.items() if name not in COMMON_FIELDS
        }

        self.emit(
            PROFILES,
            PROFILE_COMMAND,
            {**fields, "command": operation, "request": params},
        )

    def _start_care(self, fields, key, operation, data):
        """Занять секцию и запросить профиль. Ручная порция проверяется по формату сразу."""
        if self.pending is not None:
            self._reply(fields, operation, "controller_busy")
            return

        litres = data.get("litres")

        if operation == IRRIGATION_REQUEST and not valid_number(litres):
            self._reply(fields, operation, "invalid_dose")
            return

        self.pending = PendingCareRequest(key, operation, litres)

        self._ask_profiles(fields, operation, data)

    def _profile_result(self, fields, data):
        """Ответить на команду профилей либо начать уход с полученной копией профиля."""

        command = data.get("command")
        reason = data.get("reason")

        if command not in (CYCLE_START, IRRIGATION_REQUEST):
            self._reply(fields, command, reason, **(data.get("details") or {}))
            return

        pending = self.pending

        if (
            pending is None
            or pending.key != request_key(fields)
            or pending.stage != "profile"
        ):
            return

        if reason is not None or not isinstance(data.get("profile"), dict):
            self.pending = None
            self._reply(fields, command, reason or "unknown_profile")
            return

        pending.profile, pending.stage = data["profile"], "care"

        if command == CYCLE_START:
            request = {**fields, "cycle_id": fields["request_id"]}
        else:
            request = {**fields, "litres": pending.litres}

        self.emit(SIMULATOR, CARE_BEGIN, {**request, "profile": pending.profile})

    def _care_result(self, fields, data):
        """Ответить на ручной запрос или передать факты сборщику паспорта"""
        if data["reason"] is not None:
            self._complete(fields, data["reason"])
            return

        steps = data["steps"]
        pending = self.pending
        profile = pending.profile

        if pending.command == IRRIGATION_REQUEST:
            summary = cycle_summary(
                profile["name"], steps, data["water_l"], data.get("cycle_id")
            )

            irrigation = next(
                (row for row in steps if row["step"] == "irrigation"), None
            )

            reason = (
                "missing_irrigation_result"
                if irrigation is None
                else irrigation["reason"]
            )

            self._complete(fields, reason, **summary)
            return

        pending.stage = "passport"

        self.emit(
            PASSPORT,
            PASSPORT_BUILD,
            {
                **fields,
                "cycle_id": data["cycle_id"],
                "profile": profile,
                "steps": steps,
                "water_l": data["water_l"],
            },
        )

    def _complete(self, fields, reason=None, **summary):
        """Освободить место ожидающего запроса и вернуть пульту итоговую запись."""
        command = self.pending.command
        self.pending = None
        self._reply(fields, command, reason, **summary)
