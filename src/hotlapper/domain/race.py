import math
from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import Final

from hotlapper.domain.car import (
    CarSpec,
    Newtons,
    Revs,
    ShiftPoints,
)
from hotlapper.domain.circuit import (
    GRID_BOX_LENGTH,
    OUTER_LIMIT,
    Circuit,
    Metres,
    Segment,
)
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.lap_time import LapTime, to_lap_time

GRAVITY: Final = 9.81
CAR_MASS: Final = 600.0
ROLLING_DRAG: Final[Newtons] = 100.0
IDLE_REVS: Final[Revs] = 1500.0
HEATING_PER_REV: Final = 0.0001
COOLING: Final = 0.03
CAR_WIDTH: Final[Metres] = 2.0
TYRE_WIDTH: Final[Metres] = 0.4
TYRE_RADIUS: Final[Metres] = 0.33
GRASS_DRAG: Final = 25.0
MOST_GRASS_DRAG: Final[Newtons] = 12000.0
STRANDED_AFTER: Final = 5.0
FULL_STEERING_SPEED: Final = 10.0
LEAST_STEERING: Final = 0.1
FASTEST_STEERING: Final = 2
AT_THE_LIMIT_FROM: Final = 0.85
RED_LIGHTS: Final = 3
LIGHT_INTERVAL: Final = 1.0


class RaceOutcome(Enum):
    FINISHED = auto()
    STRANDED = auto()
    RETIRED = auto()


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
    until_green: float = 0
    launch_left: float = 0
    clock: float = 0
    lap_count: int = 1
    crossings: int = 0
    lap_started: LapTime = 0
    best_lap: LapTime | None = None
    stranded_timer: float = 0
    outcome: RaceOutcome | None = None

    @property
    def lap(self) -> int:
        return max(1, min(self.crossings, self.lap_count))


def start_race(circuit: Circuit, lap_count: int) -> Race:
    pole = circuit.grid[0]
    return Race(
        distance=pole.at - GRID_BOX_LENGTH / 2,
        lateral=pole.across,
        until_green=RED_LIGHTS * LIGHT_INTERVAL,
        lap_count=lap_count,
    )


def drive(
    race: Race, controls: Controls, circuit: Circuit, car: CarSpec, dt: float
) -> Race:
    if race.outcome is not None:
        return race
    if race.until_green > 0:
        return _hold(race, controls, car, dt)
    gear = _gear(race, controls, car)
    segment = circuit.segment_at(race.distance)
    launching = race.launch_left > 0
    pulling_revs = race.revs if launching else _revs(car, gear, race.speed)
    force = _driving_force(
        car, gear, pulling_revs, race.speed, segment.gradient, controls
    )
    if off_the_road(race, circuit):
        force -= min(GRASS_DRAG * race.speed**2, MOST_GRASS_DRAG)
    braking = car.braking if controls.brake else 0
    speed = max(0.0, race.speed + (force / CAR_MASS - braking) * dt)
    road_revs = _revs(car, gear, speed)
    revs = _launch_revs(race, road_revs, dt) if launching else road_revs
    travelled = speed * dt
    distance = race.distance + travelled
    limit = circuit.width / 2 + OUTER_LIMIT
    steering = _steering(controls)
    sideways = _steering_speed(steering, car, speed) - _push(segment, car, speed)
    lateral = race.lateral + sideways * dt
    moved = replace(
        race,
        launch_left=max(0.0, race.launch_left - dt),
        clock=race.clock + dt,
        distance=distance % circuit.length,
        lateral=max(-limit, min(lateral, limit)),
        speed=speed,
        heading=race.heading + segment.curve * travelled,
        steering=steering,
        gear=gear,
        revs=revs,
        heat=_heat(race.heat, revs, car, dt),
    )
    moved = _check_stranded(moved, circuit, dt)
    if distance < circuit.length:
        return moved
    until_crossing = (circuit.length - race.distance) / travelled * dt
    return _cross_line(moved, to_lap_time(race.clock + until_crossing))


