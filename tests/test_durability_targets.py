from collections.abc import Mapping
from dataclasses import dataclass

import pytest

from hotlapper.adapters.circuit_loader import PACKAGED_CIRCUITS, load_circuit
from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER, CarSpec
from hotlapper.domain.circuit import Hazard, HazardKind
from hotlapper.domain.controls import Controls
from hotlapper.domain.race import Race, RaceOutcome, drive, start_race
from tests.autopilot import autopilot_laps
from tests.fakes import make_circuit

AUTOMATIC, BALANCED, FAST = CAR_ROSTER
WESTWOOD_AERODROME = load_circuit(PACKAGED_CIRCUITS / "westwood-aerodrome.toml")
LAP_KM = WESTWOOD_AERODROME.length / 1000
LONGEST_RACE_KM = 105
TANK_KM = 40
FLAT = make_circuit("Flat", 10_000)
IN_FIRST_GEAR = Controls(accelerate=True)
ONE_MINUTE = 60 * 60
DEBRIS_AT = 100
DEBRIS_TRACK = make_circuit(
    "Debris Park",
    hazards=[Hazard(kind=HazardKind.DEBRIS, at=DEBRIS_AT, across=0, length=5, width=4)],
)
MOST_HITS = 10
STEPS_PER_PASS = 3 * 60


@dataclass(frozen=True, slots=True)
class FlyingLap:
    start: Race
    end: Race

    @property
    def seconds(self) -> float:
        return self.end.clock - self.start.clock

    @property
    def fuel(self) -> float:
        return self.start.fuel - self.end.fuel

    @property
    def tyre_wear(self) -> float:
        return self.end.tyre_wear - self.start.tyre_wear

    @property
    def engine_wear(self) -> float:
        return self.end.engine_wear - self.start.engine_wear


@pytest.fixture(scope="module")
def flying_laps() -> Mapping[CarSpec, FlyingLap]:
    return {car: _flying_lap(car) for car in CAR_ROSTER}


def _flying_lap(car: CarSpec) -> FlyingLap:
    standing_start = start_race(WESTWOOD_AERODROME, lap_count=2)
    laps = autopilot_laps(standing_start, WESTWOOD_AERODROME, car)
    start = next(race for race in laps if race.crossings == 2)
    end = next(race for race in laps if race.crossings == 3)
    assert end.outcome is RaceOutcome.FINISHED
    return FlyingLap(start, end)


@pytest.mark.parametrize(("car", "km"), [(FAST, 50), (BALANCED, 80), (AUTOMATIC, 120)])
def test_tyre_life(
    flying_laps: Mapping[CarSpec, FlyingLap], car: CarSpec, km: float
) -> None:
    assert LAP_KM / flying_laps[car].tyre_wear == pytest.approx(km, rel=0.1)


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_no_breakdown_within_the_longest_race_below_the_redline(
    flying_laps: Mapping[CarSpec, FlyingLap], car: CarSpec
) -> None:
    lap = flying_laps[car]

    assert lap.end.heat == 0
    assert LAP_KM / lap.engine_wear > LONGEST_RACE_KM


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_a_full_tank_lasts_40_km(
    flying_laps: Mapping[CarSpec, FlyingLap], car: CarSpec
) -> None:
    assert LAP_KM / flying_laps[car].fuel == pytest.approx(TANK_KM, rel=0.1)


def test_the_fast_manual_burns_fuel_half_as_fast_again_as_the_automatic(
    flying_laps: Mapping[CarSpec, FlyingLap],
) -> None:
    fast, automatic = flying_laps[FAST], flying_laps[AUTOMATIC]
    burn_rate = (fast.fuel / fast.seconds) / (automatic.fuel / automatic.seconds)

    assert burn_rate == pytest.approx(1.5, rel=0.1)


def seconds_to_break_down(car: CarSpec) -> float:
    race = Race(distance=0)
    for step in range(1, ONE_MINUTE + 1):
        race = drive(race, IN_FIRST_GEAR, FLAT, car, STEP)
        if race.outcome is not None:
            assert race.outcome is RaceOutcome.BROKEN_DOWN
            return step * STEP
    pytest.fail("the engine never broke down")


@pytest.mark.parametrize(("car", "seconds"), [(FAST, 20), (BALANCED, 40)])
def test_a_manual_held_above_the_redline_breaks_down(
    car: CarSpec, seconds: float
) -> None:
    assert seconds_to_break_down(car) == pytest.approx(seconds, rel=0.1)


def test_the_automatic_held_flat_out_never_breaks_down() -> None:
    race = Race(distance=0)
    for _ in range(2 * ONE_MINUTE):
        race = drive(race, IN_FIRST_GEAR, FLAT, AUTOMATIC, STEP)

    assert race.outcome is None
    assert race.engine_wear < 0.1


def hits_to_wreck(car: CarSpec) -> int:
    damage = 0.0
    for hits in range(1, MOST_HITS + 1):
        race = Race(distance=DEBRIS_AT - 10, speed=10, body_damage=damage)
        for _ in range(STEPS_PER_PASS):
            race = drive(race, Controls(), DEBRIS_TRACK, car, STEP)
        assert race.body_damage > damage
        if race.outcome is RaceOutcome.WRECKED:
            return hits
        damage = race.body_damage
    pytest.fail("the car was never wrecked")


@pytest.mark.parametrize(("car", "hits"), [(FAST, 3), (BALANCED, 4), (AUTOMATIC, 6)])
def test_debris_hits_to_wrecked(car: CarSpec, hits: int) -> None:
    assert hits_to_wreck(car) == hits
