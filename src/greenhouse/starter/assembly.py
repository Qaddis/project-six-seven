from src.system.security_policy_type import SecurityPolicy

from ..common.protocol import (
    ARCHIVE,
    ARCHIVE_LIST,
    ARCHIVE_PUT,
    ARCHIVE_REPLY,
    ARCHIVE_STORED,
    CARE_BEGIN,
    CARE_PLAN,
    CARE_RESULT,
    CARE_SAMPLE,
    CONTROLLER,
    CONTROLLER_REQUESTS,
    PRODUCT_REPLY,
    SIMULATOR,
    UI,
    CARE_PLANNER,
    CLIMATE,
    PASSPORT,
    PASSPORT_BUILD,
    PASSPORT_DONE,
    PLAN_PART,
    PROFILE_COMMAND,
    PROFILE_RESULT,
    PROFILES,
    SAMPLE_CHECKED,
    SENSOR_GATE,
    WATER_GATE,
)
from .archive import StarterArchive
from .controller import StarterController
from .care_planner import CarePlanner
from .climate_gate import ClimateController
from .passport import PassportBuilder
from .profile_service import ProfileService
from .sensor_gate import SensorGate
from .water_gate import WaterGate


def build_starter(queues, log_level):
    """Создать ранний контроллер и архив, перечислив разрешённые связи между процессами."""
    components = [
        StarterController(queues, log_level),
        StarterArchive(queues, log_level),
        ProfileService(queues, log_level),
        SensorGate(queues, log_level),
        WaterGate(queues, log_level),
        ClimateController(queues, log_level),
        CarePlanner(queues, log_level),
        PassportBuilder(queues, log_level),
    ]

    policies = [
        SecurityPolicy(UI, CONTROLLER, operation) for operation in CONTROLLER_REQUESTS
    ]
    policies.extend(
        [
            SecurityPolicy(CONTROLLER, UI, PRODUCT_REPLY),
            SecurityPolicy(CONTROLLER, SIMULATOR, CARE_BEGIN),
            SecurityPolicy(SIMULATOR, CONTROLLER, CARE_RESULT),
            SecurityPolicy(UI, ARCHIVE, ARCHIVE_LIST),
            SecurityPolicy(ARCHIVE, UI, ARCHIVE_REPLY),
            SecurityPolicy(CONTROLLER, PROFILES, PROFILE_COMMAND),
            SecurityPolicy(PROFILES, CONTROLLER, PROFILE_RESULT),
            SecurityPolicy(SIMULATOR, SENSOR_GATE, CARE_SAMPLE),
            SecurityPolicy(SENSOR_GATE, WATER_GATE, SAMPLE_CHECKED),
            SecurityPolicy(SENSOR_GATE, CLIMATE, SAMPLE_CHECKED),
            SecurityPolicy(WATER_GATE, CARE_PLANNER, PLAN_PART),
            SecurityPolicy(CLIMATE, CARE_PLANNER, PLAN_PART),
            SecurityPolicy(CARE_PLANNER, SIMULATOR, CARE_PLAN),
            SecurityPolicy(CONTROLLER, PASSPORT, PASSPORT_BUILD),
            SecurityPolicy(PASSPORT, ARCHIVE, ARCHIVE_PUT),
            SecurityPolicy(ARCHIVE, PASSPORT, ARCHIVE_STORED),
            SecurityPolicy(PASSPORT, CONTROLLER, PASSPORT_DONE),
        ]
    )
    return components, policies
