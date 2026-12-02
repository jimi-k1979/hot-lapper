from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum, auto
from typing import Final

from hotlapper.domain.car import CarSpec
from hotlapper.domain.circuit import Circuit, HazardKind
from hotlapper.domain.race import (
    IDLE_REVS,
    Race,
    RaceOutcome,
    at_the_limit,
    off_the_road,
)


class SoundEvent(Enum):
    RED_LIGHT = auto()
    GREEN_LIGHT = auto()
    HAZARD_HIT = auto()
    BLOW_UP = auto()
    OUT_OF_FUEL = auto()
    MENU_MOVE = auto()
    MENU_CONFIRM = auto()


THUDDING: Final = frozenset({HazardKind.GLASS, HazardKind.DEBRIS, HazardKind.ROCKS})
SLIPPERY: Final = frozenset({HazardKind.OIL, HazardKind.WATER})


@dataclass(frozen=True, slots=True)
class SoundCue:
    revs: float | None
    grass_rumble: bool = False
    tyre_squeal: bool = False
    events: tuple[SoundEvent, ...] = ()


def race_cue(
    race: Race, circuit: Circuit, car: CarSpec, events: tuple[SoundEvent, ...]
) -> SoundCue:
    if race.outcome is not None:
        return SoundCue(revs=None, events=events)
    moving = race.speed > 0
    off = off_the_road(race, circuit)
    squealing = at_the_limit(race, circuit, car) or any(
        hazard.kind in SLIPPERY for hazard in race.touching
    )
    return SoundCue(
        revs=_engine_revs(race, car),
        grass_rumble=moving and off,
        tyre_squeal=moving and not off and squealing,
        events=events,
    )


def _engine_revs(race: Race, car: CarSpec) -> float:
    above_idle = (race.revs - IDLE_REVS) / (car.max_revs - IDLE_REVS)
    return max(0.0, min(above_idle, 1.0))


def race_events(before: Race, after: Race) -> Iterator[SoundEvent]:
    for hazard in after.touching - before.touching:
        if hazard.kind in THUDDING:
            yield SoundEvent.HAZARD_HIT
    if before.outcome is None:
        match after.outcome:
            case RaceOutcome.BROKEN_DOWN | RaceOutcome.WRECKED:
                yield SoundEvent.BLOW_UP
            case RaceOutcome.OUT_OF_FUEL:
                yield SoundEvent.OUT_OF_FUEL
