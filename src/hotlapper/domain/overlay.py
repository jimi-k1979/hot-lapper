from collections.abc import Iterator
from typing import Final

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.frame import Box, Shape
from hotlapper.domain.layout import CENTRE, centred, outline
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import STRANDED_AFTER, Race, RaceOutcome

ROAD_VIEW_HEIGHT: Final = 128
BORDER_THICKNESS: Final = 2
FLASHES_PER_SECOND: Final = 2
MESSAGE_Y: Final = 54
BAR_Y: Final = 65
BAR_WIDTH: Final = 80
BAR_HEIGHT: Final = 5


def overlay_shapes(race: Race) -> Iterator[Shape]:
    if race.outcome is RaceOutcome.STRANDED:
        yield centred("STRANDED", MESSAGE_Y, Colour.RED, scale=2)
    elif race.stranded_timer > 0:
        yield from _off_the_road(race.stranded_timer)


def _off_the_road(timer: float) -> Iterator[Shape]:
    if timer * FLASHES_PER_SECOND % 1 < 0.5:
        yield from _border()
    yield centred("OFF THE ROAD", MESSAGE_Y, Colour.AMBER)
    x = CENTRE - BAR_WIDTH // 2
    left = round(BAR_WIDTH * (1 - timer / STRANDED_AFTER))
    yield Box(x - 1, BAR_Y - 1, BAR_WIDTH + 2, BAR_HEIGHT + 2, Colour.LIGHT_GREY)
    yield Box(x, BAR_Y, BAR_WIDTH, BAR_HEIGHT, Colour.BLACK)
    yield Box(x, BAR_Y, left, BAR_HEIGHT, Colour.RED)


def _border() -> Iterator[Shape]:
    for inset in range(BORDER_THICKNESS):
        width = CANVAS_WIDTH - 2 * inset
        height = ROAD_VIEW_HEIGHT - 2 * inset
        yield from outline(inset, inset, width, height, Colour.AMBER)
