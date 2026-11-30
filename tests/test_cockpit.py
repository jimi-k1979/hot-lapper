import math
from itertools import pairwise

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER, CarSpec
from hotlapper.domain.font import FONTS, Font
from hotlapper.domain.frame import Box, Circle, Line, Pixel, Polygon, Shape, Text
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from tests.fakes import make_circuit

AUTOMATIC, MANUAL, _ = CAR_ROSTER
CIRCUIT = make_circuit("Test Park", 1000)
ROAD = {Colour.MID_GREY, Colour.DARK_GREY}
FULL_SCALE_SPEED = 89.408
STEP = 1 / 60

each_car = pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)


def cockpit(car: CarSpec = MANUAL, race: Race | None = None) -> tuple[Shape, ...]:
    return race_frame(CIRCUIT, car, race or Race(distance=0)).cockpit


def polygons(shapes: tuple[Shape, ...], colour: Colour) -> list[Polygon]:
    return [s for s in shapes if isinstance(s, Polygon) and s.colour is colour]


def lines(shapes: tuple[Shape, ...], colour: Colour) -> list[Line]:
    return [s for s in shapes if isinstance(s, Line) and s.colour is colour]


def texts(shapes: tuple[Shape, ...]) -> list[Text]:
    return [shape for shape in shapes if isinstance(shape, Text)]


def bodywork(shapes: tuple[Shape, ...], car: CarSpec) -> Polygon:
    return polygons(shapes, car.colour)[0]


def panel(shapes: tuple[Shape, ...]) -> Polygon:
    [panel] = polygons(shapes, Colour.NAVY)
    return panel


def tyres(shapes: tuple[Shape, ...]) -> list[Polygon]:
    middle = CANVAS_WIDTH / 2
    return [
        polygon
        for polygon in polygons(shapes, Colour.BLACK)
        if all(x < middle for x, _ in polygon.points)
        or all(x > middle for x, _ in polygon.points)
    ]


def span_at(polygon: Polygon, row: int) -> tuple[float, float]:
    crossings = [
        x0 + (x1 - x0) * (row - y0) / (y1 - y0) if y0 != y1 else x
        for (x0, y0), (x1, y1) in pairwise((*polygon.points, polygon.points[0]))
        if min(y0, y1) <= row <= max(y0, y1)
        for x in (x0, x1)
    ]
    return min(crossings), max(crossings)


@each_car
def test_the_bodywork_is_one_curve_edge_to_edge_highest_in_the_middle(
    car: CarSpec,
) -> None:
    body = bodywork(cockpit(car), car)
    *edge, _, _ = body.points
    heights = [y for _, y in edge]
    middle = len(edge) // 2

    assert (edge[0][0], edge[-1][0]) == (0, CANVAS_WIDTH)
    assert heights[: middle + 1] == sorted(heights[: middle + 1], reverse=True)
    assert heights[middle:] == sorted(heights[middle:])
    assert heights[middle] < heights[0]
    assert heights == heights[::-1]


@each_car
def test_the_trim_follows_the_top_edge_of_the_bodywork(car: CarSpec) -> None:
    shapes = cockpit(car)
    body = bodywork(shapes, car)
    *edge, _, _ = body.points
    trim = [(line.start, line.end) for line in lines(shapes, car.trim)]

    assert car.trim is not car.colour
    assert set(pairwise(edge)) <= set(trim)


def test_only_the_tops_of_the_two_front_tyres_show() -> None:
    shapes = cockpit()
    body = bodywork(shapes, MANUAL)
    *edge, _, _ = body.points
    found = tyres(shapes)

    assert len(found) == 2
    for tyre in found:
        left, right = min(x for x, _ in tyre.points), max(x for x, _ in tyre.points)
        over = [y for x, y in edge if left <= x <= right]
        assert min(y for _, y in tyre.points) < min(over)
        assert max(y for _, y in tyre.points) >= max(over)
        assert shapes.index(tyre) < shapes.index(body)


def tread(shapes: tuple[Shape, ...]) -> list[Line]:
    return lines(shapes, Colour.NAVY)


@given(distance=st.floats(0, 1000))
def test_the_tread_stays_inside_the_tyres(distance: float) -> None:
    shapes = cockpit(race=Race(distance=distance))
    treads = tread(shapes)

    assert treads
    for line in treads:
        (left, y), (right, end_y) = line.start, line.end
        assert y == end_y
        assert left < right
        assert any(
            min(row for _, row in tyre.points)
            <= y
            <= max(row for _, row in tyre.points)
            and span_at(tyre, y)[0] < left
            and right < span_at(tyre, y)[1]
            for tyre in tyres(shapes)
        )


def tread_rows(distance: float) -> list[int]:
    return sorted({line.start[1] for line in tread(cockpit(race=Race(distance)))})


