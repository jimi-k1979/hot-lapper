from dataclasses import replace
from itertools import pairwise

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.circuit import (
    Circuit,
    Corner,
    Hazard,
    HazardKind,
    Side,
)
from hotlapper.domain.controls import Controls
from hotlapper.domain.race import (
    CAR_WIDTH,
    MPH_PER_METRE_PER_SECOND,
    TYRE_WIDTH,
    WOBBLE,
    Race,
    drive,
)
from tests.fakes import make_circuit

CAR = CAR_ROSTER[1]
COAST = Controls()
THROTTLE = Controls(accelerate=True)
MOST_STEPS = 60 * 60
ONE_SECOND = 60
THIRTY_MPH = 30 / MPH_PER_METRE_PER_SECOND
LONG_STRAIGHT = make_circuit("Long", 10_000)
PUNCTURED = Race(distance=0, punctured_for=0)
HAZARD_AT = 100
HAZARD_LENGTH = 10
LEFT_TRACK = -(CAR_WIDTH - TYRE_WIDTH) / 2


IN_THE_CORNER = 500
CORNER = Corner(turn=Side.RIGHT, radius=100, enter=5, hold=990, leave=5)


def with_hazard(
    kind: HazardKind,
    across: float = 0,
    width: float = 10,
    at: float = HAZARD_AT,
    cornering: bool = False,
) -> Circuit:
    hazard = Hazard(kind=kind, at=at, across=across, length=HAZARD_LENGTH, width=width)
    sections = [CORNER] if cornering else []
    return make_circuit("Hazard Park", 1000, sections=sections, hazards=[hazard])


def drift(
    kind: HazardKind | None,
    across: float = 0,
    width: float = 10,
    distance: float = IN_THE_CORNER + 1,
) -> float:
    circuit = (
        make_circuit("Corner", sections=[CORNER])
        if kind is None
        else with_hazard(kind, across, width, at=IN_THE_CORNER, cornering=True)
    )
    race = Race(distance=distance, speed=20)
    return abs(drive(race, COAST, circuit, CAR, STEP).lateral)


def speed_after_a_step(
    kind: HazardKind | None,
    across: float = 0,
    width: float = 10,
    distance: float = HAZARD_AT + 1,
) -> float:
    circuit = make_circuit("Flat") if kind is None else with_hazard(kind, across, width)
    race = Race(distance=distance, speed=40)
    return drive(race, COAST, circuit, CAR, STEP).speed


def run_over(
    circuit: Circuit, race: Race | None = None, controls: Controls = COAST
) -> Race:
    race = race or Race(distance=HAZARD_AT - 1, speed=10)
    for _ in range(MOST_STEPS):
        race = drive(race, controls, circuit, CAR, STEP)
        if race.distance > HAZARD_AT + HAZARD_LENGTH + 1:
            return race
    raise AssertionError("the car never got past the hazard")


def hit_wear(hit: Race, race: Race | None = None, controls: Controls = COAST) -> float:
    clean = run_over(make_circuit("Hazard Park", 1000), race, controls)
    return hit.tyre_wear - clean.tyre_wear


def test_glass_under_a_tyre_punctures_it() -> None:
    race = run_over(with_hazard(HazardKind.GLASS, across=LEFT_TRACK, width=0.1))

    assert race.punctured


def test_glass_between_the_tyres_is_straddled() -> None:
    race = run_over(with_hazard(HazardKind.GLASS, across=0, width=1.1))

    assert not race.punctured


def test_debris_between_the_tyres_still_hits_the_car() -> None:
    race = run_over(with_hazard(HazardKind.DEBRIS, across=0, width=0.2))

    assert race.tyre_wear > 0
    assert race.body_damage > 0


def test_debris_hits_once_however_long_the_car_is_over_it() -> None:
    one_hit = run_over(with_hazard(HazardKind.DEBRIS))
    pulling_away = Race(distance=HAZARD_AT + 1)
    pulling_away_on_it = run_over(
        with_hazard(HazardKind.DEBRIS), pulling_away, THROTTLE
    )

    assert pulling_away_on_it.body_damage == one_hit.body_damage
    assert hit_wear(pulling_away_on_it, pulling_away, THROTTLE) == pytest.approx(
        hit_wear(one_hit), abs=1e-4
    )


def test_each_pass_over_debris_is_another_hit() -> None:
    circuit = with_hazard(HazardKind.DEBRIS)
    first = run_over(circuit)
    back_round = replace(first, distance=HAZARD_AT - 1)
    second = run_over(circuit, back_round)

    assert second.body_damage == 2 * first.body_damage
    assert hit_wear(second, back_round) == pytest.approx(hit_wear(first), abs=1e-4)


