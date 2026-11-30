import math
from collections.abc import Iterator
from itertools import pairwise
from typing import Final

from hotlapper.domain.canvas import CANVAS_HEIGHT, CANVAS_WIDTH
from hotlapper.domain.car import CarSpec, Transmission
from hotlapper.domain.circuit import Metres
from hotlapper.domain.font import Font, text_width
from hotlapper.domain.frame import (
    Box,
    Circle,
    Dashboard,
    Line,
    Pixel,
    Polygon,
    Shape,
    Text,
)
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race

MPH_PER_METRE_PER_SECOND: Final = 3600 / 1609.344
FULL_SCALE_MPH: Final = 200
DEGREES_PER_STEERING_STEP: Final = 35

CENTRE: Final = CANVAS_WIDTH // 2

BODYWORK_TOP: Final = 116
BODYWORK_DROP: Final = 0.0014
BODYWORK_STEP: Final = 8

TYRE_CENTRES: Final = (30, CANVAS_WIDTH - 30)
TYRE_HALF_WIDTH: Final = 22
TYRE_TOP: Final = 100
TYRE_BOTTOM: Final = 143
TYRE_ROUNDING: Final = 10
TREAD_GAP: Final = 6
TREAD_MARGIN: Final = 3
TREAD_PIXELS_PER_METRE: Final = 1.5

PANEL_LEFT: Final = 56
PANEL_RIGHT: Final = CANVAS_WIDTH - PANEL_LEFT
PANEL_TOP: Final = 130
PANEL_ROUNDING: Final = 30

DIAL_RADIUS: Final = 17
DIAL_Y: Final = 160
MARK_OUTER: Final = DIAL_RADIUS - 1
MARK_INNER: Final = DIAL_RADIUS - 3
SPEED_X: Final = 88
REVS_X: Final = CANVAS_WIDTH - SPEED_X
DIAL_START: Final = -135
DIAL_SWEEP: Final = 270
DIAL_MARKS: Final = 10
RED_ZONE_POINTS: Final = 5

LEVEL_Y: Final = 152
LEVEL_WIDTH: Final = 4
LEVEL_HEIGHT: Final = 26
HEAT_X: Final = 64
FUEL_X: Final = 188
LOW_FUEL: Final = 0.2

CONDITION_X: Final = 92
CONDITION_Y: Final = 132
CONDITION_SPACING: Final = 26
CONDITION_WIDTH: Final = 18
CONDITION_HEIGHT: Final = 2
AMBER_FROM: Final = 0.4
RED_FROM: Final = 0.75

WHEEL: Final = (CENTRE, 178)
WHEEL_RADIUS: Final = 26
RIM_THICKNESS: Final = 4
SPOKE_THICKNESS: Final = 3
SPOKES: Final = (90, 180, 270)
MARK_RADIUS: Final = 2
HUB_RADIUS: Final = 8


def read_dashboard(car: CarSpec, race: Race) -> Dashboard:
    automatic = car.transmission is Transmission.AUTOMATIC
    return Dashboard(
        mph=race.speed * MPH_PER_METRE_PER_SECOND,
        revs=race.revs,
        redline=car.redline,
        max_revs=car.max_revs,
        gear="A" if automatic else str(race.gear),
        steering=race.steering,
        heat=None if automatic else race.heat,
        fuel=race.fuel,
        engine_wear=race.engine_wear,
        tyre_wear=race.tyre_wear,
        body_damage=race.body_damage,
    )


def cockpit_shapes(
    car: CarSpec, dashboard: Dashboard, distance: Metres
) -> Iterator[Shape]:
    for centre in TYRE_CENTRES:
        yield from _tyre(centre, distance)
    yield from _bodywork(car)
    yield from _panel()
    yield from _dial(SPEED_X, "MPH", dashboard.mph / FULL_SCALE_MPH)
    yield from _dial(
        REVS_X,
        "RPM",
        dashboard.revs / dashboard.max_revs,
        dashboard.redline / dashboard.max_revs,
    )
    if dashboard.heat is not None:
        yield from _level(HEAT_X, "H", dashboard.heat, _warning(dashboard.heat))
    fuel_colour = Colour.AMBER if dashboard.fuel > LOW_FUEL else Colour.RED
    yield from _level(FUEL_X, "F", dashboard.fuel, fuel_colour)
    yield from _condition(0, "ENG", dashboard.engine_wear)
    yield from _condition(1, "TYRE", dashboard.tyre_wear)
    yield from _condition(2, "BODY", dashboard.body_damage)
    yield from _wheel(dashboard.steering, dashboard.gear)


def _tyre(centre: int, distance: Metres) -> Iterator[Shape]:
    left, right = centre - TYRE_HALF_WIDTH, centre + TYRE_HALF_WIDTH
    yield Polygon(
        _rounded_top(left, TYRE_TOP, right, TYRE_BOTTOM, TYRE_ROUNDING), Colour.BLACK
    )
    roll = int(distance * TREAD_PIXELS_PER_METRE) % TREAD_GAP
    for depth in range(TREAD_GAP - roll, TYRE_BOTTOM - TYRE_TOP, TREAD_GAP):
        inset = TREAD_MARGIN + math.ceil(_rounding_inset(depth, TYRE_ROUNDING))
        y = TYRE_TOP + depth
        yield Line((left + inset, y), (right - inset, y), Colour.NAVY)


