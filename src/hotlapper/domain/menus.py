from collections.abc import Iterator, Sequence
from enum import Enum, auto
from typing import Final

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER, CarSpec, durability, pace
from hotlapper.domain.circuit import Circuit
from hotlapper.domain.font import ADVANCES, Font
from hotlapper.domain.frame import Box, Line, MenuFrame, Pixel, Text
from hotlapper.domain.lap_time import LapRecords, LapTime, format_lap_time
from hotlapper.domain.layout import (
    CENTRE,
    SELECTED,
    UNSELECTED,
    centred,
    highlight,
    outline,
)
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import RaceOutcome


class TitleItem(Enum):
    START = auto()
    RESET = auto()
    QUIT = auto()


class Answer(Enum):
    YES = auto()
    NO = auto()


TITLE_LABELS: Final = {
    TitleItem.START: "START",
    TitleItem.RESET: "RESET LAP RECORDS",
    TitleItem.QUIT: "QUIT",
}
CONTROLS: Final = (
    "A S D F  STEER",
    "I K      ACCELERATE  BRAKE",
    "J L      GEAR DOWN  UP",
    "ARROWS   MENUS",
    "ENTER    CHOOSE",
    "ESC      BACK  PAUSE",
    "F11      FULLSCREEN",
)
OUTCOME_LABELS: Final = {
    RaceOutcome.FINISHED: "FINISHED",
    RaceOutcome.OUT_OF_FUEL: "OUT OF FUEL",
    RaceOutcome.BROKEN_DOWN: "BROKEN DOWN",
    RaceOutcome.WRECKED: "WRECKED",
    RaceOutcome.STRANDED: "STRANDED",
    RaceOutcome.RETIRED: "RETIRED",
}

REPORT_TOP: Final = 74
REPORT_SPACING: Final = 11

COLUMN_WIDTH: Final = 84
MAP_TOP: Final = 18
MAP_SIZE: Final = 64
MAP_INSET: Final = 10
CHEQUER: Final = 2

ROW_TOP: Final = 16
ROW_HEIGHT: Final = 58
DETAILS_X: Final = 88
BAR_X: Final = 154
BAR_WIDTH: Final = 90
BAR_HEIGHT: Final = 5
PICTURE_SCALE: Final = 2

CAR_PICTURE: Final = (
    "BBB.............................",
    "BBB.............WW..............",
    ".B.............WWWW.............",
    ".B......BBBBBBBKWWKBBBB.........",
    ".BBBBBBBBBBBBBBBBBBBBBBBBBBB....",
    "..KKKK..BBBBBBBBBBBBBBBB.KKK....",
    ".KKKKKK.BBBBBBBBBBBBBBB.KKKKK.BB",
    ".KKGGKK..BBBBBBBBBBBBB..KKGKKBBB",
    ".KKKKKK.................KKKKK...",
    "..KKKK...................KKK....",
)
PICTURE_COLOURS: Final = {"K": Colour.BLACK, "G": Colour.LIGHT_GREY, "W": Colour.WHITE}


def title_frame(item: TitleItem, reset: Answer | None) -> MenuFrame:
    texts = [centred("HOT LAPPER", 16, Colour.AMBER, scale=3)]
    if reset is None:
        texts.extend(
            centred(label, 56 + 12 * row, highlight(choice is item))
            for row, (choice, label) in enumerate(TITLE_LABELS.items())
        )
    else:
        texts.append(centred("RESET ALL LAP RECORDS?", 60, Colour.WHITE))
        texts.append(centred("YES", 76, highlight(reset is Answer.YES), CENTRE - 24))
        texts.append(centred("NO", 76, highlight(reset is Answer.NO), CENTRE + 24))
    texts.append(centred("CONTROLS", 102, Colour.WHITE))
    texts.extend(
        Text(40, 116 + 10 * row, line, UNSELECTED) for row, line in enumerate(CONTROLS)
    )
    return MenuFrame(background=Colour.BLACK, texts=tuple(texts))


def circuit_select_frame(
    circuits: Sequence[Circuit],
    selected: int,
    records: LapRecords,
    laps: int | None = None,
) -> MenuFrame:
    texts = [centred("CHOOSE A CIRCUIT", 4, Colour.WHITE)]
    boxes: list[Box] = []
    lines: list[Line] = []
    left = (CANVAS_WIDTH - len(circuits) * COLUMN_WIDTH) // 2
    for index, circuit in enumerate(circuits):
        x = left + index * COLUMN_WIDTH
        centre = x + COLUMN_WIDTH // 2
        points = [
            (x + MAP_INSET + round(u * MAP_SIZE), MAP_TOP + round(v * MAP_SIZE))
            for u, v in circuit.outline
        ]
        lines.extend(
            Line(start, end, Colour.WHITE)
            for start, end in zip(points, points[1:] + points[:1], strict=True)
        )
        boxes.extend(_chequer(points[0]))
        if index == selected:
            boxes.extend(outline(x + 2, 14, COLUMN_WIDTH - 4, 108, SELECTED))
        name_lines = _wrap(
            circuit.name.upper(), (COLUMN_WIDTH - 8) // ADVANCES[Font.LARGE]
        )
        texts.extend(
            centred(line, 88 + 9 * row, highlight(index == selected), centre)
            for row, line in enumerate(name_lines)
        )
        record = format_lap_time(records.get(circuit.circuit_id))
        texts.append(centred(record, 110, Colour.WHITE, centre))
    if laps is not None:
        texts.append(centred(f"LAPS  < {laps} >", 150, SELECTED))
    return MenuFrame(
        background=Colour.BLACK,
        texts=tuple(texts),
        boxes=tuple(boxes),
        lines=tuple(lines),
    )