def _cross_line(race: Race, at: LapTime) -> Race:
    crossings = race.crossings + 1
    if crossings == 1:
        return replace(race, crossings=crossings)
    lap_time = at - race.lap_started
    return replace(
        race,
        crossings=crossings,
        lap_started=at,
        best_lap=lap_time if race.best_lap is None else min(lap_time, race.best_lap),
        outcome=RaceOutcome.FINISHED if crossings > race.lap_count else race.outcome,
    )


def _hold(race: Race, controls: Controls, car: CarSpec, dt: float) -> Race:
    if _throttle_on(controls):
        revs = min(race.revs + car.free_revs.rise * dt, car.highest_held_revs)
    else:
        revs = max(race.revs - car.free_revs.fall * dt, IDLE_REVS)
    return replace(
        race,
        until_green=max(0.0, race.until_green - dt),
        launch_left=car.launch_time,
        revs=revs,
        heat=_heat(race.heat, revs, car, dt),
    )


def off_the_road(race: Race, circuit: Circuit) -> bool:
    return abs(race.lateral) + CAR_WIDTH / 2 - TYRE_WIDTH > circuit.width / 2


def at_the_limit(race: Race, circuit: Circuit, car: CarSpec) -> bool:
    push = abs(_push(circuit.segment_at(race.distance), car, race.speed))
    most_held = _steering_speed(FASTEST_STEERING, car, race.speed)
    return push > AT_THE_LIMIT_FROM * most_held


def _check_stranded(race: Race, circuit: Circuit, dt: float) -> Race:
    timer = race.stranded_timer + dt if off_the_road(race, circuit) else 0
    outcome = RaceOutcome.STRANDED if timer > STRANDED_AFTER else None
    return replace(race, stranded_timer=timer, outcome=outcome)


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


def _driving_force(
    car: CarSpec,
    gear: int,
    revs: Revs,
    speed: float,
    gradient: float,
    controls: Controls,
) -> Newtons:
    if _throttle_on(controls):
        engine = car.torque_at(revs) * car.gearing(gear) / TYRE_RADIUS
    else:
        engine = -car.engine_braking * revs / car.max_revs
    hill = CAR_MASS * GRAVITY * math.sin(math.atan(gradient))
    return engine - car.drag * speed**2 - ROLLING_DRAG - hill


def _throttle_on(controls: Controls) -> bool:
    return controls.accelerate and not controls.brake


def _revs(car: CarSpec, gear: int, speed: float) -> Revs:
    wheel_revs = speed * 60 / (2 * math.pi * TYRE_RADIUS)
    return max(IDLE_REVS, wheel_revs * car.gearing(gear))


def _launch_revs(race: Race, road_revs: Revs, dt: float) -> Revs:
    blend = min(dt / race.launch_left, 1.0)
    return race.revs + (road_revs - race.revs) * blend


def _heat(heat: float, revs: Revs, car: CarSpec, dt: float) -> float:
    over = revs - car.redline
    change = over * HEATING_PER_REV if over > 0 else -COOLING
    return max(0.0, min(heat + change * dt, 1.0))


def _steering(controls: Controls) -> int:
    left = max(FASTEST_STEERING * controls.steer_left_fast, controls.steer_left_slow)
    right = max(FASTEST_STEERING * controls.steer_right_fast, controls.steer_right_slow)
    return right - left


def _steering_speed(steering: int, car: CarSpec, speed: float) -> float:
    rates = car.steering_rates
    rate = (0, rates.slow, rates.fast)[abs(steering)]
    built_up = max(LEAST_STEERING, min(speed / FULL_STEERING_SPEED, 1.0))
    return math.copysign(rate * built_up, steering)


def _push(segment: Segment, car: CarSpec, speed: float) -> float:
    return segment.curve * speed**2 / car.grip
