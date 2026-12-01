import pytest

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.font import text_width
from hotlapper.domain.frame import Box, RaceFrame, Text
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from tests.fakes import Player, make_circuit

ENTER = Command.CONFIRM
CIRCUIT = make_circuit("Test Park", 1000)


def strip(race: Race) -> tuple[Text, Text, Text]:
    shapes = race_frame(CIRCUIT, CAR_ROSTER[0], race).timing_strip
    lap, time, best = [shape for shape in shapes if isinstance(shape, Text)]
    return lap, time, best


def test_the_strip_shows_the_lap_the_race_time_and_the_best_lap() -> None:
    race = Race(distance=0, clock=154.321, lap_count=15, crossings=12, best_lap=77_408)

    assert [text.string for text in strip(race)] == [
        "LAP 12/15",
        "2:34.32",
        "BEST 1:17.40",
    ]


def test_the_best_lap_is_dashes_until_a_lap_is_completed() -> None:
    assert strip(Race(distance=0))[2].string == "BEST --:--.--"


@pytest.mark.parametrize(
    ("seconds", "shown"),
    [
        (0, "0:00.00"),
        (9.999, "0:09.99"),
        (59.999, "0:59.99"),
        (60, "1:00.00"),
        (1805.067, "30:05.06"),
    ],
)
def test_times_are_rounded_down_to_hundredths(seconds: float, shown: str) -> None:
    assert strip(Race(distance=0, clock=seconds))[1].string == shown


def test_the_strip_runs_along_the_top_with_its_texts_spread_across_it() -> None:
    race = Race(distance=0, clock=3000, lap_count=15, crossings=15, best_lap=3_000_000)
    [back, *_] = race_frame(CIRCUIT, CAR_ROSTER[0], race).timing_strip
    lap, time, best = strip(race)

    assert isinstance(back, Box)
    assert (back.x, back.y, back.width) == (0, 0, CANVAS_WIDTH)
    assert back.colour is Colour.BLACK
    assert lap.x >= 0
    assert lap.x + text_width(lap.string) < time.x
    assert time.x + text_width(time.string) < best.x
    assert best.x + text_width(best.string) <= CANVAS_WIDTH


def shown(player: Player) -> list[str]:
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    return [shape.string for shape in frame.timing_strip if isinstance(shape, Text)]


def test_the_strip_counts_the_chosen_laps_and_runs_the_clock_from_green() -> None:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, Command.RIGHT, ENTER, ENTER)
    assert shown(player) == ["LAP 1/4", "0:00.00", "BEST --:--.--"]

    while shown(player)[1] == "0:00.00":
        player.wait(1)
    player.wait(59)
    assert shown(player) == ["LAP 1/4", "0:01.00", "BEST --:--.--"]


def test_the_strip_moves_on_to_lap_2_when_lap_1_is_completed() -> None:
    player = Player([make_circuit("Short Park", 200)])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.hold(Controls(accelerate=True))
    while shown(player)[0] == "LAP 1/3" and player.game.steps < 60 * 60:
        before = shown(player)
        player.wait(1)

    lap, time, best = shown(player)
    assert lap == "LAP 2/3"
    assert before[1] <= best.removeprefix("BEST ") <= time
