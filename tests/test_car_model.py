import math
from dataclasses import replace

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER, CarSpec, ShiftPoints
from hotlapper.domain.circuit import Circuit, Straight
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.race import IDLE_REVS, Race, drive
from tests.fakes import make_circuit

AUTOMATIC, BALANCED, FAST = CAR_ROSTER
FLAT = make_circuit("Flat", 10_000)
HILL = make_circuit(
    "Hill", sections=[Straight(1000, climb=50), Straight(1000, climb=-50)]
)
UPHILL, DOWNHILL = 502, 1502
ONE_SECOND = 60
COAST = Controls()
THROTTLE = Controls(accelerate=True)
BRAKE = Controls(brake=True)
GEAR_DOWN = Controls(commands=(Command.GEAR_DOWN,))
GEAR_UP = Controls(commands=(Command.GEAR_UP,))


def test_changing_down_in_first_does_nothing() -> None:
    race = drive(Race(distance=0, gear=1), GEAR_DOWN, FLAT, BALANCED, STEP)

    assert race.gear == 1


def test_changing_up_in_top_does_nothing() -> None:
    top = len(BALANCED.ratios)
    race = drive(Race(distance=0, gear=top), GEAR_UP, FLAT, BALANCED, STEP)

    assert race.gear == top


@pytest.mark.parametrize("gear", [1, 3, 5])
def test_a_standing_car_idles_in_any_gear(gear: int) -> None:
    race = drive(Race(distance=0, gear=gear), COAST, FLAT, BALANCED, STEP)

    assert race.speed == 0
    assert race.revs == IDLE_REVS


def test_revs_follow_road_speed_through_the_gearing() -> None:
    car = replace(BALANCED, ratios=(3.0, 2.0), final_drive=4.0)
    moving = Race(distance=0, speed=20, gear=2)
    race = drive(moving, COAST, FLAT, car, STEP)

    wheel_turns_a_minute = race.speed * 60 / (2 * math.pi * 0.33)
    assert race.revs == pytest.approx(wheel_turns_a_minute * 8)


def test_a_gear_change_takes_hold_at_once() -> None:
    car = replace(BALANCED, ratios=(3.0, 2.0), final_drive=4.0)
    moving = Race(distance=0, speed=20, gear=2)
    second = drive(moving, COAST, FLAT, car, STEP)
    first = drive(second, GEAR_DOWN, FLAT, car, STEP)

    assert first.gear == 1
    assert first.revs / first.speed == pytest.approx(1.5 * second.revs / second.speed)


def test_the_driving_force_is_the_engine_less_the_drags() -> None:
    car = replace(
        BALANCED,
        torque_curve=((0, 200), (4000, 200), (8000, 0)),
        ratios=(3.0, 2.0),
        final_drive=4.0,
        drag=0.5,
    )
    race = drive(Race(distance=0, speed=20, gear=2), THROTTLE, FLAT, car, STEP)

    # 20 m/s in second is 4,630 rpm, where the curve gives 168.5 Nm.
    engine = 168.5 * 8 / 0.33
    drags = 0.5 * 20**2 + 100
    assert (race.speed - 20) / STEP == pytest.approx((engine - drags) / 600, rel=1e-3)


@pytest.mark.parametrize("over", [0, 2000])
def test_the_engine_gives_no_drive_from_max_revs_up(over: float) -> None:
    car = FAST
    revs_per_speed = 60 / (2 * math.pi * 0.33) * car.ratios[0] * car.final_drive
    speed = (car.max_revs + over) / revs_per_speed
    race = drive(Race(distance=0, speed=speed), THROTTLE, FLAT, car, STEP)

    drags = car.drag * speed**2 + 100
    assert (speed - race.speed) / STEP == pytest.approx(drags / 600)


def test_engine_braking_slows_the_car_more_at_higher_revs() -> None:
    def slowing(gear: int) -> float:
        moving = Race(distance=0, speed=30, gear=gear)
        return 30 - drive(moving, COAST, FLAT, BALANCED, STEP).speed

    assert slowing(1) > slowing(2) > slowing(3)


def test_there_is_no_engine_braking_with_the_throttle_on() -> None:
    def speed(engine_braking: float, controls: Controls) -> float:
        car = replace(BALANCED, engine_braking=engine_braking)
        return drive(Race(distance=0, speed=30), controls, FLAT, car, STEP).speed

    assert speed(0, THROTTLE) == speed(5000, THROTTLE)
    assert speed(0, COAST) > speed(5000, COAST)


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_the_brake_adds_the_cars_fixed_braking(car: CarSpec) -> None:
    moving = Race(distance=0, speed=30, gear=2)
    coasting = drive(moving, COAST, FLAT, car, STEP)
    braking = drive(moving, BRAKE, FLAT, car, STEP)

    assert (coasting.speed - braking.speed) / STEP == pytest.approx(car.braking)


def test_the_brake_wins_over_the_accelerator() -> None:
    moving = Race(distance=0, speed=30, gear=2)
    both = Controls(accelerate=True, brake=True)

    assert drive(moving, both, FLAT, FAST, STEP) == drive(
        moving, BRAKE, FLAT, FAST, STEP
    )


def test_the_faster_cars_brake_harder() -> None:
    assert FAST.braking > BALANCED.braking > AUTOMATIC.braking


