from dataclasses import replace

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.circuit import Circuit, Corner, Side
from hotlapper.domain.controls import Controls
from hotlapper.domain.race import Race, RaceOutcome, drive
from tests.fakes import make_circuit

_, BALANCED, _ = CAR_ROSTER
COAST = Controls()
THROTTLE = Controls(accelerate=True)
ONE_SECOND = 60
LONG_STRAIGHT = make_circuit("Long", 10_000)
LONG_CORNER = make_circuit(
    "Corner", sections=[Corner(turn=Side.RIGHT, radius=100, enter=5, hold=990, leave=5)]
)
CRUISING = Race(distance=0, speed=30)
IN_THE_CORNER = Race(distance=500, speed=30)


def drive_for(
    race: Race,
    steps: int,
    controls: Controls = COAST,
    circuit: Circuit = LONG_STRAIGHT,
) -> Race:
    for _ in range(steps):
        race = drive(race, controls, circuit, BALANCED, STEP)
    return race


def test_the_engine_wears_as_it_runs() -> None:
    assert drive_for(CRUISING, ONE_SECOND).engine_wear > 0


def test_a_hot_engine_wears_much_faster_than_a_cool_one() -> None:
    cool = drive_for(CRUISING, 1)
    hot = drive_for(replace(CRUISING, heat=1), 1)

    assert hot.engine_wear > 10 * cool.engine_wear


def test_a_worn_out_engine_breaks_down() -> None:
    race = drive_for(replace(CRUISING, engine_wear=0.9999), ONE_SECOND)

    assert race.engine_wear == 1
    assert race.outcome is RaceOutcome.BROKEN_DOWN


def test_a_broken_down_car_goes_no_further() -> None:
    broken = drive_for(replace(CRUISING, engine_wear=0.9999), ONE_SECOND)

    assert drive_for(broken, ONE_SECOND, THROTTLE) == broken


def test_tyres_wear_with_distance() -> None:
    gentle = drive_for(replace(CRUISING, speed=10), ONE_SECOND)
    quicker = drive_for(CRUISING, ONE_SECOND)

    assert 0 < gentle.tyre_wear < quicker.tyre_wear


def test_hard_cornering_wears_the_tyres_faster() -> None:
    straight = drive_for(CRUISING, ONE_SECOND)
    cornering = drive_for(IN_THE_CORNER, ONE_SECOND, circuit=LONG_CORNER)

    assert cornering.distance - IN_THE_CORNER.distance == pytest.approx(
        straight.distance - CRUISING.distance, rel=0.01
    )
    assert cornering.tyre_wear > 1.5 * straight.tyre_wear


def push_in_one_step(tyre_wear: float) -> float:
    race = replace(IN_THE_CORNER, tyre_wear=tyre_wear)
    return abs(drive_for(race, 1, circuit=LONG_CORNER).lateral)


def test_fully_worn_tyres_grip_about_70_percent_as_well() -> None:
    assert push_in_one_step(0) / push_in_one_step(0.999) == pytest.approx(0.7, abs=0.01)


def test_tyres_worn_right_through_puncture() -> None:
    race = drive_for(replace(CRUISING, tyre_wear=0.9999), ONE_SECOND)

    assert race.tyre_wear == 1
    assert race.punctured


def test_body_damage_adds_drag() -> None:
    undamaged = drive_for(CRUISING, ONE_SECOND)
    damaged = drive_for(replace(CRUISING, body_damage=0.5), ONE_SECOND)

    assert damaged.speed < undamaged.speed


def fuel_used(race: Race, controls: Controls, steps: int = ONE_SECOND) -> float:
    return race.fuel - drive_for(race, steps, controls).fuel


def test_a_race_starts_with_a_full_tank() -> None:
    assert CRUISING.fuel == 1


def test_fuel_is_used_only_on_the_throttle() -> None:
    assert fuel_used(CRUISING, THROTTLE) > 0
    assert fuel_used(CRUISING, COAST) == 0


def test_higher_revs_use_more_fuel() -> None:
    low_revs = replace(CRUISING, gear=4)
    high_revs = replace(CRUISING, gear=2)

    assert fuel_used(high_revs, THROTTLE, 1) > fuel_used(low_revs, THROTTLE, 1)


def test_a_holed_tank_uses_twice_the_fuel_and_leaks() -> None:
    holed = replace(CRUISING, holed_tank=True)
    leak = fuel_used(holed, COAST, 1)

    assert leak > 0
    assert fuel_used(holed, THROTTLE, 1) == pytest.approx(
        2 * fuel_used(CRUISING, THROTTLE, 1) + leak
    )


def test_the_tank_never_goes_below_empty() -> None:
    nearly_dry = replace(CRUISING, fuel=0.0001, holed_tank=True)

    assert drive_for(nearly_dry, ONE_SECOND, THROTTLE).fuel == 0


def test_an_empty_car_coasts() -> None:
    dry = replace(CRUISING, fuel=0)

    assert drive_for(dry, ONE_SECOND, THROTTLE) == drive_for(dry, ONE_SECOND, COAST)


def test_an_empty_car_runs_out_of_fuel_when_it_rolls_to_a_stop() -> None:
    race = replace(CRUISING, fuel=0)
    for _ in range(60 * ONE_SECOND):
        race = drive(race, THROTTLE, LONG_STRAIGHT, BALANCED, STEP)
        if race.outcome is not None:
            break

    assert race.speed == 0
    assert race.outcome is RaceOutcome.OUT_OF_FUEL


def test_an_empty_car_that_coasts_over_the_line_on_the_last_lap_finishes() -> None:
    short = make_circuit("Short", 200)
    race = Race(distance=150, speed=30, fuel=0, crossings=2, lap_count=1)
    for _ in range(60 * ONE_SECOND):
        race = drive(race, THROTTLE, short, BALANCED, STEP)
        if race.outcome is not None:
            break

    assert race.outcome is RaceOutcome.FINISHED


def test_the_engine_wears_and_burns_fuel_while_revved_on_the_grid() -> None:
    on_the_grid = Race(distance=0, until_green=3, heat=1)
    race = drive(on_the_grid, THROTTLE, LONG_STRAIGHT, BALANCED, STEP)

    assert race.engine_wear > 0
    assert race.fuel < 1
