"""Диспетчер полива"""

from src.misc.config import DEFAULT_LOG_LEVEL

from ..common.care import plan_water, soil_readiness
from ..common.event_process import EventProcess
from ..common.protocol import (
    CARE_PLANNER,
    PLAN_PART,
    SAMPLE_CHECKED,
    WATER_GATE,
    request_fields,
)
from ..common.world import Measurement


class WaterGate(EventProcess):
    def __init__(self, queues_dir, log_level=DEFAULT_LOG_LEVEL):
        super().__init__("[ПОЛИВ]", queues_dir, WATER_GATE, WATER_GATE, log_level)

    def handle(self, event):
        if event.operation != SAMPLE_CHECKED:
            return

        data = event.parameters
        profile = data["profile"]
        steps = profile["ordered_steps"]

        if "irrigation" not in steps:
            return

        part = irrigation_part(
            profile,
            read_checked(data["measurements"]),
            data["tick"],
            data["last_dose_tick"],
            data["manual_litres"],
            data["auto_water"],
        )

        self.emit(
            CARE_PLANNER,
            PLAN_PART,
            {**request_fields(data), "steps": steps, "part": part},
        )


# Инструкция для шага полива
def irrigation_part(profile, samples, tick, last_dose_tick, manual_litres, auto_water):
    water = plan_water(
        samples.get("soil"),
        tick,
        profile,
        last_dose_tick,
        manual_litres,
        auto_water,
        soil_readiness,
    )
    if water is None:
        return {"steps": "irrigation", "skip": "watering_not_needed"}

    litres, reason = water
    sample = samples.get("soil")

    if (
        reason is None
        and manual_litres is not None
        and last_dose_tick is not None
        and sample.measured_tick <= last_dose_tick
    ):
        reason = "sample_already_used"

    return {"step": "irrigation", "litres": litres, "refusal": reason}


# Восстановить пробы с шлюха датчиков
def read_checked(measurements):
    return {
        channel: Measurement(sample["value"], sample["measured_tick"])
        for channel, sample in measurements.items()
        if sample is not None
    }
