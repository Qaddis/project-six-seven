"""Планировщик ухода (care_plan)"""

from ..common.event_process import EventProcess
from ..common.protocol import (
    CARE_PLAN,
    CARE_PLANNER,
    PLAN_PART,
    SIMULATOR,
    request_fields,
    request_key,
)

MAX_WAITING = 128


class CarePlanner(EventProcess):
    def __init__(self, queues_dir, log_level):
        super().__init__(
            "[ПЛАНИРОВЩИК]", queues_dir, CARE_PLANNER, CARE_PLANNER, log_level
        )

    def handle(self, event):
        if event.operation != PLAN_PART:
            return

        data = event.parameters

        steps = data.get("steps")
        part = data.get("part")

        if (
            not isinstance(steps, list)
            or not isinstance(part, dict)
            or part.get("step") not in steps
        ):
            return

        fields = request_fields(data)
        key = request_key(fields)

        entry = self.waiting.setdefault(key, {"steps": steps, "parts": {}})
        if steps == entry["steps"]:
            entry["parts"].setdefault(part["step"], part)

        if all(step in entry["parts"] for step in entry["steps"]):
            plan = [entry["parts"][step] for step in entry["steps"]]

            del self.waiting[key]

            self.emit(SIMULATOR, CARE_PLAN, {**fields, "plan": plan})
        elif len(self.waiting) > MAX_WAITING:
            self.waiting.pop(next(iter(self.waiting)))

    def run(self):
        self.waiting = {}

        super().run()
