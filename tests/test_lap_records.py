from collections.abc import Sequence

import pytest

from hotlapper.application.screens import Racing, Results
from hotlapper.domain.circuit import Circuit
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import MenuFrame
from hotlapper.domain.lap_time import LapRecords, LapTime, format_lap_time
from tests.fakes import Player, make_circuit

ENTER, ESC = Command.CONFIRM, Command.BACK
UP, DOWN, LEFT = Command.UP, Command.DOWN, Command.LEFT
SHORT = make_circuit("Short Park", 200)
THROTTLE = Controls(accelerate=True)
ONE_MINUTE = 60 * 60


def finish_one_lap(
    records: LapRecords | None = None, circuits: Sequence[Circuit] = (SHORT,)
) -> Player:
    player = Player(circuits, records)
    player.press(ENTER, ENTER, LEFT, LEFT, ENTER, ENTER)
    player.hold(THROTTLE)
    while isinstance(player.game.screen, Racing) and player.game.steps < ONE_MINUTE:
        assert player.store.saves == []
        player.wait(1)
    return player


def best_lap(player: Player) -> LapTime:
    results = player.game.screen
    assert isinstance(results, Results)
    assert results.best_lap is not None
    return results.best_lap


@pytest.fixture(scope="module")
def lap_1() -> LapTime:
    return best_lap(finish_one_lap())


def test_a_first_lap_1_is_saved_once_as_the_record_when_the_race_ends(
    lap_1: LapTime,
) -> None:
    player = finish_one_lap()
    player.wait(60)

    assert player.store.saves == [{"short-park": lap_1}]


@pytest.mark.parametrize("behind", [0, 1], ids=["tie", "slower"])
def test_a_lap_that_is_not_strictly_faster_leaves_the_record_alone(
    lap_1: LapTime, behind: int
) -> None:
    player = finish_one_lap({"short-park": lap_1 - behind})

    assert isinstance(player.game.screen, Results)
    assert player.store.saves == []


def test_a_lap_a_millisecond_faster_replaces_only_its_own_circuits_record(
    lap_1: LapTime,
) -> None:
    other = make_circuit("Other Ring", 300)
    player = finish_one_lap({"short-park": lap_1 + 1, "other-ring": 5}, [SHORT, other])

    assert player.store.saves == [{"short-park": lap_1, "other-ring": 5}]


def retire_after_lap_1(*then: Command) -> tuple[Player, LapTime]:
    player = Player([SHORT])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.hold(THROTTLE)
    best_lap = None
    while best_lap is None and player.game.steps < ONE_MINUTE:
        player.wait(1)
        assert isinstance(player.game.screen, Racing)
        best_lap = player.game.screen.race.best_lap
    assert best_lap is not None
    player.press(ESC, DOWN)
    player.press_together(ENTER, *then)
    return player, best_lap


@pytest.mark.parametrize(
    "then",
    [
        pytest.param([], id="alone"),
        pytest.param([ENTER], id="leaving the results in the same step"),
        pytest.param([Command.QUIT], id="closing the window in the same step"),
    ],
)
def test_a_lap_from_a_retired_race_still_sets_the_record(then: list[Command]) -> None:
    player, lap = retire_after_lap_1(*then)

    assert player.store.saves == [{"short-park": lap}]


def test_a_race_with_no_completed_lap_saves_nothing() -> None:
    player = Player([SHORT])
    player.press(ENTER, ENTER, ENTER, ENTER, ESC, DOWN, ENTER)

    assert isinstance(player.game.screen, Results)
    assert player.store.saves == []


@pytest.mark.parametrize("records", [{"short-park": 5}, {}], ids=["some", "none"])
def test_confirming_the_reset_saves_an_empty_mapping_once(records: LapRecords) -> None:
    player = Player([SHORT], records)
    player.press(DOWN, ENTER)
    player.press_together(LEFT, ENTER)
    player.press(DOWN)

    assert player.store.saves == [{}]


@pytest.mark.parametrize(
    "commands",
    [
        pytest.param([ENTER], id="answering no"),
        pytest.param([LEFT, ESC], id="esc with yes highlighted"),
    ],
)
def test_backing_out_of_the_reset_keeps_the_records(commands: list[Command]) -> None:
    player = Player([SHORT], {"short-park": 5})
    player.press(DOWN, ENTER, *commands)

    assert player.store.saves == []


def test_records_for_unknown_circuits_are_dropped(lap_1: LapTime) -> None:
    player = finish_one_lap({"long-gone": 5})

    assert player.store.saves == [{"short-park": lap_1}]


def strings(player: Player) -> list[str]:
    frame = player.frame
    assert isinstance(frame, MenuFrame)
    return [text.string for text in frame.texts]


def test_circuit_select_shows_each_circuits_record_under_its_map() -> None:
    circuits = [SHORT, make_circuit("Other Ring", 300), make_circuit("New Loop", 400)]
    player = Player(circuits, {"other-ring": 77_408, "short-park": 5_019})
    player.press(ENTER)
    on_circuit_select = strings(player)
    player.press(ENTER)
    on_lap_count = strings(player)

    for shown in (on_circuit_select, on_lap_count):
        times = [string for string in shown if ":" in string]
        assert times == ["0:05.01", "1:17.40", "--:--.--"]


def test_the_results_and_circuit_select_show_a_broken_record(lap_1: LapTime) -> None:
    player = finish_one_lap({"short-park": lap_1 + 1000})
    assert f"NEW LAP RECORD {format_lap_time(lap_1)}" in strings(player)

    player.press(ENTER)
    assert format_lap_time(lap_1) in strings(player)


def test_the_results_show_the_standing_record_when_it_was_not_broken() -> None:
    player = finish_one_lap({"short-park": 5_019})

    assert "LAP RECORD 0:05.01" in strings(player)


def test_circuit_select_shows_no_records_after_a_reset() -> None:
    player = Player([SHORT], {"short-park": 5_019})
    player.press(DOWN, ENTER, LEFT, ENTER, UP, ENTER)

    assert "--:--.--" in strings(player)
    assert "0:05.01" not in strings(player)
