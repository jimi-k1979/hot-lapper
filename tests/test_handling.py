from dataclasses import replace

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER, CarSpec, SteeringRates
from hotlapper.domain.circuit import Circuit, Corner, Side
from hotlapper.domain.cockpit import MPH_PER_METRE_PER_SECOND
from hotlapper.domain.controls import Controls
from hotlapper.domain.race import (
    Race,
    RaceOutcome,
    at_the_limit,
    drive,
    off_the_road,
)
from tests.fakes import make_circuit

AUTOMATIC, BALANCED, FAST = CAR_ROSTER
CAR = replace(BALANCED, steering_rates=SteeringRates(slow=3, fast=7), grip=4)
FLAT = make_circuit("Flat", 10_000)


def cornering(turn: Side, radius: float = 100) -> Circuit:
    corner = Corner(turn=turn, radius=radius, enter=5, hold=990, leave=5)
    return make_circuit("Corner", sections=[corner])


LEFT_HANDER = cornering(Side.LEFT)
RIGHT_HANDER = cornering(Side.RIGHT)
IN_THE_CORNER = 500
COAST = Controls()
THROTTLE = Controls(accelerate=True)
# The 10 m road ends at 5 m: a 2 m car with 0.4 m tyres is off it past 4.4 m.
JUST_ON, JUST_OFF = 4.39, 4.41
FURTHEST_LATERAL = 11
FIVE_SECONDS = 5 * 60
SLOW_LEFT = Controls(steer_left_slow=True)
FAST_LEFT = Controls(steer_left_fast=True)
SLOW_RIGHT = Controls(steer_right_slow=True)
FAST_RIGHT = Controls(steer_right_fast=True)


def sideways_speed(controls: Controls, speed: float) -> float:
    return (
        drive(Race(distance=0, speed=speed), controls, FLAT, CAR, STEP).lateral / STEP
    )


@pytest.mark.parametrize(
    ("controls", "expected"),
    [
        (FAST_LEFT, -7),
        (SLOW_LEFT, -3),
        (COAST, 0),
        (SLOW_RIGHT, 3),
        (FAST_RIGHT, 7),
    ],
)
@pytest.mark.parametrize("speed", [20, 80])
def test_at_speed_each_steering_key_gives_its_full_rate_and_no_more(
    controls: Controls, expected: float, speed: float
) -> None:
    assert sideways_speed(controls, speed) == pytest.approx(expected)


@pytest.mark.parametrize("controls", [SLOW_RIGHT, FAST_RIGHT])
def test_steering_grows_with_road_speed(controls: Controls) -> None:
    standing, slow, faster, full = (
        sideways_speed(controls, speed) for speed in (0, 4, 8, 20)
    )

    assert 0 < standing < slow < faster < full


def test_a_standing_car_can_only_edge_sideways() -> None:
    assert 0 < sideways_speed(FAST_RIGHT, 0) < sideways_speed(FAST_RIGHT, 20) / 5


def test_steering_stops_as_soon_as_the_key_is_released() -> None:
    steered = drive(Race(distance=0, speed=30), FAST_RIGHT, FLAT, CAR, STEP)
    released = drive(steered, COAST, FLAT, CAR, STEP)

    assert released.lateral == steered.lateral > 0


def push(speed: float, circuit: Circuit = RIGHT_HANDER, car: CarSpec = CAR) -> float:
    entering = Race(distance=IN_THE_CORNER, speed=speed)
    return drive(entering, COAST, circuit, car, 1e-6).lateral / 1e-6


def test_a_corner_pushes_the_car_out_by_its_curve_and_speed_over_grip() -> None:
    # 20 m/s round 100 m is 4 m/s², which a grip of 4 turns into 1 m/s.
    assert push(20, RIGHT_HANDER) == pytest.approx(-1, rel=1e-3)
    assert push(20, LEFT_HANDER) == pytest.approx(1, rel=1e-3)


def test_the_push_grows_with_the_square_of_speed() -> None:
    assert push(40) == pytest.approx(4 * push(20), rel=1e-3)


def test_a_tighter_corner_pushes_harder() -> None:
    assert push(20, cornering(Side.RIGHT, radius=50)) == pytest.approx(
        2 * push(20), rel=1e-3
    )


def test_a_straight_does_not_push() -> None:
    assert push(80, FLAT) == 0


def test_steering_and_the_push_add_up_with_no_slide() -> None:
    entering = Race(distance=IN_THE_CORNER, speed=20)
    race = drive(entering, SLOW_RIGHT, RIGHT_HANDER, CAR, 1e-6)

    assert race.lateral / 1e-6 == pytest.approx(3 - 1, rel=1e-3)


