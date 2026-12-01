from dataclasses import replace

import pytest

from hotlapper.application.loop import STEP
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.controls import Controls
from hotlapper.domain.race import STRANDED_AFTER, Race, RaceOutcome, drive
from tests.fakes import make_circuit

CIRCUIT = make_circuit("Test Park", 1000)
CAR = CAR_ROSTER[0]
COAST = Controls()


def step(race: Race) -> Race:
    return drive(race, COAST, CIRCUIT, CAR, STEP)


# At 60 m/s a step covers 1 m and lasts 16.7 ms, so each 0.1 m is 1.67 ms.
@pytest.mark.parametrize(
    ("distance", "milliseconds"), [(999.8, 3), (999.5, 8), (999.2, 13)]
)
def test_a_lap_ends_at_the_moment_within_the_step_the_car_crosses_the_line(
    distance: float, milliseconds: int
) -> None:
    before = Race(
        distance, speed=60, clock=100, lap_count=3, crossings=1, lap_started=30_000
    )
    after = step(before)

    assert after.best_lap == 70_000 + milliseconds
    assert after.lap_started == 100_000 + milliseconds
    assert (before.lap, after.lap) == (1, 2)


def test_the_first_crossing_starts_lap_1_so_the_run_up_counts_in_it() -> None:
    run_up = Race(distance=999.5, speed=60, clock=5, lap_count=3)
    on_lap_1 = step(run_up)

    assert (run_up.lap, on_lap_1.lap) == (1, 1)
    assert on_lap_1.best_lap is None
    assert on_lap_1.outcome is None

    end_of_lap_1 = replace(on_lap_1, distance=999.5, speed=60, clock=80)
    on_lap_2 = step(end_of_lap_1)

    assert on_lap_2.lap == 2
    assert on_lap_2.best_lap == 80_008


@pytest.mark.parametrize(
    ("best_so_far", "best_lap"), [(70_007, 70_007), (70_009, 70_008)]
)
def test_the_best_lap_is_the_fastest_completed_lap(
    best_so_far: int, best_lap: int
) -> None:
    race = Race(
        distance=999.5,
        speed=60,
        clock=170,
        lap_count=5,
        crossings=2,
        lap_started=100_000,
        best_lap=best_so_far,
    )

    assert step(race).best_lap == best_lap


def test_a_lap_not_yet_completed_is_not_the_best_lap() -> None:
    race = Race(distance=500, speed=60, clock=100, crossings=1)

    assert step(race).best_lap is None


def test_completing_the_lap_count_finishes_the_race_on_its_last_lap() -> None:
    last_lap = Race(distance=999.5, speed=60, clock=200, lap_count=2, crossings=2)
    finished = step(last_lap)

    assert finished.outcome is RaceOutcome.FINISHED
    assert finished.lap == 2
    assert step(finished) == finished


def test_crossing_the_final_line_as_the_stranded_timer_runs_out_is_finished() -> None:
    race = Race(
        distance=999.5, lateral=8, speed=60, crossings=1, stranded_timer=STRANDED_AFTER
    )

    assert step(race).outcome is RaceOutcome.FINISHED


def test_a_lap_completed_as_the_car_is_stranded_still_counts() -> None:
    race = Race(
        distance=999.5,
        lateral=8,
        speed=60,
        clock=70,
        lap_count=2,
        crossings=1,
        stranded_timer=STRANDED_AFTER,
    )
    stranded = step(race)

    assert stranded.outcome is RaceOutcome.STRANDED
    assert stranded.best_lap == pytest.approx(70_008, abs=1)