def test_debris_beside_the_car_is_missed() -> None:
    race = run_over(with_hazard(HazardKind.DEBRIS, across=-1.1, width=0.1))

    assert race.body_damage == hit_wear(race) == 0


def test_rocks_between_the_tyres_hole_the_fuel_tank() -> None:
    race = run_over(with_hazard(HazardKind.ROCKS, across=0, width=0.2))

    assert race.holed_tank
    assert race.body_damage == hit_wear(race) == 0


def test_rocks_beside_the_car_are_missed() -> None:
    race = run_over(with_hazard(HazardKind.ROCKS, across=1.1, width=0.1))

    assert not race.holed_tank


def test_oil_under_a_tyre_drops_grip_sharply() -> None:
    assert drift(HazardKind.OIL, across=LEFT_TRACK, width=0.1) > 2 * drift(None)


def test_water_under_a_tyre_drops_grip_a_little() -> None:
    dry = drift(None)

    assert dry < drift(HazardKind.WATER, across=LEFT_TRACK, width=0.1) < 1.5 * dry


@pytest.mark.parametrize("kind", [HazardKind.OIL, HazardKind.WATER])
def test_oil_and_water_between_the_tyres_are_straddled(kind: HazardKind) -> None:
    assert drift(kind, across=0, width=1.1) == drift(None)


def test_water_slows_the_car_and_oil_does_not() -> None:
    dry = speed_after_a_step(None)

    assert speed_after_a_step(HazardKind.WATER) < dry
    assert speed_after_a_step(HazardKind.OIL) == dry


def test_water_between_the_tyres_does_not_slow_the_car() -> None:
    straddled = speed_after_a_step(HazardKind.WATER, across=0, width=1.1)

    assert straddled == speed_after_a_step(None)


def test_water_stops_slowing_the_car_once_it_is_past() -> None:
    past = HAZARD_AT + HAZARD_LENGTH + 1

    assert speed_after_a_step(HazardKind.WATER, distance=past) == speed_after_a_step(
        None, distance=past
    )


def test_grip_comes_back_once_the_car_is_past_the_oil() -> None:
    past = IN_THE_CORNER + HAZARD_LENGTH + 1

    assert drift(HazardKind.OIL, distance=past) == drift(None, distance=past)


def drive_for(race: Race, steps: int, controls: Controls = COAST) -> list[Race]:
    races = []
    for _ in range(steps):
        race = drive(race, controls, LONG_STRAIGHT, CAR, STEP)
        races.append(race)
    return races


def test_a_punctured_car_wobbles_from_side_to_side() -> None:
    laterals = [race.lateral for race in drive_for(replace(PUNCTURED, speed=10), 60)]
    wobbles_across = sum(
        (before < 0) != (now < 0) for before, now in pairwise(laterals)
    )

    assert max(laterals) == pytest.approx(WOBBLE, abs=0.05)
    assert min(laterals) == pytest.approx(-WOBBLE, abs=0.05)
    assert wobbles_across == pytest.approx(6, abs=1)


def test_a_punctured_car_at_rest_does_not_wobble() -> None:
    [race] = drive_for(PUNCTURED, 1)

    assert race.lateral == 0


def test_a_punctured_car_cannot_drive_above_thirty_mph() -> None:
    fast = replace(PUNCTURED, speed=40)
    sound = drive_for(replace(fast, punctured_for=None), ONE_SECOND)[-1]
    flat = drive_for(fast, ONE_SECOND, THROTTLE)[-1]

    assert flat.speed < sound.speed - 5


def test_a_punctured_car_can_still_drive_up_to_thirty_mph() -> None:
    races = drive_for(replace(PUNCTURED, speed=5), 10 * ONE_SECOND, THROTTLE)

    assert races[ONE_SECOND].speed > 5
    assert max(race.speed for race in races) == pytest.approx(THIRTY_MPH, abs=0.5)


def test_a_puncture_never_ends_the_race() -> None:
    races = drive_for(replace(PUNCTURED, speed=5), 60 * ONE_SECOND, THROTTLE)

    assert races[-1].outcome is None


def test_more_glass_does_nothing_to_a_punctured_car() -> None:
    circuit = with_hazard(HazardKind.GLASS)
    first = run_over(circuit)
    again = run_over(circuit, replace(first, distance=HAZARD_AT - 1))

    assert first.punctured_for is not None
    assert again.punctured_for is not None
    assert again.punctured_for > first.punctured_for


def test_more_rocks_do_nothing_to_a_holed_tank() -> None:
    circuit = with_hazard(HazardKind.ROCKS)
    first = run_over(circuit)
    again = run_over(circuit, replace(first, distance=HAZARD_AT - 1))

    assert again.holed_tank
    assert again.body_damage == 0
