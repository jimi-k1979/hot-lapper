import math
from collections.abc import Iterator
from enum import Enum, auto
from typing import Final

from hotlapper.domain.canvas import CANVAS_HEIGHT, CANVAS_WIDTH
from hotlapper.domain.font import text_width
from hotlapper.domain.frame import Box, Circle, Shape, Text
from hotlapper.domain.lap_time import format_lap_time, to_lap_time
from hotlapper.domain.layout import CENTRE, bar_back, centred, highlight, outline
from hotlapper.domain.palette import Colour
from hotlapper.domain.pit_stop import Job, PitStop
from hotlapper.domain.race import (
    LIGHT_INTERVAL,
    RED_LIGHTS,
    STRANDED_AFTER,
    Race,
    RaceOutcome,
)


class PauseItem(Enum):
    RESUME = auto()
    RETIRE = auto()


PAUSE_LABELS: Final = {PauseItem.RESUME: "RESUME", PauseItem.RETIRE: "RETIRE"}
PAUSE_WIDTH: Final = 88
PAUSE_HEIGHT: Final = 46
PAUSE_Y: Final = 50
PIT_WIDTH: Final = 112
PIT_HEIGHT: Final = 56
PIT_Y: Final = 40
PIT_ROWS: Final = {
    "FUEL": (Job.PATCH, Job.REFUEL),
    "TYRES": (Job.TYRES,),
    "BODY": (Job.BODY,),
}
PIT_LABEL_X: Final = 8
PIT_BAR_X: Final = 48
PIT_BAR_WIDTH: Final = 56

STRIP_HEIGHT: Final = 13
STRIP_MARGIN: Final = 3
BORDER_THICKNESS: Final = 2
FAULT_Y: Final = STRIP_HEIGHT + 3
FAULT_SPACING: Final = 10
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


def timing_strip_shapes(race: Race) -> Iterator[Shape]:
    lap = f"LAP {race.lap}/{race.lap_count}"
    time = format_lap_time(to_lap_time(race.clock))
    best = f"BEST {format_lap_time(race.best_lap)}"
    best_x = CANVAS_WIDTH - STRIP_MARGIN - text_width(best)
    yield Box(0, 0, CANVAS_WIDTH, STRIP_HEIGHT, Colour.BLACK)
    yield Text(STRIP_MARGIN, STRIP_MARGIN, lap, Colour.WHITE)
    yield centred(time, STRIP_MARGIN, Colour.AMBER)
    yield Text(best_x, STRIP_MARGIN, best, Colour.WHITE)


def overlay_shapes(race: Race, pause: PauseItem | None) -> Iterator[Shape]:
    if race.clock < GREEN_SHOWN_FOR:
        yield from _gantry(race.until_green)
    if _flash_on(race.clock):
        yield from _faults(race)
    if race.outcome is RaceOutcome.STRANDED:
        yield centred("STRANDED", MESSAGE_Y, Colour.RED, scale=2)
    elif race.stranded_timer > 0:
        yield from _off_the_road(race.stranded_timer)
    if race.pit_stop is not None and race.pitting:
        yield from _pit_stop_box(race.pit_stop)
    if pause is not None:
        yield from _pause_menu(pause)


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


def _faults(race: Race) -> Iterator[Shape]:
    faults = [
        (race.punctured, "PUNCTURE", Colour.RED),
        (race.holed_tank, "HOLED TANK", Colour.AMBER),
    ]
    open_faults = [(message, colour) for is_open, message, colour in faults if is_open]
    for row, (message, colour) in enumerate(open_faults):
        yield centred(message, FAULT_Y + row * FAULT_SPACING, colour)


def _flash_on(seconds: float) -> bool:
    return seconds * FLASHES_PER_SECOND % 1 < 0.5


def _off_the_road(timer: float) -> Iterator[Shape]:
    if _flash_on(timer):
        yield from _border()
    yield centred("OFF THE ROAD", MESSAGE_Y, Colour.AMBER)
    x = CENTRE - BAR_WIDTH // 2
    remaining = round(BAR_WIDTH * (1 - timer / STRANDED_AFTER))
    yield from bar_back(x, BAR_Y, BAR_WIDTH, BAR_HEIGHT)
    yield Box(x, BAR_Y, remaining, BAR_HEIGHT, Colour.RED)


def _pit_stop_box(stop: PitStop) -> Iterator[Shape]:
    x = CENTRE - PIT_WIDTH // 2
    yield Box(x, PIT_Y, PIT_WIDTH, PIT_HEIGHT, Colour.BLACK)
    yield centred("PIT STOP", PIT_Y + 6, Colour.WHITE)
    for row, (label, jobs) in enumerate(PIT_ROWS.items()):
        y = PIT_Y + 20 + 11 * row
        yield Text(x + PIT_LABEL_X, y, label, Colour.WHITE)
        done = round(PIT_BAR_WIDTH * stop.progress(*jobs))
        yield from bar_back(x + PIT_BAR_X, y + 1, PIT_BAR_WIDTH, BAR_HEIGHT)
        yield Box(x + PIT_BAR_X, y + 1, done, BAR_HEIGHT, Colour.LIGHT_GREEN)


def _pause_menu(selected: PauseItem) -> Iterator[Shape]:
    x = CENTRE - PAUSE_WIDTH // 2
    yield Box(x, PAUSE_Y, PAUSE_WIDTH, PAUSE_HEIGHT, Colour.BLACK)
    yield centred("PAUSED", PAUSE_Y + 6, Colour.WHITE)
    for row, (item, label) in enumerate(PAUSE_LABELS.items()):
        yield centred(label, PAUSE_Y + 20 + 12 * row, highlight(item is selected))


def _border() -> Iterator[Shape]:
    for inset in range(BORDER_THICKNESS):
        width = CANVAS_WIDTH - 2 * inset
        height = CANVAS_HEIGHT - 2 * inset
        yield from outline(inset, inset, width, height, Colour.AMBER)
