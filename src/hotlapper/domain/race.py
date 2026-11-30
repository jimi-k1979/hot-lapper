import math
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import Final

from hotlapper.domain.car import (
    CarSpec,
    NewtonMetres,
    Newtons,
    Revs,
    ShiftPoints,
)
from hotlapper.domain.circuit import GRID_BOX_LENGTH, OUTER_LIMIT, Circuit, Metres
from hotlapper.domain.controls import Command, Controls

GRAVITY: Final = 9.81
CAR_MASS: Final = 600.0
ROLLING_DRAG: Final[Newtons] = 100.0
IDLE_REVS: Final[Revs] = 1500.0
HEATING_PER_REV: Final = 0.0001
COOLING: Final = 0.03
TYRE_RADIUS: Final[Metres] = 0.33
STEERING_RATES: Final = {-2: -5.0, -1: -2.0, 0: 0.0, 1: 2.0, 2: 5.0}


@dataclass(frozen=True, slots=True)
class Race:
    distance: Metres
    lateral: Metres = 0
    speed: float = 0
    heading: float = 0
    steering: int = 0
    gear: int = 1
    revs: Revs = IDLE_REVS
    heat: float = 0
    fuel: float = 1
    engine_wear: float = 0
    tyre_wear: float = 0
    body_damage: float = 0


def start_race(circuit: Circuit) -> Race:
    pole = circuit.grid[0]
    return Race(distance=pole.at - GRID_BOX_LENGTH / 2, lateral=pole.across)


def drive(
    race: Race, controls: Controls, circuit: Circuit, car: CarSpec, dt: float
) -> Race:
    gear = _gear(race, controls, car)
    segment = circuit.segment_at(race.distance)
    force = _force(race.speed, gear, segment.gradient, controls, car)
    braking = car.braking if controls.brake else 0
    speed = max(0.0, race.speed + (force / CAR_MASS - braking) * dt)
    revs = _revs(car, gear, speed)
    travelled = speed * dt
    limit = circuit.width / 2 + OUTER_LIMIT
    steering = _steering(controls)
    lateral = race.lateral + STEERING_RATES[steering] * dt
    return replace(
        race,
        distance=(race.distance + travelled) % circuit.length,
        lateral=max(-limit, min(lateral, limit)),
        speed=speed,
        heading=race.heading + segment.curve * travelled,
        steering=steering,
        gear=gear,
        revs=revs,
        heat=_heat(race.heat, revs, car, dt),
    )


def _gear(race: Race, controls: Controls, car: CarSpec) -> int:
    if car.shift_points is not None:
        return _automatic_gear(race, car, car.shift_points)
    gear = race.gear
    for command in controls.commands:
        match command:
            case Command.GEAR_DOWN:
                gear = max(gear - 1, 1)
            case Command.GEAR_UP:
                gear = min(gear + 1, len(car.ratios))
    return gear


def _automatic_gear(race: Race, car: CarSpec, shift: ShiftPoints) -> int:
    gear = race.gear
    revs = _revs(car, gear, race.speed)
    if revs > shift.up and gear < len(car.ratios):
        return gear + 1
    if revs < shift.down and gear > 1 and _revs(car, gear - 1, race.speed) < shift.up:
        return gear - 1
    return gear


def _force(
    speed: float, gear: int, gradient: float, controls: Controls, car: CarSpec
) -> Newtons:
    revs = _revs(car, gear, speed)
    if controls.accelerate and not controls.brake:
        engine = _torque(car, revs) * _gearing(car, gear) / TYRE_RADIUS
    else:
        engine = -car.engine_braking * revs / car.max_revs
    hill = CAR_MASS * GRAVITY * math.sin(math.atan(gradient))
    return engine - car.drag * speed**2 - ROLLING_DRAG - hill


def _torque(car: CarSpec, revs: Revs) -> NewtonMetres:
    for (low, low_torque), (high, high_torque) in pairwise(car.torque_curve):
        if revs < high:
            along = (revs - low) / (high - low)
            return low_torque + (high_torque - low_torque) * along
    return 0


def _revs(car: CarSpec, gear: int, speed: float) -> Revs:
    wheel_revs = speed * 60 / (2 * math.pi * TYRE_RADIUS)
    return max(IDLE_REVS, wheel_revs * _gearing(car, gear))


def _gearing(car: CarSpec, gear: int) -> float:
    return car.ratios[gear - 1] * car.final_drive


def _heat(heat: float, revs: Revs, car: CarSpec, dt: float) -> float:
    over = revs - car.redline
    change = over * HEATING_PER_REV if over > 0 else -COOLING
    return max(0.0, min(heat + change * dt, 1.0))


def _steering(controls: Controls) -> int:
    left = max(2 * controls.steer_left_fast, controls.steer_left_slow)
    right = max(2 * controls.steer_right_fast, controls.steer_right_slow)
    return right - left
