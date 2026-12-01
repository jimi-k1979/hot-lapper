from collections.abc import Mapping
from typing import Final

from hotlapper.domain.circuit import CircuitId

type LapTime = int
type LapRecords = Mapping[CircuitId, LapTime]

NO_LAP_TIME: Final = "--:--.--"


def to_lap_time(seconds: float) -> LapTime:
    return round(seconds * 1000)


def breaks_record(lap: LapTime, record: LapTime | None) -> bool:
    return record is None or lap < record


def format_lap_time(time: LapTime | None) -> str:
    if time is None:
        return NO_LAP_TIME
    minutes, milliseconds = divmod(time, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{minutes}:{seconds:02}.{milliseconds // 10:02}"
