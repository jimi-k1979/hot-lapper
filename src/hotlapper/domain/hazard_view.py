import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from operator import itemgetter
from typing import Final

from hotlapper.domain.canvas import CANVAS_HEIGHT
from hotlapper.domain.circuit import Circuit, Hazard, HazardKind, Metres
from hotlapper.domain.frame import Polygon, Sprite
from hotlapper.domain.palette import Colour
from hotlapper.domain.pictures import Picture
from hotlapper.domain.road import NEAR_PLANE, RoadView, Spot

GLINTS_PER_METRE: Final = 1.5
GLINT_TURNS: Final = 4
SPARKLE_SIZE: Final = 5

type PatchPoint = tuple[float, float]


@dataclass(frozen=True, slots=True)
class _Piece:
    colour: Colour
    outline: tuple[PatchPoint, ...]

    @property
    def middle(self) -> PatchPoint:
        alongs, acrosses = zip(*self.outline, strict=True)
        return sum(alongs) / len(alongs), sum(acrosses) / len(acrosses)


def _ragged(
    colour: Colour,
    middle: PatchPoint,
    length: float,
    width: float,
    edge: tuple[float, ...],
) -> _Piece:
    along, across = middle
    angles = [math.tau * corner / len(edge) for corner in range(len(edge))]
    return _Piece(
        colour,
        tuple(
            (
                along + math.cos(angle) * reach * length / 2,
                across + math.sin(angle) * reach * width / 2,
            )
            for angle, reach in zip(angles, edge, strict=True)
        ),
    )


def _shard(along: float, across: float, size: float) -> _Piece:
    return _Piece(
        Colour.PALE_SKY,
        (
            (along - size / 2, across - size / 2),
            (along + size / 2, across),
            (along - size / 4, across + size / 2),
        ),
    )


OIL_EDGE: Final = (0.9, 0.7, 1, 0.8, 0.95, 0.65, 1, 0.75, 0.9, 1, 0.7, 0.95, 0.8)
WATER_EDGE: Final = (1, 0.95, 0.85, 0.9, 1, 0.95, 0.9, 1, 0.95, 0.85, 0.95, 1)

# Pieces lie in a patch that runs from 0 to 1 along the road and -0.5 to 0.5 across.
PIECES: Final[Mapping[HazardKind, tuple[_Piece, ...]]] = {
    HazardKind.OIL: (
        _ragged(Colour.BLACK, (0.5, 0), 1, 1, OIL_EDGE),
        _ragged(Colour.NAVY, (0.4, -0.12), 0.36, 0.2, (1, 0.7, 0.9, 1, 0.75, 0.9)),
    ),
    HazardKind.WATER: (
        _ragged(Colour.SKY, (0.5, 0), 1, 1, WATER_EDGE),
        _ragged(Colour.PALE_SKY, (0.6, 0.1), 0.45, 0.14, (1, 0.9, 1, 0.9, 1, 0.9)),
    ),
    HazardKind.GLASS: (
        _shard(0.1, -0.3, 0.16),
        _shard(0.18, 0.2, 0.12),
        _shard(0.3, -0.05, 0.18),
        _shard(0.38, 0.38, 0.14),
        _shard(0.5, -0.38, 0.12),
        _shard(0.58, 0.1, 0.16),
        _shard(0.7, -0.2, 0.14),
        _shard(0.8, 0.3, 0.18),
        _shard(0.9, -0.02, 0.12),
    ),
    HazardKind.DEBRIS: (
        _ragged(Colour.LIGHT_GREY, (0.15, -0.3), 0.2, 0.3, (1, 0.6, 0.9, 0.8, 0.7)),
        _ragged(Colour.BLACK, (0.25, 0.25), 0.24, 0.28, (0.8, 1, 0.6, 1, 0.9)),
        _ragged(Colour.RED, (0.45, -0.08), 0.18, 0.32, (1, 0.8, 0.7, 1, 0.6)),
        _ragged(Colour.LIGHT_GREY, (0.6, 0.34), 0.16, 0.2, (0.7, 1, 0.9, 0.6, 1)),
        _ragged(Colour.BLACK, (0.72, -0.32), 0.22, 0.26, (1, 0.7, 1, 0.8, 0.9)),
        _ragged(Colour.RED, (0.86, 0.1), 0.16, 0.22, (0.9, 1, 0.7, 0.8, 1)),
    ),
    HazardKind.ROCKS: (),
}


def hazard_polygons(
    circuit: Circuit, distance: Metres, road: RoadView
) -> Iterator[Polygon]:
    for hazard, ahead in _furthest_first(circuit, distance):
        for number, piece in enumerate(PIECES[hazard.kind]):
            spots = [_spot(hazard, ahead, point, road) for point in piece.outline]
            polygon = _polygon(
                spots,
                Colour.WHITE
                if _glints(hazard.kind, number, distance)
                else piece.colour,
            )
            if polygon is not None:
                yield polygon


def sparkles(circuit: Circuit, distance: Metres, road: RoadView) -> Iterator[Sprite]:
    for hazard, ahead in _furthest_first(circuit, distance):
        for number, piece in enumerate(PIECES[hazard.kind]):
            if _glints(hazard.kind, number, distance):
                spot = _spot(hazard, ahead, piece.middle, road)
                if spot is not None and spot.y <= spot.hidden_below:
                    yield Sprite(
                        Picture.SPARKLE,
                        round(spot.x) - SPARKLE_SIZE // 2,
                        round(spot.y) - SPARKLE_SIZE // 2,
                        SPARKLE_SIZE,
                        SPARKLE_SIZE,
                        round(spot.hidden_below),
                    )


def _furthest_first(circuit: Circuit, distance: Metres) -> list[tuple[Hazard, Metres]]:
    hazards = [
        (hazard, (hazard.at + hazard.length - distance) % circuit.length)
        for hazard in circuit.hazards
    ]
    hazards.sort(key=itemgetter(1), reverse=True)
    return [(hazard, end - hazard.length) for hazard, end in hazards]


def _glints(kind: HazardKind, number: int, distance: Metres) -> bool:
    turn = int(distance * GLINTS_PER_METRE) + number
    return kind is HazardKind.GLASS and turn % GLINT_TURNS == 0


def _spot(
    hazard: Hazard, ahead: Metres, point: PatchPoint, road: RoadView
) -> Spot | None:
    along, across = point
    return road.spot(
        max(NEAR_PLANE, ahead + along * hazard.length),
        hazard.across + across * hazard.width,
    )


def _polygon(spots: list[Spot | None], colour: Colour) -> Polygon | None:
    points: list[tuple[int, int]] = []
    in_sight = False
    for spot in spots:
        if spot is None:
            return None
        in_sight = in_sight or spot.y < spot.hidden_below
        behind_a_crest = spot.hidden_below < CANVAS_HEIGHT
        y = min(spot.y, spot.hidden_below) if behind_a_crest else spot.y
        points.append((round(spot.x), round(y)))
    return Polygon(tuple(points), colour) if in_sight else None
