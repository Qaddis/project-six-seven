"""Климат контроллер"""

from src.misc.config import DEFAULT_LOG_LEVEL

from ..common.care import fresh, plan_fan
from ..common.event_process import EventProcess
from ..common.protocol import (
    CARE_PLANNER,
    CLIMATE,
    PLAN_PART,
    SAMPLE_CHECKED,
    request_fields,
)
from .water_gate import read_checked


class ClimateController(EventProcess):
    def __init__(self, queues_dir, log_level=DEFAULT_LOG_LEVEL):
        super().__init__("[КЛИМАТ КОНТРОЛЬ]", queues_dir, CLIMATE, CLIMATE, log_level)

    def handle(self, event):
        if event.operation != SAMPLE_CHECKED:
            return

        data = event.parameters
        profile = data["profile"]
        steps = profile["ordered_steps"]

        if "climate" not in steps:
            return

        part = climate_part(
            profile, read_checked(data["measurements"]), data["tick"], data["fan_on"]
        )

        self.emit(
            CARE_PLANNER,
            PLAN_PART,
            {**request_fields(data), "steps": steps, "part": part},
        )


# Инструкция для шага климата (вентилятор)
def climate_part(profile, samples, tick, fan_on):
    sample = samples.get("temperature")

    if not fresh(sample, tick, profile):
        return {"step": "climate", "refusal": "stale_temperature"}

    return {"step": "climate", "fan_on": plan_fan(sample, tick, profile, fan_on)}
