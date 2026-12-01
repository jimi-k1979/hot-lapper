from itertools import groupby
from operator import itemgetter
from typing import Final

from hotlapper.domain.canvas import CANVAS_HEIGHT, CANVAS_WIDTH
from hotlapper.domain.car import CarSpec
from hotlapper.domain.circuit import Circuit
from hotlapper.domain.cockpit import cockpit_shapes, read_dashboard
from hotlapper.domain.frame import Box, RaceFrame
from hotlapper.domain.hazard_view import hazard_polygons, sparkles
from hotlapper.domain.overlay import PauseItem, overlay_shapes, timing_strip_shapes
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import Race
from hotlapper.domain.road import (
    EYE_HEIGHT,
    FOCAL_LENGTH,
    HORIZON,
    road_height,
    road_view,
)
from hotlapper.domain.skyline import SKYLINES
from hotlapper.domain.standing import standing_sprites

PALE_BAND: Final = 8
SKYLINE_DISTANCE: Final = 800


def race_frame(
    circuit: Circuit, car: CarSpec, race: Race, pause: PauseItem | None = None
) -> RaceFrame:
    eye = road_height(circuit, race.distance) + EYE_HEIGHT
    base = HORIZON + round(eye * FOCAL_LENGTH / SKYLINE_DISTANCE)
    haze = base - PALE_BAND
    boxes = [
        Box(0, 0, CANVAS_WIDTH, HORIZON, Colour.SKY),
        Box(0, haze, CANVAS_WIDTH, max(base, HORIZON) - haze, Colour.PALE_SKY),
        *_skyline_boxes(circuit, race, base),
        Box(0, HORIZON, CANVAS_WIDTH, CANVAS_HEIGHT - HORIZON, Colour.DARK_GREEN),
    ]
    dashboard = read_dashboard(car, race)
    road = road_view(circuit, race.distance, race.lateral)
    return RaceFrame(
        boxes=tuple(boxes),
        polygons=(*road.polygons, *hazard_polygons(circuit, race.distance, road)),
        sprites=(
            *sparkles(circuit, race.distance, road),
            *standing_sprites(circuit, race.distance, road),
        ),
        dashboard=dashboard,
        cockpit=tuple(cockpit_shapes(car, dashboard, race.distance)),
        timing_strip=tuple(timing_strip_shapes(race)),
        overlay=tuple(overlay_shapes(race, pause)),
    )


def _skyline_boxes(circuit: Circuit, race: Race, base: int) -> list[Box]:
    strip = SKYLINES[circuit.skyline]
    slide = round(race.heading * FOCAL_LENGTH)
    heights = [strip[(x + slide) % len(strip)] for x in range(CANVAS_WIDTH)]
    boxes: list[Box] = []
    for height, run in groupby(enumerate(heights), key=itemgetter(1)):
        columns = [x for x, _ in run]
        if height:
            boxes.append(
                Box(columns[0], base - height, len(columns), height, Colour.NAVY)
            )
    return boxes