def test_the_tread_rolls_forwards_even_at_full_scale_speed() -> None:
    first, second, *_ = tread_rows(0)
    gap = second - first
    for step in range(60):
        before = tread_rows(step * FULL_SCALE_SPEED * STEP)
        after = tread_rows((step + 1) * FULL_SCALE_SPEED * STEP)
        moved_up = (before[0] - after[0]) % gap
        assert 0 < moved_up <= gap / 2


@each_car
def test_no_part_of_the_cockpit_shares_a_colour_with_the_road(car: CarSpec) -> None:
    assert not {shape.colour for shape in cockpit(car)} & ROAD


def extent(shape: Shape) -> tuple[Pixel, Pixel]:
    match shape:
        case Box(x=x, y=y, width=width, height=height):
            return (x, y), (x + width - 1, y + height - 1)
        case Circle(centre=(x, y), radius=radius):
            return (x - radius, y - radius), (x + radius, y + radius)
        case Line(start=start, end=end):
            (x0, y0), (x1, y1) = start, end
            return (min(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1))
        case Text(x=x, y=y, string=string):
            return (x, y), (x + 4 * len(string) - 2, y + 4)
        case Polygon(points=points):
            across = [x for x, _ in points]
            down = [y for _, y in points]
            return (min(across), min(down)), (max(across), max(down))


@pytest.mark.parametrize("steering", range(-2, 3))
def test_every_instrument_is_inside_the_panel(steering: int) -> None:
    race = Race(distance=0, steering=steering, revs=11000, speed=FULL_SCALE_SPEED)
    shapes = cockpit(race=race)
    outline = panel(shapes)
    instruments = shapes[shapes.index(outline) + 1 :]

    assert instruments
    for shape in instruments:
        (left, top), (right, _) = extent(shape)
        panel_left, panel_right = span_at(outline, max(top, extent(outline)[0][1]))
        assert top > extent(outline)[0][1]
        assert panel_left < left
        assert right < panel_right


def test_the_panel_is_narrow_with_rounded_top_corners() -> None:
    outline = panel(cockpit())
    (left, top), (right, _) = extent(outline)
    top_left, top_right = span_at(outline, top)

    assert right - left < CANVAS_WIDTH * 2 / 3
    assert left + 10 < top_left < top_right < right - 10


@pytest.mark.parametrize(
    ("steering", "degrees"), [(-2, -70), (-1, -35), (0, 0), (1, 35), (2, 70)]
)
def test_the_wheels_red_mark_turns_35_degrees_per_step(
    steering: int, degrees: int
) -> None:
    shapes = cockpit(race=Race(distance=0, steering=steering))
    circles = [shape for shape in shapes if isinstance(shape, Circle)]
    [rim] = [circle for circle in circles if circle.thickness]
    [mark] = [circle for circle in circles if circle.colour is Colour.RED]
    across = mark.centre[0] - rim.centre[0]
    up = rim.centre[1] - mark.centre[1]

    assert math.degrees(math.atan2(across, up)) == pytest.approx(degrees, abs=2)


def needle(shapes: tuple[Shape, ...], label: str) -> Line:
    [text] = [text for text in texts(shapes) if text.string == label]
    instruments = shapes[shapes.index(panel(shapes)) + 1 :]
    return min(
        lines(instruments, Colour.AMBER), key=lambda line: abs(line.start[0] - text.x)
    )


@pytest.mark.parametrize(
    ("label", "empty", "half", "full"),
    [
        (
            "MPH",
            Race(distance=0),
            Race(distance=0, speed=FULL_SCALE_SPEED / 2),
            Race(distance=0, speed=FULL_SCALE_SPEED),
        ),
        (
            "RPM",
            Race(distance=0, revs=0),
            Race(distance=0, revs=MANUAL.max_revs / 2),
            Race(distance=0, revs=MANUAL.max_revs),
        ),
    ],
)
def test_the_needles_sweep_clockwise_from_lower_left_to_lower_right(
    label: str, empty: Race, half: Race, full: Race
) -> None:
    low, middle, high = (
        needle(cockpit(race=race), label) for race in (empty, half, full)
    )
    x, y = low.start

    assert low.end[0] < x
    assert low.end[1] > y
    assert middle.end[0] == x
    assert middle.end[1] < y
    assert high.end[0] > x
    assert high.end[1] > y


def test_needles_stop_at_the_end_of_the_dial() -> None:
    at_the_end = cockpit(race=Race(distance=0, revs=MANUAL.max_revs))
    past_it = cockpit(race=Race(distance=0, revs=MANUAL.max_revs * 1.5))

    assert needle(past_it, "RPM") == needle(at_the_end, "RPM")


def test_only_the_rev_dial_has_a_red_zone() -> None:
    shapes = cockpit(AUTOMATIC)
    [zone] = polygons(shapes, Colour.RED)
    hub_x, _ = needle(shapes, "RPM").start

    assert all(x > hub_x for x, _ in zone.points)


