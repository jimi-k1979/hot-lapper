from collections.abc import Iterator
from typing import Final

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.font import text_width
from hotlapper.domain.frame import Box, Shape, Text
from hotlapper.domain.palette import Colour

CENTRE: Final = CANVAS_WIDTH // 2
SELECTED: Final = Colour.AMBER
UNSELECTED: Final = Colour.LIGHT_GREY


def highlight(selected: bool) -> Colour:
    return SELECTED if selected else UNSELECTED


def centred(
    string: str, y: int, colour: Colour, centre: int = CENTRE, scale: int = 1
) -> Text:
    return Text(centre - text_width(string, scale) // 2, y, string, colour, scale)


def outline(x: int, y: int, width: int, height: int, colour: Colour) -> list[Box]:
    return [
        Box(x, y, width, 1, colour),
        Box(x, y + height - 1, width, 1, colour),
        Box(x, y, 1, height, colour),
        Box(x + width - 1, y, 1, height, colour),
    ]


def bar_back(x: int, y: int, width: int, height: int) -> Iterator[Shape]:
    yield Box(x - 1, y - 1, width + 2, height + 2, Colour.LIGHT_GREY)
    yield Box(x, y, width, height, Colour.BLACK)
