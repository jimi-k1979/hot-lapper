import math
from collections.abc import Iterator
from typing import Final

from hotlapper.domain.canvas import CANVAS_HEIGHT, CANVAS_WIDTH
from hotlapper.domain.frame import Box, Circle, Shape
from hotlapper.domain.layout import CENTRE, bar_back, centred, outline
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import (
    LIGHT_INTERVAL,
    RED_LIGHTS,
    STRANDED_AFTER,
    Race,
    RaceOutcome,
)

BORDER_THICKNESS: Final = 2
FLASHES_PER_SECOND: Final = 2
MESSAGE_Y: Final = 54
BAR_Y: Final = 65
BAR_WIDTH: Final = 80
BAR_HEIGHT: Final = 5
GREEN_SHOWN_FOR: Final = 1.5
GANTRY_WIDTH: Final = 88
GANTRY_HEIGHT: Final = 24
GANTRY_Y: Final = 22
LIGHT_SPACING: Final = 20
LIGHT_RADIUS: Final = 8


def overlay_shapes(race: Race) -> Iterator[Shape]:
    if race.clock < GREEN_SHOWN_FOR:
        yield from _gantry(race.until_green)
    if race.outcome is RaceOutcome.STRANDED:
        yield centred("STRANDED", MESSAGE_Y, Colour.RED, scale=2)
    elif race.stranded_timer > 0:
        yield from _off_the_road(race.stranded_timer)


def _gantry(until_green: float) -> Iterator[Shape]:
    x = CENTRE - GANTRY_WIDTH // 2
    yield Box(x, GANTRY_Y, GANTRY_WIDTH, GANTRY_HEIGHT, Colour.BLACK)
    for light, colour in enumerate(_light_colours(until_green)):
        across = round((light - RED_LIGHTS / 2) * LIGHT_SPACING)
        centre = (CENTRE + across, GANTRY_Y + GANTRY_HEIGHT // 2)
        yield Circle(centre, LIGHT_RADIUS, colour)


def _light_colours(until_green: float) -> list[Colour]:
    if until_green <= 0:
        return [Colour.DARK_GREY] * RED_LIGHTS + [Colour.LIGHT_GREEN]
    still_to_come = math.ceil(until_green / LIGHT_INTERVAL)
    reds = RED_LIGHTS + 1 - still_to_come
    return [Colour.RED] * reds + [Colour.DARK_GREY] * still_to_come


def _off_the_road(timer: float) -> Iterator[Shape]:
    if timer * FLASHES_PER_SECOND % 1 < 0.5:
        yield from _border()
    yield centred("OFF THE ROAD", MESSAGE_Y, Colour.AMBER)
    x = CENTRE - BAR_WIDTH // 2
    remaining = round(BAR_WIDTH * (1 - timer / STRANDED_AFTER))
    yield from bar_back(x, BAR_Y, BAR_WIDTH, BAR_HEIGHT)
    yield Box(x, BAR_Y, remaining, BAR_HEIGHT, Colour.RED)


def _border() -> Iterator[Shape]:
    for inset in range(BORDER_THICKNESS):
        width = CANVAS_WIDTH - 2 * inset
        height = CANVAS_HEIGHT - 2 * inset
        yield from outline(inset, inset, width, height, Colour.AMBER)
