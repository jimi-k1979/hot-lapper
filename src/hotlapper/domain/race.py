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
    Hazard,
    HazardKind,
    Metres,
    Segment,
)
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.lap_time import LapTime, to_lap_time
from hotlapper.domain.pit_stop import PitStop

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
MPH_PER_METRE_PER_SECOND: Final = 3600 / 1609.344
PUNCTURED_TOP_SPEED: Final = 30 / MPH_PER_METRE_PER_SECOND
PUNCTURE_SLOWDOWN: Final = 10.0
WOBBLE: Final[Metres] = 0.7
WOBBLES_PER_SECOND: Final = 3.0
DEBRIS_TYRE_WEAR: Final = 0.1
OIL_GRIP: Final = 0.4
WATER_GRIP: Final = 0.85
WATER_DRAG: Final[Newtons] = 1500.0
CORNERING_WEAR: Final = 1.0
WORN_OUT_GRIP: Final = 0.7
BODY_DRAG: Final = 0.5
HOLED_TANK_BURN: Final = 2
HOLED_TANK_LEAK: Final = 1 / 300
ENGINE_WEAR: Final = 1 / 7200
TYRE_WEAR_CHANGED_OVER: Final = 0.2
WHOLE_WIDTH_HITS: Final = frozenset({HazardKind.DEBRIS, HazardKind.ROCKS})


class RaceOutcome(Enum):
    FINISHED = auto()
    BROKEN_DOWN = auto()
    WRECKED = auto()
    OUT_OF_FUEL = auto()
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
    punctured_for: float | None = None
    holed_tank: bool = False
    touching: frozenset[Hazard] = frozenset()
    pit_stop: PitStop | None = None

    @property
    def pitting(self) -> bool:
        return self.pit_stop is not None and not self.pit_stop.done

    @property
    def lap(self) -> int:
        return max(1, min(self.crossings, self.lap_count))

    @property
    def punctured(self) -> bool:
        return self.punctured_for is not None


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
    if race.pit_stop is not None and race.pitting:
        return _pit(race, race.pit_stop, car, dt)
    gear = _gear(race, controls, car)
    segment = circuit.segment_at(race.distance)
    under = _touching(race, circuit)
    launching = race.launch_left > 0
    pulling_revs = race.revs if launching else _revs(car, gear, race.speed)
    cut = race.punctured and race.speed > PUNCTURED_TOP_SPEED
    pedals = replace(controls, accelerate=False) if cut or race.fuel == 0 else controls
    force = _driving_force(
        car, gear, pulling_revs, race.speed, segment.gradient, pedals
    )
    force -= car.drag * BODY_DRAG * race.body_damage * race.speed**2
    if off_the_road(race, circuit):
        force -= min(GRASS_DRAG * race.speed**2, MOST_GRASS_DRAG)
    if any(hazard.kind is HazardKind.WATER for hazard in under):
        force -= WATER_DRAG
    braking = (car.braking if controls.brake else 0) + (PUNCTURE_SLOWDOWN if cut else 0)
    speed = max(0.0, race.speed + (force / CAR_MASS - braking) * dt)
    road_revs = _revs(car, gear, speed)
    revs = _launch_revs(race, road_revs, dt) if launching else road_revs
    travelled = speed * dt
    distance = race.distance + travelled
    limit = circuit.width / 2 + OUTER_LIMIT
    steering = _steering(controls)
    grip = _grip(car, race.tyre_wear, under)
    sideways = _steering_speed(steering, car, speed) - _push(segment, grip, speed)
    punctured_for = race.punctured_for
    wobble = 0.0
    if punctured_for is not None and speed > 0:
        wobble = _wobble(punctured_for + dt) - _wobble(punctured_for)
        punctured_for += dt
    lateral = race.lateral + sideways * dt + wobble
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
        fuel=_fuel(race, pedals, revs, car, dt),
        engine_wear=_engine_wear(race, car, dt),
        tyre_wear=_tyre_wear(race, car, segment, travelled),
        punctured_for=punctured_for,
    )
    moved = _puncture_worn_out_tyres(_hit_hazards(moved, circuit, car))
    moved = replace(moved, stranded_timer=_stranded_timer(moved, circuit, dt))
    if not _along_the_pit_area(moved, circuit):
        moved = replace(moved, pit_stop=None)
    elif moved.pit_stop is None and _stopped_in_the_pit_area(moved, circuit):
        moved = replace(moved, pit_stop=_pit_stop(moved))
    moved = replace(moved, outcome=_outcome(moved))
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


def _hit_hazards(race: Race, circuit: Circuit, car: CarSpec) -> Race:
    touching = _touching(race, circuit)
    for hazard in touching - race.touching:
        match hazard.kind:
            case HazardKind.GLASS if not race.punctured:
                race = replace(race, punctured_for=0)
            case HazardKind.DEBRIS:
                race = replace(
                    race,
                    tyre_wear=min(race.tyre_wear + DEBRIS_TYRE_WEAR, 1.0),
                    body_damage=min(race.body_damage + car.debris_body_damage, 1.0),
                )
            case HazardKind.ROCKS:
                race = replace(race, holed_tank=True)
    return replace(race, touching=touching)


def _puncture_worn_out_tyres(race: Race) -> Race:
    if race.tyre_wear >= 1 and not race.punctured:
        return replace(race, punctured_for=0)
    return race


def _touching(race: Race, circuit: Circuit) -> frozenset[Hazard]:
    return frozenset(hazard for hazard in circuit.hazards if _touches(race, hazard))


def _touches(race: Race, hazard: Hazard) -> bool:
    if not hazard.at <= race.distance < hazard.at + hazard.length:
        return False
    if hazard.kind in WHOLE_WIDTH_HITS:
        return _overlaps(race.lateral, CAR_WIDTH, hazard)
    track = CAR_WIDTH / 2 - TYRE_WIDTH / 2
    return any(
        _overlaps(race.lateral + side * track, TYRE_WIDTH, hazard) for side in (-1, 1)
    )


