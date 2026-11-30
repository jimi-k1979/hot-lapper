from collections.abc import Iterator

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER, CarSpec
from hotlapper.domain.cockpit import FULL_SCALE_MPH, MPH_PER_METRE_PER_SECOND
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.race import Race, drive
from tests.fakes import make_circuit

AUTOMATIC, BALANCED, FAST = CAR_ROSTER
FLAT = make_circuit("Flat", 10_000)
CHANGE_UP_AT = 0.98
LONG_ENOUGH_TO_REACH_TOP_SPEED = 120 * 60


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
