from itertools import pairwise

import pytest

from hotlapper.application.screens import Racing
from hotlapper.domain.canvas import CANVAS_HEIGHT, CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.font import text_width
from hotlapper.domain.frame import Box, RaceFrame, Shape, Text
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race, RaceOutcome
from hotlapper.domain.race_view import race_frame
from tests.fakes import Player, make_circuit

ENTER = Command.CONFIRM
CIRCUIT = make_circuit("Test Park", 1000)
OFF_THE_ROAD = 8
# Half the 10 m road, less half the 2 m car, plus a 0.4 m tyre.
OFF_THE_ROAD_FROM = 4.4
OFF_ROAD_KEYS = Controls(steer_left_fast=True, accelerate=True)
BACK_KEYS = Controls(steer_right_fast=True, accelerate=True)


def overlay(timer: float, outcome: RaceOutcome | None = None) -> tuple[Shape, ...]:
    race = Race(distance=0, lateral=OFF_THE_ROAD, stranded_timer=timer, outcome=outcome)
    return race_frame(CIRCUIT, CAR_ROSTER[0], race).overlay


def messages(shapes: tuple[Shape, ...]) -> list[str]:
    return [shape.string for shape in shapes if isinstance(shape, Text)]


def boxes(shapes: tuple[Shape, ...], colour: Colour) -> list[Box]:
    return [
        shape for shape in shapes if isinstance(shape, Box) and shape.colour is colour
    ]


def test_there_is_no_overlay_on_the_road() -> None:
    assert race_frame(CIRCUIT, CAR_ROSTER[0], Race(distance=0, clock=60)).overlay == ()


def test_off_the_road_a_message_shows_centred() -> None:
    [text] = [shape for shape in overlay(1) if isinstance(shape, Text)]

    assert text.string == "OFF THE ROAD"
    assert 2 * text.x + text_width(text.string) == pytest.approx(CANVAS_WIDTH, abs=1)


def test_an_amber_border_flashes_round_the_whole_screen() -> None:
    border = boxes(overlay(0.1), Colour.AMBER)

    assert min(box.x for box in border) == 0
    assert max(box.x + box.width for box in border) == CANVAS_WIDTH
    assert min(box.y for box in border) == 0
    assert max(box.y + box.height for box in border) == CANVAS_HEIGHT
    shown = [bool(boxes(overlay(tenths / 10), Colour.AMBER)) for tenths in range(1, 50)]
    changes = sum(now != before for before, now in pairwise(shown))
    assert changes >= 10


def test_the_red_bar_drains_over_five_seconds() -> None:
    def width(timer: float) -> int:
        return sum(box.width for box in boxes(overlay(timer), Colour.RED))

    full = width(0.001)
    assert full > 0
    assert width(2.5) == pytest.approx(full / 2, abs=1)
    assert width(5) == 0


def test_stranded_replaces_the_warning_when_the_timer_runs_out() -> None:
    shapes = overlay(5.01, RaceOutcome.STRANDED)

    assert messages(shapes) == ["STRANDED"]
    assert boxes(shapes, Colour.AMBER) == boxes(shapes, Colour.RED) == []


@pytest.fixture
def player() -> Player:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.wait_for_green()
    return player


def racing(player: Player) -> Race:
    screen = player.game.screen
    assert isinstance(screen, Racing)
    return screen.race


def shown(player: Player) -> list[str]:
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    return messages(frame.overlay)


def drive_until(player: Player, message: list[str]) -> None:
    for _ in range(10 * 60):
        if shown(player) == message:
            return
        player.wait(1)
    pytest.fail(f"never showed {message}")


def test_driving_off_and_back_on_clears_the_warning_and_the_timer(
    player: Player,
) -> None:
    assert shown(player) == []

    player.hold(OFF_ROAD_KEYS)
    before = racing(player)
    while shown(player) == [] and player.game.steps < 10 * 60:
        before = racing(player)
        player.wait(1)
    assert shown(player) == ["OFF THE ROAD"]
    assert abs(before.lateral) <= OFF_THE_ROAD_FROM < abs(racing(player).lateral)
    assert racing(player).stranded_timer > 0

    player.hold(BACK_KEYS)
    drive_until(player, [])
    assert racing(player).stranded_timer == 0
    assert racing(player).outcome is None


def test_staying_off_the_road_for_over_five_seconds_ends_the_race_stranded(
    player: Player,
) -> None:
    player.hold(OFF_ROAD_KEYS)
    drive_until(player, ["OFF THE ROAD"])
    off_at = player.game.steps
    drive_until(player, ["STRANDED"])

    assert player.game.steps - off_at == pytest.approx(5 * 60, abs=1)
    ended = racing(player)
    assert ended.outcome is RaceOutcome.STRANDED

    player.hold(BACK_KEYS)
    player.wait(60)
    assert racing(player) == ended
    assert shown(player) == ["STRANDED"]
