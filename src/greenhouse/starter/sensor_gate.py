# Шлюз датчиков - проверяет пробы влажности из симулятора

from math import isfinite

from ..common.event_process import EventProcess
from ..common.protocol import (
    CARE_SAMPLE,
    CLIMATE,
    SAMPLE_CHECKED,
    SENSOR_GATE,
    WATER_GATE,
    request_fields,
)

# Допустимые диапазоны значений
RANGES = {"soil": (0, 100), "temperature": (-25, 50)}


class SensorGate(EventProcess):
    def __init__(self, queues_dir, log_level):
        super().__init__("[ДАТЧИКИ]", queues_dir, SENSOR_GATE, SENSOR_GATE, log_level)

    def handle(self, event):
        if event.operation != CARE_SAMPLE:
            return

        data = event.parameters
        fields = request_fields(data)

        raw = (
            data.get("measurements")
            if isinstance(data.get("measurements"), dict)
            else {}
        )

        checked = {
            "channel": checked_sample(raw.get(channel), fields["tick"], channel)
            for channel in RANGES
        }

        msg = {
            **fields,
            "profile": data.get("profile"),
            "measurements": checked,
            "fan_on": data.get("fan_on"),
            "last_dose_tick": data.get("las_does_tick"),
            "manual_litres": data.get("manual_litres"),
            "auto_water": data.get("auto_water"),
        }

        for destination in (WATER_GATE, CLIMATE):
            self.emit(destination, SAMPLE_CHECKED, msg)


# Валидация пробы
def checked_sample(sample, tick, channel):
    if not isinstance(sample, dict):
        return None

    value = sample.get("value")
    measured = sample.get("measured_tick")

    if type(measured) is not int or measured > tick:
        return None

    if type(value) not in (int, float) or not isfinite(value):
        return None

    low, high = RANGES[channel]
    if not low <= value <= high:
        return None

    return {"value": value, "measured_tick": measured}
