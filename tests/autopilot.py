import math
from collections.abc import Iterator
from dataclasses import replace

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CarSpec, Revs
from hotlapper.domain.circuit import SEGMENT_LENGTH, Circuit
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.race import (
    IDLE_REVS,
    TYRE_RADIUS,
    Race,
    RaceOutcome,
    drive,
    start_race,
    worn_grip,
)

LIMIT_MARGIN = 0.95
HIGHEST_REVS = 0.99
STEERING_CHOICES = (
    Controls(steer_left_fast=True),
    Controls(steer_left_slow=True),
    Controls(),
    Controls(steer_right_slow=True),
    Controls(steer_right_fast=True),
)


def autopilot_laps(race: Race, circuit: Circuit, car: CarSpec) -> Iterator[Race]:
    while True:
        race = drive(race, autopilot(race, circuit, car), circuit, car, STEP)
        yield race


def flying_lap(circuit: Circuit, car: CarSpec) -> tuple[Race, Race]:
    standing_start = start_race(circuit, lap_count=2)
    laps = autopilot_laps(standing_start, circuit, car)
    flying_start = next(race for race in laps if race.crossings == 2)
    finished = next(race for race in laps if race.outcome is not None)
    assert finished.outcome is RaceOutcome.FINISHED
    return flying_start, finished


def autopilot(race: Race, circuit: Circuit, car: CarSpec) -> Controls:
    flat_out = race.speed < _safe_speed(race, circuit, car)
    commands = _gear_change(race, car)
    return min(
        (
            replace(
                steering, accelerate=flat_out, brake=not flat_out, commands=commands
            )
            for steering in STEERING_CHOICES
        ),
        key=lambda controls: abs(drive(race, controls, circuit, car, STEP).lateral),
    )


def _safe_speed(race: Race, circuit: Circuit, car: CarSpec) -> float:
    stopping_distance = race.speed**2 / (2 * car.braking)
    grip = worn_grip(car, race.tyre_wear)
    safest = _cornering_limit(car, grip, circuit.segment_at(race.distance).curve)
    ahead = SEGMENT_LENGTH - race.distance % SEGMENT_LENGTH
    while ahead < stopping_distance:
        curve = circuit.segment_at(race.distance + ahead).curve
        limit = _cornering_limit(car, grip, curve)
        safest = min(safest, math.sqrt(limit**2 + 2 * car.braking * ahead))
        ahead += SEGMENT_LENGTH
    return safest


def _cornering_limit(car: CarSpec, grip: float, curve: float) -> float:
    if curve == 0:
        return math.inf
    return LIMIT_MARGIN * math.sqrt(car.steering_rates.fast * grip / abs(curve))


def _gear_change(race: Race, car: CarSpec) -> tuple[Command, ...]:
    nearby = range(max(race.gear - 1, 1), min(race.gear + 1, len(car.ratios)) + 1)
    held = [
        gear
        for gear in nearby
        if _revs(car, gear, race.speed) <= HIGHEST_REVS * car.redline
    ]
    best = max(
        held, key=lambda gear: _pull(car, gear, race.speed), default=len(car.ratios)
    )
    if best > race.gear:
        return (Command.GEAR_UP,)
    if best < race.gear:
        return (Command.GEAR_DOWN,)
    return ()


def _pull(car: CarSpec, gear: int, speed: float) -> float:
    return car.torque_at(_revs(car, gear, speed)) * car.gearing(gear)


def _revs(car: CarSpec, gear: int, speed: float) -> Revs:
    wheel_revs = speed * 60 / (2 * math.pi * TYRE_RADIUS)
    return max(IDLE_REVS, wheel_revs * car.gearing(gear))
