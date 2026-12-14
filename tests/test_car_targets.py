from collections.abc import Iterator
from itertools import takewhile

import pytest

from hotlapper.adapters.circuit_loader import PACKAGED_CIRCUITS, load_circuit
from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER, CarSpec
from hotlapper.domain.circuit import Circuit
from hotlapper.domain.cockpit import FULL_SCALE_MPH
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.lap_time import LapTime, to_lap_time
from hotlapper.domain.race import (
    MPH_PER_METRE_PER_SECOND,
    Race,
    drive,
    start_race,
)
from hotlapper.domain.road import road_height
from tests.autopilot import autopilot_laps, flying_lap
from tests.fakes import make_circuit

AUTOMATIC, BALANCED, FAST = CAR_ROSTER
FLAT = make_circuit("Flat", 10_000)
CHANGE_UP_AT = 0.98
LONG_ENOUGH_TO_REACH_TOP_SPEED = 120 * 60
WESTWOOD_AERODROME = load_circuit(PACKAGED_CIRCUITS / "westwood-aerodrome.toml")
HARROWMERE = load_circuit(PACKAGED_CIRCUITS / "harrowmere.toml")
HARTSMOOR_CHASE = load_circuit(PACKAGED_CIRCUITS / "hartsmoor-chase.toml")
HARTSMOOR_LONG_STRAIGHT = range(2550, 3620)


def flat_out(car: CarSpec) -> Iterator[Race]:
    race = Race(distance=0)
    for _ in range(LONG_ENOUGH_TO_REACH_TOP_SPEED):
        change_up = race.revs > car.redline * CHANGE_UP_AT
        commands = (Command.GEAR_UP,) if change_up else ()
        controls = Controls(accelerate=True, commands=commands)
        race = drive(race, controls, FLAT, car, STEP)
        yield race


def mph(race: Race) -> float:
    return race.speed * MPH_PER_METRE_PER_SECOND


@pytest.mark.parametrize(
    ("car", "target"), [(FAST, 190), (BALANCED, 185), (AUTOMATIC, 170)]
)
def test_top_speed(car: CarSpec, target: float) -> None:
    *_, earlier, last = flat_out(car)

    assert mph(last) == pytest.approx(mph(earlier), abs=0.001)
    assert mph(last) == pytest.approx(target, abs=5)
    assert mph(last) <= FULL_SCALE_MPH


@pytest.mark.parametrize(
    ("car", "target"), [(FAST, 4), (BALANCED, 5.5), (AUTOMATIC, 8)]
)
def test_seconds_from_0_to_100_mph(car: CarSpec, target: float) -> None:
    steps = next(n for n, race in enumerate(flat_out(car), 1) if mph(race) >= 100)

    assert steps * STEP == pytest.approx(target, abs=0.5)


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_a_car_changed_up_in_time_reaches_top_speed_in_top_without_heating(
    car: CarSpec,
) -> None:
    races = list(flat_out(car))

    assert races[-1].gear == len(car.ratios)
    assert all(race.heat == 0 for race in races)


def flying_lap_time(circuit: Circuit, car: CarSpec) -> LapTime:
    flying_start, finished = flying_lap(circuit, car)
    return finished.lap_started - flying_start.lap_started


def lap_time(minutes_and_seconds: str) -> LapTime:
    minutes, seconds = minutes_and_seconds.split(":")
    return to_lap_time(int(minutes) * 60 + int(seconds))


@pytest.mark.parametrize(
    ("car", "quickest", "slowest"),
    [(FAST, "1:08", "1:12"), (BALANCED, "1:15", "1:19"), (AUTOMATIC, "1:33", "1:37")],
)
def test_ideal_flying_lap_of_westwood_aerodrome(
    car: CarSpec, quickest: str, slowest: str
) -> None:
    assert (
        lap_time(quickest)
        <= flying_lap_time(WESTWOOD_AERODROME, car)
        <= lap_time(slowest)
    )


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_an_ideal_flying_lap_takes_longer_at_harrowmere_than_at_westwood(
    car: CarSpec,
) -> None:
    assert flying_lap_time(HARROWMERE, car) > flying_lap_time(WESTWOOD_AERODROME, car)


def test_the_fast_manual_reaches_top_speed_down_hartsmoor_chases_long_straight() -> (
    None
):
    *_, flat_top = flat_out(FAST)
    standing_start = start_race(HARTSMOOR_CHASE, lap_count=1)
    lap = autopilot_laps(standing_start, HARTSMOOR_CHASE, FAST)
    straight = [
        race
        for race in takewhile(lambda race: race.outcome is None, lap)
        if int(race.distance) in HARTSMOOR_LONG_STRAIGHT
    ]

    first, last = straight[0].distance, straight[-1].distance
    descent = road_height(HARTSMOOR_CHASE, first) - road_height(HARTSMOOR_CHASE, last)
    fastest = max(mph(race) for race in straight)

    assert descent > 30
    assert mph(flat_top) <= fastest <= FULL_SCALE_MPH
