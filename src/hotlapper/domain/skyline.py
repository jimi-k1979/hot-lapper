import math
from collections.abc import Iterator, Mapping
from typing import Final

type Shape = Iterator[tuple[int, int]]

SKYLINE_WIDTH: Final = 804
GROUND: Final = 2
TREETOPS: Final = (0, 1, 3, 1, 0, 2, 4, 2, 1, 2, 1)


def _block(x: int, width: int, height: int) -> Shape:
    for column in range(x, x + width):
        yield column, height


def _mound(x: int, width: int, height: int) -> Shape:
    radius = width / 2
    for column in range(width):
        across = (column + 0.5 - radius) / radius
        yield x + column, round(height * math.sqrt(1 - across * across))


def _gable(x: int, width: int, eaves: int, ridge: int) -> Shape:
    for column in range(width):
        from_edge = min(column, width - 1 - column)
        yield x + column, eaves + round((ridge - eaves) * 2 * from_edge / (width - 1))


def _wooded(hill: Shape) -> Shape:
    for column, height in hill:
        yield column, height + TREETOPS[column % len(TREETOPS)]


def _skyline(*shapes: Shape) -> tuple[int, ...]:
    heights = [GROUND] * SKYLINE_WIDTH
    for shape in shapes:
        for column, height in shape:
            x = column % SKYLINE_WIDTH
            heights[x] = max(heights[x], height)
    return tuple(heights)


AIRFIELD: Final = _skyline(
    _mound(0, 40, 8),
    _mound(28, 34, 11),
    _mound(56, 50, 7),
    _block(150, 70, 6),
    _mound(150, 70, 12),
    _block(226, 70, 6),
    _mound(226, 70, 12),
    _block(330, 8, 16),
    _block(333, 2, 24),
    _block(345, 40, 5),
    _mound(420, 26, 9),
    _mound(440, 40, 12),
    _mound(474, 30, 8),
    _mound(500, 60, 10),
    _block(610, 30, 7),
    _block(616, 18, 9),
    _mound(680, 44, 9),
    _mound(716, 36, 13),
    _mound(748, 60, 8),
)

LAKESIDE_TOWN: Final = _skyline(
    _gable(20, 21, 6, 11),
    _gable(41, 17, 7, 11),
    _gable(58, 25, 6, 13),
    _gable(88, 19, 5, 10),
    _block(112, 11, 16),
    _gable(112, 11, 16, 28),
    _gable(123, 35, 8, 13),
    _gable(162, 17, 6, 10),
    _gable(179, 23, 7, 12),
    _block(206, 27, 11),
    _block(209, 3, 14),
    _gable(236, 19, 5, 9),
    _mound(290, 130, 9),
    _mound(370, 160, 14),
    _mound(490, 110, 8),
    _block(630, 60, 4),
    _block(638, 1, 13),
    _block(649, 1, 16),
    _block(661, 1, 12),
    _block(674, 1, 15),
    _block(683, 1, 11),
    _gable(700, 23, 6, 11),
    _block(730, 30, 7),
    _gable(736, 17, 7, 12),
    _mound(766, 50, 7),
)

WOODED_HILLS: Final = _skyline(
    _wooded(_mound(-60, 230, 17)),
    _wooded(_mound(110, 170, 11)),
    _wooded(_mound(220, 250, 24)),
    _wooded(_mound(400, 150, 13)),
    _wooded(_mound(500, 210, 20)),
    _wooded(_mound(650, 140, 10)),
)

SKYLINES: Final[Mapping[str, tuple[int, ...]]] = {
    "airfield": AIRFIELD,
    "lakeside-town": LAKESIDE_TOWN,
    "wooded-hills": WOODED_HILLS,
}
