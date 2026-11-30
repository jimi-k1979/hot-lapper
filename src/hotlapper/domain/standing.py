from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from operator import attrgetter
from typing import Final

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.circuit import Circuit, HazardKind, Metres, SceneryKind, Side
from hotlapper.domain.frame import Sprite
from hotlapper.domain.pictures import Picture
from hotlapper.domain.road import NEAR_PLANE, RoadView

SCENERY_PICTURES: Final[Mapping[SceneryKind, Picture]] = {
    SceneryKind.TREE: Picture.TREE,
    SceneryKind.BUSH: Picture.BUSH,
    SceneryKind.MARQUEE: Picture.MARQUEE,
    SceneryKind.GRANDSTAND: Picture.GRANDSTAND,
    SceneryKind.MARKER_POST: Picture.MARKER_POST,
}
ARROW_PICTURES: Final[Mapping[Side, Picture]] = {
    Side.LEFT: Picture.ARROW_LEFT,
    Side.RIGHT: Picture.ARROW_RIGHT,
}
SIZES: Final[Mapping[Picture, tuple[Metres, Metres]]] = {
    Picture.TREE: (4.8, 8),
    Picture.BUSH: (3, 1.5),
    Picture.MARQUEE: (12, 4.6),
    Picture.GRANDSTAND: (14, 6),
    Picture.MARKER_POST: (0.8, 2.4),
    Picture.ARROW_LEFT: (2.4, 1.8),
    Picture.ARROW_RIGHT: (2.4, 1.8),
    Picture.ROCK: (0.45, 0.3),
}

ROCK_PLACES: Final = (
    (0.15, -0.25),
    (0.25, 0.2),
    (0.45, -0.05),
    (0.6, 0.3),
    (0.7, -0.3),
    (0.85, 0.1),
)


@dataclass(frozen=True, slots=True)
class _Standing:
    picture: Picture
    ahead: Metres
    across: Metres
    on_road: bool = False


def standing_sprites(
    circuit: Circuit, distance: Metres, road: RoadView
) -> Iterator[Sprite]:
    standing = _standing(circuit, distance)
    for item in sorted(standing, key=attrgetter("ahead"), reverse=True):
        sprite = _sprite(item, road)
        if sprite is not None:
            yield sprite


def _standing(circuit: Circuit, distance: Metres) -> Iterator[_Standing]:
    for item in circuit.scenery:
        ahead = (item.at - distance) % circuit.length
        yield _Standing(SCENERY_PICTURES[item.kind], ahead, item.across)
    for arrow in circuit.corner_arrows:
        ahead = (arrow.at - distance) % circuit.length
        yield _Standing(ARROW_PICTURES[arrow.turn], ahead, arrow.across)
    for hazard in circuit.hazards:
        if hazard.kind is HazardKind.ROCKS:
            for along, across in ROCK_PLACES:
                at = hazard.at + along * hazard.length
                yield _Standing(
                    Picture.ROCK,
                    (at - distance) % circuit.length,
                    hazard.across + across * hazard.width,
                    on_road=True,
                )


def _sprite(item: _Standing, road: RoadView) -> Sprite | None:
    if item.ahead < NEAR_PLANE:
        return None
    place = road.spot_on_road if item.on_road else road.spot
    spot = place(item.ahead, item.across)
    if spot is None:
        return None
    metres_wide, metres_high = SIZES[item.picture]
    width = max(1, round(metres_wide * spot.scale))
    height = max(1, round(metres_high * spot.scale))
    x, y = round(spot.x - width / 2), round(spot.y) - height
    hidden_below = round(spot.hidden_below)
    if x + width <= 0 or x >= CANVAS_WIDTH or y >= hidden_below:
        return None
    return Sprite(item.picture, x, y, width, height, hidden_below)