@pytest.mark.parametrize("controls", [THROTTLE, COAST, BRAKE])
def test_gravity_slows_the_car_uphill_and_speeds_it_up_downhill(
    controls: Controls,
) -> None:
    def gain(circuit: Circuit, distance: float) -> float:
        moving = Race(distance=distance, speed=30, gear=2)
        return (drive(moving, controls, circuit, BALANCED, STEP).speed - 30) / STEP

    flat_gain = gain(FLAT, 0)

    # Halfway along, the eased 50 m climb is 7.5%: 9.81 * sin(atan(0.075)) = 0.734.
    assert gain(HILL, UPHILL) - flat_gain == pytest.approx(-0.734, abs=0.001)
    assert gain(HILL, DOWNHILL) - flat_gain == pytest.approx(0.734, abs=0.001)


@pytest.mark.parametrize("controls", [COAST, BRAKE])
@pytest.mark.parametrize("speed", [0, 0.001])
def test_the_car_never_rolls_backwards(controls: Controls, speed: float) -> None:
    race = drive(Race(distance=UPHILL, speed=speed), controls, HILL, BALANCED, STEP)

    assert race.speed == 0
    assert race.distance == UPHILL


def test_every_car_can_pull_away_uphill() -> None:
    for car in CAR_ROSTER:
        race = drive(Race(distance=UPHILL), THROTTLE, HILL, car, STEP)
        assert race.speed > 0


def heat_gained(over_redline: float, heat: float = 0.5) -> float:
    revs_per_speed = 60 / (2 * math.pi * 0.33) * FAST.ratios[0] * FAST.final_drive
    speed = (FAST.redline + over_redline) / revs_per_speed
    race = drive(Race(distance=0, speed=speed, heat=heat), COAST, FLAT, FAST, 1e-6)
    return (race.heat - heat) / 1e-6


def test_engine_heat_rises_in_proportion_to_the_revs_over_the_redline() -> None:
    assert heat_gained(500) > 0
    assert heat_gained(2000) == pytest.approx(4 * heat_gained(500), rel=1e-3)


def test_the_engine_cools_slowly_at_or_below_the_redline() -> None:
    assert heat_gained(0) < 0
    assert heat_gained(0) == pytest.approx(heat_gained(-5000))
    assert abs(heat_gained(0)) < heat_gained(1000)


def test_engine_heat_stays_between_cold_and_fully_overheated() -> None:
    cold = drive(Race(distance=0), COAST, FLAT, FAST, STEP)
    over_revved = Race(distance=0, speed=80, heat=1)

    assert cold.heat == 0
    assert drive(over_revved, COAST, FLAT, FAST, STEP).heat == 1


def test_changing_down_at_speed_takes_the_revs_past_max_and_heats_the_engine() -> None:
    race = Race(distance=0, speed=60, gear=3)
    race = drive(race, GEAR_DOWN, FLAT, FAST, STEP)
    race = drive(race, GEAR_DOWN, FLAT, FAST, STEP)

    assert race.revs > FAST.max_revs
    assert race.heat > 0


def automatic_gear(revs: float, gear: int) -> int:
    car = replace(
        AUTOMATIC,
        shift_points=ShiftPoints(up=6000, down=3000),
        ratios=(3.0, 1.0),
        final_drive=4.0,
    )
    speed = revs / (60 / (2 * math.pi * 0.33) * car.ratios[gear - 1] * 4)
    moving = Race(distance=0, speed=speed, gear=gear)
    return drive(moving, THROTTLE, FLAT, car, STEP).gear


@pytest.mark.parametrize(
    ("revs", "gear", "expected"),
    [
        pytest.param(5900, 1, 1, id="holds first below the up point"),
        pytest.param(6100, 1, 2, id="changes up past the up point"),
        pytest.param(6100, 2, 2, id="has nothing above top"),
        pytest.param(3100, 2, 2, id="holds top above the down point"),
        pytest.param(2500, 2, 2, id="holds top when first would pass the up point"),
        pytest.param(1900, 2, 1, id="changes down when first stays below it"),
        pytest.param(1600, 1, 1, id="has nothing below first"),
    ],
)
def test_the_automatic_changes_gear_by_its_revs(
    revs: float, gear: int, expected: int
) -> None:
    assert automatic_gear(revs, gear) == expected


@pytest.mark.parametrize("controls", [GEAR_DOWN, GEAR_UP])
@pytest.mark.parametrize("speed", [0, 30])
def test_the_automatic_ignores_the_gear_keys(controls: Controls, speed: float) -> None:
    race = Race(distance=0, speed=speed, gear=2)
    without_keys = replace(controls, commands=())

    assert drive(race, controls, FLAT, AUTOMATIC, STEP) == drive(
        race, without_keys, FLAT, AUTOMATIC, STEP
    )


def test_the_automatic_changes_up_below_the_redline() -> None:
    assert AUTOMATIC.shift_points is not None
    assert AUTOMATIC.shift_points.up < AUTOMATIC.redline


def test_the_automatic_does_not_hunt_between_gears() -> None:
    race = Race(distance=0)
    gears = [race.gear]
    for _ in range(60 * ONE_SECOND):
        race = drive(race, THROTTLE, FLAT, AUTOMATIC, STEP)
        gears.append(race.gear)

    assert gears == sorted(gears)
    assert gears[-1] == len(AUTOMATIC.ratios)


def test_the_automatic_never_heats_even_flat_out_down_the_steepest_hill() -> None:
    steepest = make_circuit(
        "Steep", sections=[Straight(6000, climb=-399), Straight(6000, climb=399)]
    )
    race = Race(distance=0)
    for _ in range(5 * 60 * ONE_SECOND):
        race = drive(race, THROTTLE, steepest, AUTOMATIC, STEP)
        assert race.heat == 0
        assert race.revs <= AUTOMATIC.redline
