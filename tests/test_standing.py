import pytest

from hotlapper.adapters.circuit_loader import load_circuits
from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.circuit import (
    OUTER_LIMIT,
    Circuit,
    Corner,
    Scenery,
    SceneryKind,
    Side,
    Straight,
)
from hotlapper.domain.frame import Sprite
from hotlapper.domain.palette import Colour
from hotlapper.domain.pictures import PICTURES, Picture
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from hotlapper.domain.standing import SCENERY_PICTURES, SIZES
from tests.fakes import make_circuit


def sprites_at(circuit: Circuit, distance: float) -> list[Sprite]:
    return list(race_frame(circuit, CAR_ROSTER[0], Race(distance=distance)).sprites)


def centre(sprite: Sprite) -> float:
    return sprite.x + sprite.width / 2


def feet(sprite: Sprite) -> int:
    return sprite.y + sprite.height


def park(*scenery: Scenery) -> Circuit:
    return make_circuit("Park", scenery=scenery)


def test_scenery_stands_on_the_ground_at_its_place_beside_the_road() -> None:
    [tree] = sprites_at(park(Scenery(SceneryKind.TREE, at=540, across=20)), 500)

    assert tree.picture is Picture.TREE
    assert centre(tree) == pytest.approx(192, abs=1)
    assert feet(tree) == 85


def test_scenery_doubles_in_size_at_half_the_distance() -> None:
    circuit = park(Scenery(SceneryKind.TREE, at=580, across=-20))
    [far] = sprites_at(circuit, 500)
    [near] = sprites_at(circuit, 540)

    assert near.width == pytest.approx(2 * far.width, abs=1)
    assert near.height == pytest.approx(2 * far.height, abs=1)


def test_scenery_is_drawn_back_to_front_even_across_the_line() -> None:
    circuit = park(
        Scenery(SceneryKind.BUSH, at=30, across=20),
        Scenery(SceneryKind.MARQUEE, at=990, across=-30),
        Scenery(SceneryKind.TREE, at=60, across=20),
    )

    pictures = [sprite.picture for sprite in sprites_at(circuit, 950)]
    assert pictures == [Picture.TREE, Picture.BUSH, Picture.MARQUEE]


@pytest.mark.parametrize(
    "scenery",
    [
        pytest.param(Scenery(SceneryKind.TREE, at=499, across=20), id="behind"),
        pytest.param(Scenery(SceneryKind.TREE, at=950, across=20), id="too far"),
        pytest.param(Scenery(SceneryKind.TREE, at=510, across=20), id="off canvas"),
    ],
)
def test_scenery_out_of_view_is_not_drawn(scenery: Scenery) -> None:
    assert sprites_at(park(scenery), 500) == []


def test_every_kind_of_scenery_has_its_own_picture() -> None:
    circuit = park(
        *(
            Scenery(kind, at=540 + 10 * index, across=-30)
            for index, kind in enumerate(SceneryKind)
        )
    )

    pictures = {sprite.picture for sprite in sprites_at(circuit, 500)}
    assert len(pictures) == len(SceneryKind)


HILL = make_circuit(
    "Hill Park",
    sections=[
        Straight(length=100),
        Straight(length=200, climb=12),
        Straight(length=200, climb=-12),
        Straight(length=500),
    ],
    scenery=[
        Scenery(SceneryKind.TREE, at=325, across=20),
        Scenery(SceneryKind.BUSH, at=420, across=20),
    ],
)


def test_a_hill_hides_the_foot_of_scenery_beyond_it() -> None:
    [tree] = sprites_at(HILL, 200)
    crest = min(
        y
        for polygon in race_frame(HILL, CAR_ROSTER[0], Race(distance=200)).polygons
        for _, y in polygon.points
    )

    assert tree.picture is Picture.TREE
    assert tree.y < tree.hidden_below == crest < feet(tree)


def test_scenery_on_open_ground_is_not_clipped() -> None:
    [tree] = sprites_at(park(Scenery(SceneryKind.TREE, at=540, across=20)), 500)

    assert feet(tree) <= tree.hidden_below


def test_sprites_always_touch_the_canvas() -> None:
    circuit = park(Scenery(SceneryKind.GRANDSTAND, at=540, across=-20))

    for distance in range(400, 560):
        for sprite in sprites_at(circuit, distance):
            assert sprite.x < CANVAS_WIDTH
            assert sprite.x + sprite.width > 0


@pytest.mark.parametrize(
    ("turn", "picture", "outside"),
    [
        pytest.param(Side.RIGHT, Picture.ARROW_RIGHT, -1, id="right"),
        pytest.param(Side.LEFT, Picture.ARROW_LEFT, 1, id="left"),
    ],
)
def test_corner_arrows_point_into_the_corner_from_its_outside(
    turn: Side, picture: Picture, outside: int
) -> None:
    circuit = make_circuit(
        "Corner Park",
        sections=[
            Straight(length=500),
            Corner(turn=turn, radius=100, enter=20, hold=60, leave=20),
            Straight(length=400),
        ],
    )

    boards = sprites_at(circuit, 310)

    assert [board.picture for board in boards] == [picture] * 3
    assert [board.width for board in boards] == sorted(board.width for board in boards)
    # The boards stand 40, 90 and 140 m ahead, 13 m from the middle of the road.
    far, middle, near = [(centre(board) - 128) * outside for board in boards]
    assert near == pytest.approx(41.6, abs=1)
    assert middle == pytest.approx(18.5, abs=1)
    assert far == pytest.approx(11.9, abs=1)


def test_the_left_arrow_is_the_right_arrow_mirrored() -> None:
    right, left = PICTURES[Picture.ARROW_RIGHT], PICTURES[Picture.ARROW_LEFT]

    assert left != right
    assert left == tuple(tuple(reversed(row)) for row in right)
    assert {Colour.AMBER, Colour.BLACK} <= {pixel for row in right for pixel in row}


def test_arrows_are_drawn_among_the_scenery_back_to_front() -> None:
    circuit = make_circuit(
        "Corner Park",
        sections=[
            Straight(length=500),
            Corner(turn=Side.RIGHT, radius=100, enter=20, hold=60, leave=20),
            Straight(length=400),
        ],
        scenery=[Scenery(SceneryKind.BUSH, at=425, across=-20)],
    )

    pictures = [sprite.picture for sprite in sprites_at(circuit, 310)]

    arrow = Picture.ARROW_RIGHT
    assert pictures == [arrow, Picture.BUSH, arrow, arrow]


def test_packaged_scenery_stands_wholly_beyond_the_outer_limit() -> None:
    for circuit in load_circuits():
        for item in circuit.scenery:
            width, _ = SIZES[SCENERY_PICTURES[item.kind]]
            nearest_edge = abs(item.across) - width / 2
            assert nearest_edge > circuit.width / 2 + OUTER_LIMIT


def test_scenery_does_not_blink_where_the_road_turns_side_on() -> None:
    circuit = make_circuit(
        "Chicane Park",
        sections=[
            Straight(length=300),
            Corner(turn=Side.LEFT, radius=30, enter=10, hold=35, leave=10),
            Straight(length=15),
            Corner(turn=Side.RIGHT, radius=28, enter=10, hold=45, leave=10),
            Straight(length=565),
        ],
        scenery=[Scenery(SceneryKind.TREE, at=410, across=-20)],
    )

    for step in range(200):
        pictures = [sprite.picture for sprite in sprites_at(circuit, 330 + step / 4)]
        assert Picture.TREE in pictures
