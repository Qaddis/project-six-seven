"""Сервис профилей"""

from copy import deepcopy

from ..common.event_process import EventProcess
from ..common.care import valid_number
from ..common.profiles import ProfileBook
from ..common.protocol import (
    CONTROLLER,
    CYCLE_START,
    IRRIGATION_REQUEST,
    PROFILE_ADD,
    PROFILE_COMMAND,
    PROFILE_LIST,
    PROFILE_REMOVE,
    PROFILE_RESULT,
    PROFILES,
    request_fields,
    request_key,
)

from ..scenarios.fixtures import load_shift

MAX_REMEMBERED = 300

APPROVED_COMMANDS = (
    PROFILE_LIST,
    PROFILE_ADD,
    PROFILE_REMOVE,
    CYCLE_START,
    IRRIGATION_REQUEST,
)


class ProfileService(EventProcess):
    def __init__(self, queues_dir, log_level):
        super().__init__("[ПРОФИЛИ]", queues_dir, PROFILES, PROFILES, log_level)

    def handle(self, event):
        if event.operation != PROFILE_COMMAND:
            return

        data = event.parameters
        fields = request_fields(data)
        key = request_key(fields)

        command = data.get("command")
        params = data.get("request")

        if command not in APPROVED_COMMANDS:
            return

        if not isinstance(params, dict):
            params = {}

        if key not in self.results:
            self.results[key] = self._execute(command, params)

            if len(self.results) > MAX_REMEMBERED:
                self.results.pop(next(iter(self.results)))

                self.emit(
                    CONTROLLER,
                    PROFILE_RESULT,
                    {**fields, "command": command, **self.results[key]},
                )

    def run(self):
        base, _ = load_shift()

        self.book = ProfileBook(base)
        self.results = {}

        super().run()

    # Вернуть подробности (причину отказа)
    def _execute(self, command, params):
        if command == PROFILE_LIST:
            return {
                "reason": None,
                "details": {
                    "profiles": self.book.list(),
                    "default_profile": self.book.base,
                },
            }

        if command in (PROFILE_ADD, PROFILE_REMOVE):
            name, reason = self.book.modify(command, params)

            return {
                "reason": reason,
                "details": {"profiles": self.book.list(), "name": name},
            }

        if command == CYCLE_START:
            profile = self.book.select(params.get("name"))

            return {
                "reason": None if profile is not None else "unknown_profile",
                "details": {},
                "profile": profile,
            }

        litres = params.get("litres")
        if not valid_number(litres):
            return {"reason": "invalid_dose", "details": {}, "profile": None}

        return {"reason": None, "details": {}, "profile": deepcopy(self.book.base)}