@each_car
def test_the_red_zone_runs_from_the_redline_to_max_revs(car: CarSpec) -> None:
    at_redline = cockpit(car, Race(distance=0, revs=car.redline))
    at_max = cockpit(car, Race(distance=0, revs=car.max_revs))
    zone = polygons(at_redline, Colour.RED)[-1]
    outer = zone.points[: len(zone.points) // 2]
    (x, y), tip = needle(at_max, "RPM").start, needle(at_max, "RPM").end

    assert tip == (x + 11, y + 11)
    assert math.dist(outer[0], needle(at_redline, "RPM").end) < 2
    assert math.dist(outer[-1], tip) < 2


def test_the_gear_is_in_the_middle_of_the_hub() -> None:
    shapes = cockpit()
    [rim] = [s for s in shapes if isinstance(s, Circle) and s.thickness]
    [gear] = [text for text in texts(shapes) if text.string == "1"]
    (left, top), (right, bottom) = extent(gear)

    assert ((left + right) // 2, (top + bottom) // 2) == rim.centre


def test_the_spokes_turn_with_the_wheel() -> None:
    def spoke_angles(steering: int) -> list[float]:
        shapes = cockpit(race=Race(distance=0, steering=steering))
        return [
            math.degrees(math.atan2(s.end[0] - s.start[0], s.start[1] - s.end[1]))
            for s in shapes
            if isinstance(s, Line) and s.thickness > 1
        ]

    for straight, turned in zip(spoke_angles(0), spoke_angles(1), strict=True):
        assert (turned - straight) % 360 == pytest.approx(35, abs=2)


def test_the_heat_bar_is_missing_from_the_automatic() -> None:
    automatic = {text.string for text in texts(cockpit(AUTOMATIC))}
    manual = {text.string for text in texts(cockpit(MANUAL))}

    assert manual - automatic == {"H", "1"}
    assert automatic - manual == {"A"}


def test_the_heat_bar_is_on_the_left_and_the_fuel_bar_on_the_right() -> None:
    at = {text.string: text.x for text in texts(cockpit())}

    assert at["H"] < at["MPH"] < at["RPM"] < at["F"]


def bar_fills(shapes: tuple[Shape, ...], label: str) -> list[Box]:
    [text] = [text for text in texts(shapes) if text.string == label]
    return [
        shape
        for shape in shapes
        if isinstance(shape, Box)
        and shape.colour in {Colour.LIGHT_GREEN, Colour.AMBER, Colour.RED}
        and abs(shape.x - text.x) <= 2
    ]


def test_the_fuel_bar_drains_downwards() -> None:
    [full] = bar_fills(cockpit(race=Race(distance=0, fuel=1)), "F")
    [half] = bar_fills(cockpit(race=Race(distance=0, fuel=0.5)), "F")

    assert half.height == full.height / 2
    assert half.y + half.height == full.y + full.height


@pytest.mark.parametrize(("fuel", "colour"), [(0.5, Colour.AMBER), (0.1, Colour.RED)])
def test_the_fuel_bar_turns_red_when_low(fuel: float, colour: Colour) -> None:
    [bar] = bar_fills(cockpit(race=Race(distance=0, fuel=fuel)), "F")

    assert bar.colour is colour


@pytest.mark.parametrize(
    ("heat", "height", "colour"),
    [
        (0.0, 0, Colour.LIGHT_GREEN),
        (0.5, 13, Colour.AMBER),
        (1.0, 26, Colour.RED),
    ],
)
def test_the_heat_bar_fills_and_changes_colour_as_the_engine_heats(
    heat: float, height: int, colour: Colour
) -> None:
    [bar] = bar_fills(cockpit(race=Race(distance=0, heat=heat)), "H")

    assert (bar.height, bar.colour) == (height, colour)


@pytest.mark.parametrize(
    ("wear", "colour"),
    [(0.0, Colour.LIGHT_GREEN), (0.5, Colour.AMBER), (0.9, Colour.RED)],
)
def test_the_condition_bars_shrink_and_change_colour_with_wear(
    wear: float, colour: Colour
) -> None:
    race = Race(distance=0, engine_wear=wear, tyre_wear=wear, body_damage=wear)
    new = cockpit()
    worn = cockpit(race=race)

    for label in ("ENG", "TYRE", "BODY"):
        [full] = bar_fills(new, label)
        [left] = bar_fills(worn, label)
        assert left.colour is colour
        assert left.width == round(full.width * (1 - wear))


@each_car
def test_all_dashboard_text_is_in_the_small_font(car: CarSpec) -> None:
    for text in texts(cockpit(car)):
        assert text.font is Font.SMALL
        assert set(text.string) <= FONTS[Font.SMALL].keys()


def test_the_small_font_is_three_by_five() -> None:
    for glyph in FONTS[Font.SMALL].values():
        assert [len(row) for row in glyph] == [3] * 5
