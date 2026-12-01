import pytest

from hotlapper.application.screens import Racing, Results
from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import Box, RaceFrame, Text
from hotlapper.domain.overlay import PauseItem
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race, RaceOutcome
from tests.fakes import Player, make_circuit

UP, DOWN = Command.UP, Command.DOWN
ENTER, ESC = Command.CONFIRM, Command.BACK
THROTTLE = Controls(accelerate=True)
OFF_ROAD_KEYS = Controls(steer_left_fast=True, accelerate=True)
ONE_SECOND = 60
ONE_MINUTE = 60 * ONE_SECOND


@pytest.fixture
def player() -> Player:
    player = Player([make_circuit("Test Park", 1000)])
    player.press(ENTER, ENTER, ENTER, DOWN, ENTER)
    return player


def racing(player: Player) -> Racing:
    screen = player.game.screen
    assert isinstance(screen, Racing)
    return screen


def race(player: Player) -> Race:
    return racing(player).race


def overlay_texts(player: Player) -> list[Text]:
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    return [shape for shape in frame.overlay if isinstance(shape, Text)]


def highlighted(player: Player) -> list[str]:
    return [
        text.string for text in overlay_texts(player) if text.colour is Colour.AMBER
    ]


def test_esc_freezes_the_race_and_its_clock(player: Player) -> None:
    player.wait_for_green()
    player.hold(THROTTLE)
    player.wait(ONE_SECOND)
    moving = race(player)
    player.press(ESC)
    player.wait(5 * ONE_SECOND)

    assert moving.speed > 0
    assert race(player) == moving


def test_the_pause_overlay_offers_resume_and_retire_over_the_race(
    player: Player,
) -> None:
    player.wait_for_green()
    player.wait(2 * ONE_SECOND)
    player.press(ESC)
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    [box] = [shape for shape in frame.overlay if isinstance(shape, Box)]

    strings = [text.string for text in overlay_texts(player)]
    assert strings == ["PAUSED", "RESUME", "RETIRE"]
    assert highlighted(player) == ["RESUME"]
    assert 2 * box.x + box.width == CANVAS_WIDTH
    for text in overlay_texts(player):
        assert box.x < text.x < box.x + box.width
        assert box.y < text.y < box.y + box.height


def test_the_pause_menu_stops_at_its_ends(player: Player) -> None:
    player.press(ESC, UP)
    assert racing(player).pause is PauseItem.RESUME

    player.press(DOWN, DOWN)
    assert racing(player).pause is PauseItem.RETIRE
    assert highlighted(player) == ["RETIRE"]


@pytest.mark.parametrize(
    "resume",
    [
        pytest.param([ENTER], id="choosing resume"),
        pytest.param([ESC], id="esc"),
        pytest.param([DOWN, ESC], id="esc with retire highlighted"),
    ],
)
def test_resuming_carries_on_from_where_the_race_stopped(
    player: Player, resume: list[Command]
) -> None:
    player.wait_for_green()
    player.hold(THROTTLE)
    player.wait(ONE_SECOND)
    before = race(player)
    player.press(ESC)
    player.wait(ONE_SECOND)
    player.press(*resume)

    assert racing(player).pause is None
    # The race moves again on the very step that resumes it.
    assert race(player).clock - before.clock == pytest.approx(1 / 60)
    assert race(player).distance > before.distance


def test_gear_changes_while_paused_are_ignored(player: Player) -> None:
    player.wait_for_green()
    player.press(ESC, Command.GEAR_UP, ESC)
    player.wait(ONE_SECOND)

    assert race(player).gear == 1


@pytest.mark.parametrize(
    ("first", "together"),
    [
        pytest.param([ESC], [Command.GEAR_UP, ESC], id="just before resuming"),
        pytest.param([], [ESC, Command.GEAR_UP, ESC], id="in a moment's pause"),
    ],
)
def test_a_gear_change_while_paused_is_ignored_even_in_the_step_that_resumes(
    player: Player, first: list[Command], together: list[Command]
) -> None:
    player.wait_for_green()
    player.press(*first)
    player.press_together(*together)

    assert racing(player).pause is None
    assert race(player).gear == 1


def test_a_gear_change_just_after_resuming_counts(player: Player) -> None:
    player.wait_for_green()
    player.press(ESC)
    player.press_together(ESC, Command.GEAR_UP)

    assert race(player).gear == 2


def test_the_start_sequence_can_be_paused(player: Player) -> None:
    player.press(ESC)
    held = race(player)
    player.wait(5 * ONE_SECOND)

    assert race(player) == held
    assert held.until_green > 0


def test_retiring_ends_the_race_on_its_current_lap(player: Player) -> None:
    player.wait_for_green()
    player.press(ESC, DOWN, ENTER)

    screen = player.game.screen
    assert isinstance(screen, Results)
    assert screen.outcome is RaceOutcome.RETIRED
    assert screen.lap == 1
    assert screen.best_lap is None


def test_retiring_keeps_the_best_lap_but_not_the_lap_cut_short() -> None:
    player = Player([make_circuit("Short Park", 200)])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.hold(THROTTLE)
    while race(player).best_lap is None and player.game.steps < ONE_MINUTE:
        player.wait(1)
    first_lap = race(player).best_lap
    player.wait(10)
    player.press(ESC, DOWN, ENTER)

    screen = player.game.screen
    assert isinstance(screen, Results)
    assert screen.outcome is RaceOutcome.RETIRED
    assert screen.lap == 2
    assert screen.best_lap == first_lap


def test_a_race_that_has_already_ended_cannot_be_paused(player: Player) -> None:
    player.wait_for_green()
    player.hold(OFF_ROAD_KEYS)
    while race(player).outcome is None and player.game.steps < ONE_MINUTE:
        player.wait(1)
    player.press(ESC)

    assert racing(player).pause is None
    assert race(player).outcome is RaceOutcome.STRANDED


def test_closing_the_window_quits_while_paused(player: Player) -> None:
    player.press(ESC, Command.QUIT)

    assert not player.game.running
