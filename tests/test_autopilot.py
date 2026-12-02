import math
from itertools import islice, pairwise

import pytest

from hotlapper.domain.car import CAR_ROSTER, CarSpec
from hotlapper.domain.circuit import Corner, Side, Straight
from hotlapper.domain.race import Race
from tests.autopilot import autopilot_laps
from tests.fakes import make_circuit

_, BALANCED, FAST = CAR_ROSTER
TEN_SECONDS = 10 * 60
HALF_A_MINUTE = 30 * 60
FLAT = make_circuit("Flat", 10_000)
HAIRPIN = Corner(turn=Side.RIGHT, radius=40, enter=20, hold=60, leave=20)
TIGHT_AFTER_A_STRAIGHT = make_circuit(
    "Hairpin", sections=[Straight(length=900), HAIRPIN, Straight(length=100)]
)
HAIRPIN_HOLD_STARTS = 900 + HAIRPIN.enter


def drive_for(steps: int, race: Race) -> list[Race]:
    return list(islice(autopilot_laps(race, TIGHT_AFTER_A_STRAIGHT, BALANCED), steps))


def test_holds_the_centre_line_through_a_corner() -> None:
    races = drive_for(TEN_SECONDS, Race(distance=850, speed=20))

    assert all(race.lateral == pytest.approx(0, abs=0.2) for race in races)


def cornering_limit(radius: float) -> float:
    return math.sqrt(BALANCED.steering_rates.fast * BALANCED.grip * radius)


def in_the_hairpin(race: Race) -> bool:
    return HAIRPIN_HOLD_STARTS <= race.distance < HAIRPIN_HOLD_STARTS + HAIRPIN.hold


def test_takes_a_corner_near_but_under_its_cornering_limit() -> None:
    limit = cornering_limit(HAIRPIN.radius)
    races = drive_for(
        TEN_SECONDS, Race(distance=HAIRPIN_HOLD_STARTS, speed=0.9 * limit)
    )

    speeds = [race.speed for race in races if in_the_hairpin(race)]
    assert speeds
    assert all(0.85 * limit < speed < limit for speed in speeds)


def test_brakes_early_enough_to_meet_a_corner_from_full_speed() -> None:
    races = drive_for(TEN_SECONDS, Race(distance=600, speed=75))
    limit = cornering_limit(HAIRPIN.radius)

    speeds = [race.speed for race in races if in_the_hairpin(race)]
    assert speeds
    assert all(speed < limit for speed in speeds)
    assert all(race.lateral == pytest.approx(0, abs=0.2) for race in races)


@pytest.mark.parametrize("car", [BALANCED, FAST], ids=lambda car: car.name)
def test_changes_up_just_under_the_redline_without_heating(car: CarSpec) -> None:
    races = list(islice(autopilot_laps(Race(distance=0), FLAT, car), HALF_A_MINUTE))

    changes = [before for before, after in pairwise(races) if after.gear > before.gear]
    assert races[-1].gear == len(car.ratios)
    assert len(changes) == len(car.ratios) - 1
    assert all(0.97 * car.redline < race.revs <= car.redline for race in changes)
    assert all(race.heat == 0 for race in races)


def test_changes_down_while_braking_for_a_corner() -> None:
    races = drive_for(TEN_SECONDS, Race(distance=600, speed=75, gear=5))

    in_the_corner = [race for race in races if in_the_hairpin(race)]
    assert all(race.gear < 5 for race in in_the_corner)
    assert all(race.revs <= BALANCED.redline for race in races)
