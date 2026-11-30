from dataclasses import dataclass, replace
from typing import Final

from hotlapper.domain.circuit import GRID_BOX_LENGTH, OUTER_LIMIT, Circuit, Metres
from hotlapper.domain.controls import Controls

ACCELERATION: Final = 8.0
BRAKING: Final = 20.0
TOP_SPEED: Final = 80.0
IDLE_REVS: Final = 1500.0
STEERING_RATES: Final = {-2: -5.0, -1: -2.0, 0: 0.0, 1: 2.0, 2: 5.0}


@dataclass(frozen=True, slots=True)
class Race:
    distance: Metres
    lateral: Metres = 0
    speed: float = 0
    heading: float = 0
    steering: int = 0
    gear: int = 1
    revs: float = IDLE_REVS
    heat: float = 0
    fuel: float = 1
    engine_wear: float = 0
    tyre_wear: float = 0
    body_damage: float = 0


def start_race(circuit: Circuit) -> Race:
    pole = circuit.grid[0]
    return Race(distance=pole.at - GRID_BOX_LENGTH / 2, lateral=pole.across)


def drive(race: Race, controls: Controls, circuit: Circuit, dt: float) -> Race:
    if controls.brake:
        speed = max(0.0, race.speed - BRAKING * dt)
    elif controls.accelerate:
        speed = min(TOP_SPEED, race.speed + ACCELERATION * dt)
    else:
        speed = race.speed
    travelled = speed * dt
    limit = circuit.width / 2 + OUTER_LIMIT
    steering = _steering(controls)
    lateral = race.lateral + STEERING_RATES[steering] * dt
    return replace(
        race,
        distance=(race.distance + travelled) % circuit.length,
        lateral=max(-limit, min(lateral, limit)),
        speed=speed,
        heading=race.heading + circuit.segment_at(race.distance).curve * travelled,
        steering=steering,
    )


def _steering(controls: Controls) -> int:
    left = max(2 * controls.steer_left_fast, controls.steer_left_slow)
    right = max(2 * controls.steer_right_fast, controls.steer_right_slow)
    return right - left