def test_the_faster_manual_grips_best_and_the_automatic_least() -> None:
    automatic, balanced, fast = (abs(push(30, car=car)) for car in CAR_ROSTER)

    assert fast < balanced < automatic


@pytest.mark.parametrize("circuit", [LEFT_HANDER, RIGHT_HANDER])
def test_the_car_is_at_the_limit_before_the_push_beats_its_steering(
    circuit: Circuit,
) -> None:
    def limit(speed: float) -> bool:
        return at_the_limit(Race(IN_THE_CORNER, speed=speed), circuit, CAR)

    # Full steering of 7 m/s holds a push of v² / 400, so up to 52.9 m/s.
    assert not limit(0)
    assert not limit(30)
    assert limit(52.8)
    assert limit(70)


def test_the_car_is_never_at_the_limit_on_a_straight() -> None:
    assert not at_the_limit(Race(distance=0, speed=90), FLAT, CAR)


@pytest.mark.parametrize("side", [-1, 1])
def test_the_car_is_off_the_road_once_a_whole_tyre_is_past_the_edge(side: int) -> None:
    assert not off_the_road(Race(distance=0), FLAT)
    assert not off_the_road(Race(distance=0, lateral=side * JUST_ON), FLAT)
    assert off_the_road(Race(distance=0, lateral=side * JUST_OFF), FLAT)


@pytest.mark.parametrize("speed", [30, 80])
def test_going_off_the_road_slows_the_car_heavily(speed: float) -> None:
    def slowing(lateral: float) -> float:
        race = Race(distance=0, lateral=lateral, speed=speed, gear=3)
        return (speed - drive(race, COAST, FLAT, CAR, STEP).speed) / STEP

    assert slowing(JUST_OFF) - slowing(JUST_ON) > 10


@pytest.mark.parametrize("start_speed", [0, 60])
@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_flat_out_in_first_off_the_road_the_car_settles_at_roughly_30_to_40_mph(
    car: CarSpec, start_speed: float
) -> None:
    race = Race(distance=0, speed=start_speed)
    for _ in range(20 * 60):
        race = replace(race, lateral=8, stranded_timer=0)
        race = drive(race, THROTTLE, FLAT, car, STEP)

    assert 29 <= race.speed * MPH_PER_METRE_PER_SECOND <= 41


@pytest.mark.parametrize(
    ("controls", "side"), [(FAST_LEFT, -1), (FAST_RIGHT, 1), (COAST, -1)]
)
def test_the_car_cannot_pass_the_outer_limit(controls: Controls, side: int) -> None:
    race = Race(distance=IN_THE_CORNER, lateral=side * 10.99, speed=60)
    race = drive(race, controls, FLAT if controls != COAST else RIGHT_HANDER, CAR, STEP)

    assert race.lateral == side * FURTHEST_LATERAL


def test_the_car_can_steer_back_from_the_outer_limit() -> None:
    race = Race(distance=0, lateral=FURTHEST_LATERAL, speed=20)

    assert drive(race, FAST_LEFT, FLAT, CAR, STEP).lateral < FURTHEST_LATERAL


def test_the_stranded_timer_counts_time_off_the_road_even_when_stopped() -> None:
    race = Race(distance=0, lateral=8)
    for _ in range(90):
        race = drive(race, COAST, FLAT, CAR, STEP)

    assert race.stranded_timer == pytest.approx(1.5)


def test_the_stranded_timer_stays_at_zero_on_the_road() -> None:
    race = drive(Race(distance=0, lateral=JUST_ON), COAST, FLAT, CAR, STEP)

    assert race.stranded_timer == 0


def test_the_stranded_timer_resets_the_moment_the_car_is_back_on() -> None:
    race = Race(distance=0, lateral=JUST_OFF, speed=20, stranded_timer=4.99)
    back_on = drive(race, FAST_LEFT, FLAT, CAR, STEP)

    assert not off_the_road(back_on, FLAT)
    assert back_on.stranded_timer == 0
    assert back_on.outcome is None


def test_more_than_five_seconds_off_the_road_ends_the_race_as_stranded() -> None:
    race = Race(distance=0, lateral=8)
    for _ in range(FIVE_SECONDS):
        race = drive(race, COAST, FLAT, CAR, STEP)
    assert race.outcome is None

    race = drive(race, COAST, FLAT, CAR, STEP)
    assert race.outcome is RaceOutcome.STRANDED


def test_nothing_moves_once_the_race_has_ended() -> None:
    ended = Race(distance=0, lateral=8, speed=20, outcome=RaceOutcome.STRANDED)

    assert drive(ended, FAST_LEFT, FLAT, CAR, STEP) == ended
