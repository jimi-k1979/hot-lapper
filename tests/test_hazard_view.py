from collections.abc import Sequence

import pytest

from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.circuit import (
    Corner,
    Hazard,
    HazardKind,
    Scenery,
    SceneryKind,
    Section,
    Side,
    Straight,
)
from hotlapper.domain.frame import Polygon, RaceFrame
from hotlapper.domain.palette import Colour
from hotlapper.domain.pictures import Picture
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from tests.fakes import make_circuit

FLAT_KINDS = [kind for kind in HazardKind if kind is not HazardKind.ROCKS]
HILL = [
    Straight(length=100),
    Straight(length=200, climb=12),
    Straight(length=200, climb=-12),
    Straight(length=500),
]


def patch(kind: HazardKind, at: float = 520) -> Hazard:
    return Hazard(kind, at=at, across=2, length=10, width=3)


def frame_of(
    *hazards: Hazard,
    distance: float = 500,
    sections: Sequence[Section] = (),
    scenery: Sequence[Scenery] = (),
) -> RaceFrame:
    circuit = make_circuit("Park", sections=sections, hazards=hazards, scenery=scenery)
    return race_frame(circuit, CAR_ROSTER[0], Race(distance=distance))


def painted(
    *hazards: Hazard, distance: float = 500, sections: Sequence[Section] = ()
) -> list[Polygon]:
    bare = frame_of(distance=distance, sections=sections).polygons
    full = frame_of(*hazards, distance=distance, sections=sections).polygons
    assert full[: len(bare)] == bare
    return list(full[len(bare) :])


@pytest.mark.parametrize(
    ("kind", "colours"),
    [
        (HazardKind.OIL, {Colour.BLACK, Colour.NAVY}),
        (HazardKind.WATER, {Colour.SKY, Colour.PALE_SKY}),
        (HazardKind.GLASS, {Colour.PALE_SKY, Colour.WHITE}),
        (HazardKind.DEBRIS, {Colour.LIGHT_GREY, Colour.BLACK, Colour.RED}),
        (HazardKind.ROCKS, set()),
    ],
)
def test_each_hazard_is_painted_over_the_road_in_its_own_colours(
    kind: HazardKind, colours: set[Colour]
) -> None:
    assert {polygon.colour for polygon in painted(patch(kind))} == colours


@pytest.mark.parametrize("kind", FLAT_KINDS)
def test_a_flat_hazard_stays_inside_its_patch(kind: HazardKind) -> None:
    # The patch runs from 20 to 30 m ahead and from 0.5 to 3.5 m right.
    points = [point for polygon in painted(patch(kind)) for point in polygon.points]

    assert all(130 <= x <= 150 for x, _ in points)
    assert all(86 <= y <= 88 for _, y in points)


@pytest.mark.parametrize("kind", FLAT_KINDS)
def test_a_flat_hazard_is_still_drawn_while_the_car_runs_over_it(
    kind: HazardKind,
) -> None:
    assert painted(patch(kind), distance=522)


@pytest.mark.parametrize("kind", HazardKind)
@pytest.mark.parametrize(
    ("at", "sections"),
    [
        pytest.param(485, (), id="behind the car"),
        pytest.param(905, (), id="too far ahead"),
        pytest.param(350, HILL, id="beyond a crest"),
    ],
)
def test_a_hazard_out_of_sight_is_not_drawn(
    kind: HazardKind, at: float, sections: Sequence[Section]
) -> None:
    distance = 200 if sections else 500
    hazard = patch(kind, at=at)

    assert painted(hazard, distance=distance, sections=sections) == []
    assert (
        frame_of(hazard, distance=distance, sections=sections).sprites
        == frame_of(distance=distance, sections=sections).sprites
    )


def test_hazards_are_painted_back_to_front() -> None:
    water, oil = patch(HazardKind.WATER, at=540), patch(HazardKind.OIL, at=520)

    expected = painted(water) + painted(oil)
    assert painted(oil, water) == painted(water, oil) == expected


def white_shards(distance: float) -> set[int]:
    shards = painted(patch(HazardKind.GLASS), distance=distance)
    return {
        number for number, shard in enumerate(shards) if shard.colour is Colour.WHITE
    }


def test_glass_shards_glint_in_turn_as_the_car_moves() -> None:
    glints = [white_shards(490 + step / 3) for step in range(30)]
    shard_count = len(painted(patch(HazardKind.GLASS)))

    assert all(0 < len(glinting) < shard_count for glinting in glints)
    assert set().union(*glints) == set(range(shard_count))
    assert white_shards(500) == white_shards(500)


def test_every_glinting_shard_has_a_sparkle_cross_on_it() -> None:
    frame = frame_of(patch(HazardKind.GLASS))
    glinting = [
        shard
        for shard in painted(patch(HazardKind.GLASS))
        if shard.colour is Colour.WHITE
    ]

    assert len(frame.sprites) == len(glinting)
    for sparkle, shard in zip(frame.sprites, glinting, strict=True):
        assert sparkle.picture is Picture.SPARKLE
        assert sparkle.y + sparkle.height <= sparkle.hidden_below
        xs, ys = zip(*shard.points, strict=True)
        assert min(xs) - 1 <= sparkle.x + sparkle.width // 2 <= max(xs) + 1
        assert min(ys) - 1 <= sparkle.y + sparkle.height // 2 <= max(ys) + 1


def test_rocks_stand_on_the_road_inside_their_patch() -> None:
    rocks = frame_of(patch(HazardKind.ROCKS)).sprites

    assert len(rocks) >= 4
    for rock in rocks:
        assert rock.picture is Picture.ROCK
        assert rock.x >= 130
        assert rock.x + rock.width <= 151
        assert 86 <= rock.y + rock.height <= 88


def test_rocks_and_scenery_are_drawn_back_to_front_together() -> None:
    frame = frame_of(
        patch(HazardKind.ROCKS),
        scenery=[
            Scenery(SceneryKind.BUSH, at=519, across=12),
            Scenery(SceneryKind.TREE, at=531, across=20),
        ],
    )

    first, *rocks, last = [sprite.picture for sprite in frame.sprites]
    assert (first, last) == (Picture.TREE, Picture.BUSH)
    assert set(rocks) == {Picture.ROCK}


@pytest.mark.parametrize("kind", HazardKind)
def test_no_hazard_is_drawn_past_where_the_road_turns_side_on(
    kind: HazardKind,
) -> None:
    hairpin: list[Section] = [
        Straight(length=300),
        Corner(turn=Side.LEFT, radius=30, enter=10, hold=80, leave=10),
        Straight(length=600),
    ]
    hazard = Hazard(kind, at=380, across=0, length=5, width=3)

    bare = frame_of(distance=290, sections=hairpin)
    assert frame_of(hazard, distance=290, sections=hairpin) == bare