def car_select_frame(selected: int) -> MenuFrame:
    texts = [centred("CHOOSE A CAR", 4, Colour.WHITE)]
    boxes: list[Box] = []
    for index, car in enumerate(CAR_ROSTER):
        y = ROW_TOP + index * ROW_HEIGHT
        if index == selected:
            boxes.extend(outline(2, y, CANVAS_WIDTH - 4, ROW_HEIGHT - 2, SELECTED))
        boxes.append(Box(6, y + 6, 76, 30, Colour.DARK_GREEN))
        boxes.extend(_picture(car, 12, y + 11))
        texts += [
            Text(DETAILS_X, y + 5, car.name, highlight(index == selected)),
            Text(DETAILS_X, y + 14, car.transmission.upper(), UNSELECTED),
            Text(DETAILS_X, y + 24, "PACE", UNSELECTED),
            Text(DETAILS_X, y + 33, "DURABILITY", UNSELECTED),
            Text(8, y + 45, car.description, UNSELECTED),
        ]
        boxes += _bar(y + 25, pace(car), Colour.AMBER)
        boxes += _bar(y + 34, durability(car), Colour.LIGHT_GREEN)
    return MenuFrame(background=Colour.BLACK, texts=tuple(texts), boxes=tuple(boxes))


def results_frame(
    outcome: RaceOutcome,
    lap: int,
    best_lap: LapTime | None,
    record: LapTime | None,
    record_broken: bool,
    report: Sequence[str],
) -> MenuFrame:
    record_label = "NEW LAP RECORD" if record_broken else "LAP RECORD"
    texts = (
        centred("RESULTS", 4, Colour.WHITE),
        centred(f"{OUTCOME_LABELS[outcome]} ON LAP {lap}", 24, Colour.AMBER),
        centred(f"BEST LAP {format_lap_time(best_lap)}", 38, Colour.WHITE),
        centred(
            f"{record_label} {format_lap_time(record)}", 52, highlight(record_broken)
        ),
        centred("MECHANIC'S REPORT", REPORT_TOP, Colour.AMBER),
        *(
            centred(sentence, REPORT_TOP + REPORT_SPACING * row, Colour.WHITE)
            for row, sentence in enumerate(report, 1)
        ),
        centred("ENTER TO CONTINUE", 180, UNSELECTED),
    )
    return MenuFrame(background=Colour.BLACK, texts=texts)


def _bar(y: int, fraction: float, colour: Colour) -> list[Box]:
    return [
        Box(BAR_X - 1, y - 1, BAR_WIDTH + 2, BAR_HEIGHT + 2, Colour.MID_GREY),
        Box(BAR_X, y, BAR_WIDTH, BAR_HEIGHT, Colour.BLACK),
        Box(BAR_X, y, round(BAR_WIDTH * fraction), BAR_HEIGHT, colour),
    ]


def _wrap(string: str, width: int) -> list[str]:
    lines: list[str] = []
    for word in string.split():
        if lines and len(lines[-1]) + 1 + len(word) <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


def _chequer(at: Pixel) -> Iterator[Box]:
    x, y = at
    left, top = x - 2 * CHEQUER - 1, y - CHEQUER - 1
    yield Box(left, top, 4 * CHEQUER + 2, 2 * CHEQUER + 2, Colour.WHITE)
    for row in range(2):
        for column in range(row % 2, 4, 2):
            yield Box(
                left + 1 + column * CHEQUER,
                top + 1 + row * CHEQUER,
                CHEQUER,
                CHEQUER,
                Colour.BLACK,
            )


def _picture(car: CarSpec, x: int, y: int) -> Iterator[Box]:
    colours = {**PICTURE_COLOURS, "B": car.colour}
    for row, pixels in enumerate(CAR_PICTURE):
        for column, pixel in enumerate(pixels):
            if pixel in colours:
                yield Box(
                    x + column * PICTURE_SCALE,
                    y + row * PICTURE_SCALE,
                    PICTURE_SCALE,
                    PICTURE_SCALE,
                    colours[pixel],
                )
