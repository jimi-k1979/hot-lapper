import pytest

from hotlapper.application.screens import Choices, CircuitSelect, Racing, Results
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


def test_stranded_shows_for_a_moment_before_the_results() -> None:
    player = start()
    player.wait_for_green()
    player.hold(OFF_ROAD_KEYS)
    while (racing := player.game.screen) and isinstance(racing, Racing):
        if racing.race.outcome is not None:
            break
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


@pytest.mark.parametrize("outcome", RaceOutcome)
@pytest.mark.parametrize(
    ("best_lap", "shown"), [(77_408, "BEST LAP 1:17.40"), (None, "BEST LAP --:--.--")]
)
def test_the_results_show_the_outcome_its_lap_and_the_best_lap(
    outcome: RaceOutcome, best_lap: int | None, shown: str
) -> None:
    texts = [text.string for text in results_frame(outcome, 7, best_lap).texts]

    assert f"{outcome.name} ON LAP 7" in texts
    assert shown in texts
    assert set("".join(texts)) <= FONTS[Font.LARGE].keys()