def _overlaps(centre: Metres, width: Metres, hazard: Hazard) -> bool:
    return abs(centre - hazard.across) < (width + hazard.width) / 2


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
        fuel=_fuel(race, controls, revs, car, dt),
        engine_wear=_engine_wear(race, car, dt),
    )


def _pit_stop(race: Race) -> PitStop:
    return PitStop(
        arriving_fuel=race.fuel,
        patch_tank=race.holed_tank,
        change_tyres=race.punctured or race.tyre_wear > TYRE_WEAR_CHANGED_OVER,
        arriving_body_damage=race.body_damage,
    )


def _pit(race: Race, stop: PitStop, car: CarSpec, dt: float) -> Race:
    stop = replace(stop, elapsed=stop.elapsed + dt)
    if stop.tyres_changed:
        race = replace(race, tyre_wear=0, punctured_for=None)
    race = replace(
        race,
        clock=race.clock + dt,
        revs=IDLE_REVS,
        heat=_heat(race.heat, IDLE_REVS, car, dt),
        engine_wear=_engine_wear(race, car, dt),
        fuel=stop.fuel,
        holed_tank=race.holed_tank and not stop.tank_patched,
        body_damage=stop.body_damage,
        pit_stop=stop,
    )
    return replace(race, outcome=_outcome(race))


def lights_on(until_green: float) -> int:
    if until_green <= 0:
        return RED_LIGHTS + 1
    return RED_LIGHTS + 1 - math.ceil(until_green / LIGHT_INTERVAL)


def off_the_road(race: Race, circuit: Circuit) -> bool:
    return abs(race.lateral) + CAR_WIDTH / 2 - TYRE_WIDTH > circuit.width / 2


def at_the_limit(race: Race, circuit: Circuit, car: CarSpec) -> bool:
    grip = _grip(car, race.tyre_wear, _touching(race, circuit))
    push = abs(_push(circuit.segment_at(race.distance), grip, race.speed))
    most_held = _steering_speed(FASTEST_STEERING, car, race.speed)
    return push > AT_THE_LIMIT_FROM * most_held


def _stopped_in_the_pit_area(race: Race, circuit: Circuit) -> bool:
    pit_area = circuit.pit_area
    across = race.lateral * pit_area.side.sign
    return race.speed == 0 and (
        CAR_WIDTH / 2 <= across <= circuit.width / 2 - CAR_WIDTH / 2
    )


def _along_the_pit_area(race: Race, circuit: Circuit) -> bool:
    pit_area = circuit.pit_area
    return pit_area.at <= race.distance < pit_area.at + pit_area.length


def _stranded_timer(race: Race, circuit: Circuit, dt: float) -> float:
    return race.stranded_timer + dt if off_the_road(race, circuit) else 0


def _outcome(race: Race) -> RaceOutcome | None:
    if race.engine_wear >= 1:
        return RaceOutcome.BROKEN_DOWN
    if race.body_damage >= 1:
        return RaceOutcome.WRECKED
    if race.stranded_timer > STRANDED_AFTER:
        return RaceOutcome.STRANDED
    if race.fuel == 0 and race.speed == 0 and not race.pitting:
        return RaceOutcome.OUT_OF_FUEL
    return None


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


def _fuel(race: Race, pedals: Controls, revs: Revs, car: CarSpec, dt: float) -> float:
    burn = car.fuel_burn * revs / car.max_revs if _throttle_on(pedals) else 0
    if race.holed_tank:
        burn = burn * HOLED_TANK_BURN + HOLED_TANK_LEAK
    return max(0.0, race.fuel - burn * dt)


def _engine_wear(race: Race, car: CarSpec, dt: float) -> float:
    wear = ENGINE_WEAR * (1 + car.heat_wear_factor * race.heat) * dt
    return min(race.engine_wear + wear, 1.0)


def _tyre_wear(race: Race, car: CarSpec, segment: Segment, travelled: Metres) -> float:
    cornering = abs(segment.curve) * race.speed**2 / GRAVITY
    wear = car.tyre_wear_per_km * travelled / 1000 * (1 + CORNERING_WEAR * cornering)
    return min(race.tyre_wear + wear, 1.0)


def worn_grip(car: CarSpec, tyre_wear: float) -> float:
    return car.grip * (1 - (1 - WORN_OUT_GRIP) * tyre_wear)


def _steering(controls: Controls) -> int:
    left = max(FASTEST_STEERING * controls.steer_left_fast, controls.steer_left_slow)
    right = max(FASTEST_STEERING * controls.steer_right_fast, controls.steer_right_slow)
    return right - left


def _steering_speed(steering: int, car: CarSpec, speed: float) -> float:
    rates = car.steering_rates
    rate = (0, rates.slow, rates.fast)[abs(steering)]
    built_up = max(LEAST_STEERING, min(speed / FULL_STEERING_SPEED, 1.0))
    return math.copysign(rate * built_up, steering)


def _push(segment: Segment, grip: float, speed: float) -> float:
    return segment.curve * speed**2 / grip


def _wobble(punctured_for: float) -> Metres:
    return WOBBLE * math.sin(2 * math.pi * WOBBLES_PER_SECOND * punctured_for)


def _grip(car: CarSpec, tyre_wear: float, under: frozenset[Hazard]) -> float:
    grip = worn_grip(car, tyre_wear)
    kinds = {hazard.kind for hazard in under}
    if HazardKind.OIL in kinds:
        return grip * OIL_GRIP
    if HazardKind.WATER in kinds:
        return grip * WATER_GRIP
    return grip
