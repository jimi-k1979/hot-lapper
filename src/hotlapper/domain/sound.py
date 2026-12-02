from dataclasses import dataclass
from enum import Enum, auto

from hotlapper.domain.car import CarSpec
from hotlapper.domain.race import IDLE_REVS, Race


class SoundEvent(Enum):
    RED_LIGHT = auto()
    GREEN_LIGHT = auto()
    HAZARD_HIT = auto()
    BLOW_UP = auto()
    OUT_OF_FUEL = auto()
    MENU_MOVE = auto()
    MENU_CONFIRM = auto()


@dataclass(frozen=True, slots=True)
class SoundCue:
    revs: float | None
    grass_rumble: bool = False
    tyre_squeal: bool = False
    events: tuple[SoundEvent, ...] = ()


def engine_revs(race: Race, car: CarSpec) -> float:
    above_idle = (race.revs - IDLE_REVS) / (car.max_revs - IDLE_REVS)
    return max(0.0, min(above_idle, 1.0))