def _bodywork(car: CarSpec) -> Iterator[Shape]:
    edge = [
        (x, round(BODYWORK_TOP + BODYWORK_DROP * (x - CENTRE) ** 2))
        for x in range(0, CANVAS_WIDTH + 1, BODYWORK_STEP)
    ]
    corners = ((CANVAS_WIDTH, CANVAS_HEIGHT), (0, CANVAS_HEIGHT))
    yield Polygon((*edge, *corners), car.colour)
    for start, end in pairwise(edge):
        yield Line(start, end, car.trim)


def _panel() -> Iterator[Shape]:
    for border, colour in enumerate((Colour.BLACK, Colour.NAVY)):
        yield Polygon(
            _rounded_top(
                PANEL_LEFT + border,
                PANEL_TOP + border,
                PANEL_RIGHT - border,
                CANVAS_HEIGHT,
                PANEL_ROUNDING - border,
            ),
            colour,
        )


def _dial(
    x: int, label: str, reading: float, red_from: float | None = None
) -> Iterator[Shape]:
    centre = (x, DIAL_Y)
    yield Circle(centre, DIAL_RADIUS + 1, Colour.LIGHT_GREY)
    yield Circle(centre, DIAL_RADIUS, Colour.BLACK)
    for mark in range(DIAL_MARKS + 1):
        angle = _dial_angle(mark / DIAL_MARKS)
        yield Line(
            _around(centre, MARK_INNER, angle),
            _around(centre, MARK_OUTER, angle),
            Colour.WHITE,
        )
    if red_from is not None:
        step = (1 - red_from) / (RED_ZONE_POINTS - 1)
        angles = [_dial_angle(red_from + n * step) for n in range(RED_ZONE_POINTS)]
        outer = [_around(centre, MARK_OUTER, angle) for angle in angles]
        inner = [_around(centre, MARK_INNER, angle) for angle in angles]
        yield Polygon((*outer, *reversed(inner)), Colour.RED)
    yield _label(label, x, DIAL_Y + 5, Colour.LIGHT_GREY)
    tip = _around(centre, DIAL_RADIUS - 2, _dial_angle(min(reading, 1)))
    yield Line(centre, tip, Colour.AMBER)


def _level(x: int, label: str, level: float, colour: Colour) -> Iterator[Shape]:
    filled = round(LEVEL_HEIGHT * level)
    yield from _bar_back(x, LEVEL_Y, LEVEL_WIDTH, LEVEL_HEIGHT)
    yield Box(x, LEVEL_Y + LEVEL_HEIGHT - filled, LEVEL_WIDTH, filled, colour)
    below = LEVEL_Y + LEVEL_HEIGHT + 4
    yield _label(label, x + LEVEL_WIDTH // 2, below, Colour.WHITE)


def _condition(position: int, label: str, harm: float) -> Iterator[Shape]:
    x = CONDITION_X + position * CONDITION_SPACING
    y = CONDITION_Y + 7
    yield Text(x, CONDITION_Y, label, Colour.WHITE, font=Font.SMALL)
    yield from _bar_back(x, y, CONDITION_WIDTH, CONDITION_HEIGHT)
    filled = round(CONDITION_WIDTH * (1 - harm))
    yield Box(x, y, filled, CONDITION_HEIGHT, _warning(harm))


def _wheel(steering: int, gear: str) -> Iterator[Shape]:
    turned = steering * DEGREES_PER_STEERING_STEP
    yield Circle(WHEEL, WHEEL_RADIUS, Colour.LIGHT_GREY, RIM_THICKNESS)
    for spoke in SPOKES:
        end = _around(WHEEL, WHEEL_RADIUS - RIM_THICKNESS // 2, turned + spoke)
        yield Line(WHEEL, end, Colour.LIGHT_GREY, SPOKE_THICKNESS)
    mark = _around(WHEEL, WHEEL_RADIUS - MARK_RADIUS, turned)
    yield Circle(mark, MARK_RADIUS, Colour.RED)
    yield Circle(WHEEL, HUB_RADIUS, Colour.BLACK)
    x, y = WHEEL
    yield _label(gear, x, y - 2, Colour.AMBER)


def _warning(severity: float) -> Colour:
    if severity < AMBER_FROM:
        return Colour.LIGHT_GREEN
    return Colour.AMBER if severity < RED_FROM else Colour.RED


def _bar_back(x: int, y: int, width: int, height: int) -> Iterator[Shape]:
    yield Box(x - 1, y - 1, width + 2, height + 2, Colour.LIGHT_GREY)
    yield Box(x, y, width, height, Colour.BLACK)


def _label(string: str, centre: int, y: int, colour: Colour) -> Text:
    x = centre - text_width(string, font=Font.SMALL) // 2
    return Text(x, y, string, colour, font=Font.SMALL)


def _dial_angle(fraction: float) -> float:
    return DIAL_START + DIAL_SWEEP * fraction


def _around(centre: Pixel, radius: float, clockwise_degrees: float) -> Pixel:
    x, y = centre
    angle = math.radians(clockwise_degrees)
    return round(x + radius * math.sin(angle)), round(y - radius * math.cos(angle))


def _rounded_top(
    left: int, top: int, right: int, bottom: int, rounding: int
) -> tuple[Pixel, ...]:
    insets = [
        (round(_rounding_inset(depth, rounding)), top + depth)
        for depth in range(rounding, -1, -1)
    ]
    return (
        (left, bottom),
        *((left + inset, y) for inset, y in insets),
        *((right - inset, y) for inset, y in reversed(insets)),
        (right, bottom),
    )


def _rounding_inset(depth: int, rounding: int) -> float:
    above = max(0, rounding - depth)
    return rounding - math.sqrt(rounding**2 - above**2)
