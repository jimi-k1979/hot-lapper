import pytest

from hotlapper.application.screens import Choices, CircuitSelect, Racing, Results
from hotlapper.domain.circuit import Hazard, HazardKind
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.font import FONTS, Font
from hotlapper.domain.frame import MenuFrame
from hotlapper.domain.menus import results_frame
from hotlapper.domain.race import RaceOutcome
from tests.fakes import Player, make_circuit

ENTER, ESC, LEFT = Command.CONFIRM, Command.BACK, Command.LEFT
SHORT = make_circuit("Short Park", 200)
THROTTLE = Controls(accelerate=True)
OFF_ROAD_KEYS = Controls(steer_left_fast=True, accelerate=True)
ONE_MINUTE = 60 * 60


def start(fewer_laps: int = 0, car: int = 0) -> Player:
    player = Player([SHORT])
    player.press(ENTER, ENTER, *[LEFT] * fewer_laps, ENTER)
    player.press(*[Command.DOWN] * car, ENTER)
    return player


def racing(player: Player) -> Racing:
    screen = player.game.screen
    assert isinstance(screen, Racing)
    return screen


def wait_for_results(player: Player) -> Racing:
    last = player.game.screen
    for _ in range(ONE_MINUTE):
        player.wait(1)
        if isinstance(player.game.screen, Results):
            assert isinstance(last, Racing)
            return last
        last = player.game.screen
    pytest.fail("the race never ended")


def strings(player: Player) -> list[str]:
    frame = player.frame
    assert isinstance(frame, MenuFrame)
    return [text.string for text in frame.texts]


def test_completing_every_lap_shows_finished_and_the_best_lap() -> None:
    player = start(fewer_laps=1)
    player.hold(THROTTLE)
    best_laps = set()
    while isinstance(player.game.screen, Racing) and player.game.steps < ONE_MINUTE:
        best_laps.add(player.game.screen.race.best_lap)
        player.wait(1)

    results = player.game.screen
    assert isinstance(results, Results)
    assert results.outcome is RaceOutcome.FINISHED
    assert "FINISHED ON LAP 2" in strings(player)
    # The second, flying lap beats the first, with its standing start.
    [first_lap] = best_laps - {None}
    assert first_lap is not None
    assert results.best_lap is not None
    assert results.best_lap < first_lap


def test_lap_1_includes_the_run_up_from_green() -> None:
    player = start(fewer_laps=2)
    player.hold(THROTTLE)
    last = wait_for_results(player)

    results = player.game.screen
    assert isinstance(results, Results)
    assert results.best_lap is not None
    # The only lap takes the whole race, to within its last 1/60 s step.
    assert 0 <= results.best_lap - last.race.clock * 1000 <= 17


def test_the_last_lap_ends_when_the_car_crosses_the_line_not_when_the_step_ends() -> (
    None
):
    player = start(fewer_laps=2)
    player.hold(THROTTLE)
    last = wait_for_results(player).race

    results = player.game.screen
    assert isinstance(results, Results)
    assert results.best_lap is not None
    into_the_step = (SHORT.length - last.distance) / last.speed * 1000
    # Well inside the 16.7 ms step, so neither of its ends would pass.
    assert 3 < into_the_step < 13
    assert results.best_lap == pytest.approx(last.clock * 1000 + into_the_step, abs=1)


def test_a_slower_lap_does_not_replace_the_best_lap() -> None:
    player = start()
    player.hold(THROTTLE)
    while racing(player).race.lap < 3 and player.game.steps < ONE_MINUTE:
        player.wait(1)
    best_lap = racing(player).race.best_lap
    player.hold(Controls(brake=True))
    player.wait(10 * 60)
    player.hold(THROTTLE)
    wait_for_results(player)

    results = player.game.screen
    assert isinstance(results, Results)
    assert results.outcome is RaceOutcome.FINISHED
    assert best_lap is not None
    assert results.best_lap == best_lap


def test_stranded_shows_for_a_moment_before_the_results() -> None:
    player = start()
    player.wait_for_green()
    player.hold(OFF_ROAD_KEYS)
    while racing(player).race.outcome is None and player.game.steps < ONE_MINUTE:
        player.wait(1)
    ended_at = player.game.steps
    last = wait_for_results(player)

    assert last.race.outcome is RaceOutcome.STRANDED
    assert player.game.steps - ended_at == pytest.approx(2.5 * 60, abs=1)
    assert f"STRANDED ON LAP {last.race.lap}" in strings(player)


def test_enter_on_the_results_returns_to_circuit_select_with_the_same_choices() -> None:
    player = start(fewer_laps=2, car=1)
    player.hold(THROTTLE)
    wait_for_results(player)

    player.press(ESC, LEFT)
    still_there = player.game.screen
    assert isinstance(still_there, Results)
    player.press(ENTER)
    assert player.game.screen == CircuitSelect(Choices(laps=1, car=1))


def test_closing_the_window_quits_from_the_results() -> None:
    player = start(fewer_laps=2)
    player.hold(THROTTLE)
    wait_for_results(player)
    player.press(Command.QUIT)

    assert not player.game.running


@pytest.mark.parametrize(
    ("outcome", "label"),
    [
        (RaceOutcome.FINISHED, "FINISHED"),
        (RaceOutcome.OUT_OF_FUEL, "OUT OF FUEL"),
        (RaceOutcome.BROKEN_DOWN, "BROKEN DOWN"),
        (RaceOutcome.WRECKED, "WRECKED"),
        (RaceOutcome.STRANDED, "STRANDED"),
        (RaceOutcome.RETIRED, "RETIRED"),
    ],
)
@pytest.mark.parametrize(
    ("best_lap", "shown"), [(77_408, "BEST LAP 1:17.40"), (None, "BEST LAP --:--.--")]
)
def test_the_results_show_the_outcome_its_lap_and_the_best_lap(
    outcome: RaceOutcome, label: str, best_lap: int | None, shown: str
) -> None:
    frame = results_frame(
        outcome, 7, best_lap, record=None, record_broken=False, report=()
    )
    texts = [text.string for text in frame.texts]

    assert f"{label} ON LAP 7" in texts
    assert shown in texts
    assert set("".join(texts)) <= FONTS[Font.LARGE].keys()


def test_the_results_show_the_mechanics_report_under_a_heading() -> None:
    report = ("THE ENGINE IS SWEET AS A NUT.", "THE TYRES ARE BALD.")
    frame = results_frame(
        RaceOutcome.FINISHED, 3, None, record=None, record_broken=False, report=report
    )
    texts = [text.string for text in frame.texts]
    heading = texts.index("MECHANIC'S REPORT")

    assert texts[heading + 1 : heading + 3] == list(report)
    assert set("".join(texts)) <= FONTS[Font.LARGE].keys()


def test_a_wrecked_car_ends_the_race_with_the_mechanics_report() -> None:
    debris = Hazard(kind=HazardKind.DEBRIS, at=200, across=0, length=5, width=4)
    player = Player([make_circuit("Debris Park", 400, hazards=[debris])])
    player.press(ENTER, ENTER, *[Command.RIGHT] * 3, ENTER, ENTER)
    player.hold(THROTTLE)
    wait_for_results(player)

    shown = strings(player)
    assert "WRECKED ON LAP 6" in shown
    assert "ONE HIT TOO MANY FOR THE CHASSIS." in shown
    assert "THE BODYWORK IS HANGING OFF." in shown
