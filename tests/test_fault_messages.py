from dataclasses import replace
from itertools import pairwise

import pytest

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.font import text_width
from hotlapper.domain.frame import Shape, Text
from hotlapper.domain.overlay import STRIP_HEIGHT
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from tests.fakes import make_circuit

CIRCUIT = make_circuit("Test Park", 1000)
SHOWING = 60.1
PUNCTURED = Race(distance=0, clock=SHOWING, punctured_for=1)
HOLED = Race(distance=0, clock=SHOWING, holed_tank=True)


def texts(race: Race) -> list[Text]:
    overlay: tuple[Shape, ...] = race_frame(CIRCUIT, CAR_ROSTER[0], race).overlay
    return [shape for shape in overlay if isinstance(shape, Text)]


@pytest.mark.parametrize(
    ("race", "message", "colour"),
    [(PUNCTURED, "PUNCTURE", Colour.RED), (HOLED, "HOLED TANK", Colour.AMBER)],
)
def test_an_open_fault_shows_centred_under_the_timing_strip(
    race: Race, message: str, colour: Colour
) -> None:
    [text] = texts(race)

    assert (text.string, text.colour) == (message, colour)
    assert text.y >= STRIP_HEIGHT
    assert 2 * text.x + text_width(text.string) == pytest.approx(CANVAS_WIDTH, abs=1)


@pytest.mark.parametrize("race", [PUNCTURED, HOLED])
def test_fault_messages_flash(race: Race) -> None:
    shown = [bool(texts(replace(race, clock=tenths / 10))) for tenths in range(50)]

    assert sum(now != before for before, now in pairwise(shown)) >= 10


def test_both_faults_show_one_under_the_other() -> None:
    puncture, holed_tank = texts(replace(PUNCTURED, holed_tank=True))

    assert puncture.string == "PUNCTURE"
    assert holed_tank.string == "HOLED TANK"
    assert holed_tank.y > puncture.y
