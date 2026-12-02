from dataclasses import replace

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.controls import Controls
from hotlapper.domain.race import Race, RaceOutcome, drive
from tests.fakes import make_circuit

_, BALANCED, _ = CAR_ROSTER
BRAKE = Controls(brake=True)
THROTTLE = Controls(accelerate=True)
ONE_SECOND = 60
CIRCUIT = make_circuit("Pit Lane Park", 1000)
# The pit area is on the right of the 10 m road, from 10 m to 60 m.
IN_THE_PIT_BOX = 3.0
ROLLING_IN = Race(distance=30, lateral=IN_THE_PIT_BOX, speed=0.1, fuel=0.5)
FULL_TANK = replace(ROLLING_IN, fuel=1)


def step(race: Race, controls: Controls = BRAKE) -> Race:
    return drive(race, controls, CIRCUIT, BALANCED, STEP)


def test_stopping_in_the_pit_area_starts_a_pit_stop() -> None:
    assert step(ROLLING_IN).pitting


def test_a_moving_car_does_not_pit() -> None:
    assert not step(replace(ROLLING_IN, speed=20)).pitting


@pytest.mark.parametrize(
    ("distance", "lateral"),
    [
        pytest.param(30, 0.9, id="straddling the centre line"),
        pytest.param(30, 4.1, id="over the road edge"),
        pytest.param(30, -IN_THE_PIT_BOX, id="on the other side"),
        pytest.param(5, IN_THE_PIT_BOX, id="before the pit area"),
        pytest.param(60, IN_THE_PIT_BOX, id="after the pit area"),
    ],
)
def test_the_whole_car_must_be_in_the_pit_area(distance: float, lateral: float) -> None:
    race = replace(ROLLING_IN, distance=distance, lateral=lateral)

    assert not step(race).pitting


def test_a_car_held_on_the_grid_never_pits() -> None:
    held = replace(ROLLING_IN, speed=0, until_green=1)

    assert not step(held).pitting


def pit(race: Race, controls: Controls = THROTTLE) -> tuple[Race, float]:
    race = step(race)
    stopped_at = race.clock
    while race.pitting:
        race = step(race, controls)
    return race, race.clock - stopped_at


def test_the_controls_are_locked_while_the_clock_runs() -> None:
    stopped = step(ROLLING_IN)
    a_second_later = stopped
    for _ in range(ONE_SECOND):
        a_second_later = step(a_second_later, THROTTLE)

    assert a_second_later.pitting
    assert a_second_later.speed == 0
    assert a_second_later.distance == stopped.distance
    assert a_second_later.clock == pytest.approx(stopped.clock + 1)


def test_refuelling_fills_the_tank_at_a_second_per_tenth() -> None:
    refuelled, took = pit(replace(ROLLING_IN, fuel=0.3))

    assert refuelled.fuel == 1
    assert took == pytest.approx(7, abs=STEP)


def pit_for(race: Race, seconds: float) -> Race:
    race = step(race)
    for _ in range(round(seconds * ONE_SECOND)):
        race = step(race, THROTTLE)
    return race


def test_a_holed_tank_is_patched_before_refuelling() -> None:
    holed = replace(ROLLING_IN, holed_tank=True)
    patching = pit_for(holed, 5.9)
    patched, took = pit(holed)

    assert patching.holed_tank
    assert patching.fuel == step(holed).fuel
    assert not patched.holed_tank
    assert patched.fuel == 1
    assert took == pytest.approx(6 + 5, abs=2 * STEP)


@pytest.mark.parametrize(
    "car",
    [
        pytest.param(replace(FULL_TANK, punctured_for=2), id="punctured"),
        pytest.param(replace(FULL_TANK, tyre_wear=0.3), id="worn"),
    ],
)
def test_punctured_or_worn_tyres_are_changed_in_four_seconds(car: Race) -> None:
    changed, took = pit(car)

    assert changed.tyre_wear == 0
    assert not changed.punctured
    assert took == pytest.approx(4, abs=STEP)


def test_lightly_worn_tyres_are_kept() -> None:
    kept, took = pit(replace(FULL_TANK, tyre_wear=0.1))

    assert kept.tyre_wear == pytest.approx(0.1)
    assert took == 0


def test_tyres_are_changed_after_refuelling() -> None:
    worn = replace(ROLLING_IN, tyre_wear=0.3)
    refuelled = pit_for(worn, 5.1)
    changed, took = pit(worn)

    assert refuelled.fuel == 1
    assert refuelled.tyre_wear == pytest.approx(0.3)
    assert changed.tyre_wear == 0
    assert took == pytest.approx(5 + 4, abs=STEP)


def test_body_repair_takes_longer_the_worse_the_damage() -> None:
    nearly_wrecked = replace(FULL_TANK, body_damage=0.95)
    repaired, took = pit(nearly_wrecked)
    _, dented_took = pit(replace(FULL_TANK, body_damage=0.2))

    assert repaired.body_damage == 0
    assert took == pytest.approx(19, abs=STEP)
    assert dented_took == pytest.approx(4, abs=STEP)


def test_the_body_is_repaired_last() -> None:
    battered = replace(FULL_TANK, tyre_wear=0.3, body_damage=0.5)
    changing_tyres = pit_for(battered, 3.9)
    _, took = pit(battered)

    assert changing_tyres.body_damage == battered.body_damage
    assert took == pytest.approx(4 + 10, abs=STEP)


def test_engine_wear_is_never_repaired() -> None:
    worn, _ = pit(replace(ROLLING_IN, engine_wear=0.5))

    assert worn.engine_wear > 0.5


def test_a_car_must_leave_the_pit_area_before_stopping_again() -> None:
    stopped, _ = pit(ROLLING_IN)
    drained = replace(stopped, fuel=0.5)

    assert not step(drained).pitting

    left = step(replace(drained, distance=70, speed=20))
    next_lap = replace(left, distance=ROLLING_IN.distance, speed=ROLLING_IN.speed)

    assert step(next_lap).pitting


def test_a_pit_stop_beats_running_out_of_fuel() -> None:
    dry = replace(ROLLING_IN, fuel=0)
    stopped = step(dry)
    refuelled, _ = pit(dry)

    assert stopped.outcome is None
    assert stopped.pitting
    assert refuelled.fuel == 1
    assert refuelled.outcome is None


def test_an_engine_that_wears_out_mid_stop_breaks_down_there() -> None:
    worn_out = replace(ROLLING_IN, fuel=0, engine_wear=0.99999)

    assert pit_for(worn_out, 1).outcome is RaceOutcome.BROKEN_DOWN


def test_a_dry_car_that_stops_outside_the_pit_side_runs_out_of_fuel() -> None:
    dry = replace(ROLLING_IN, fuel=0, lateral=-IN_THE_PIT_BOX)

    assert step(dry).outcome is RaceOutcome.OUT_OF_FUEL
