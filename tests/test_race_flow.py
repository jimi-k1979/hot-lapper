import pytest

from hotlapper.application.screens import Racing
from hotlapper.domain.circuit import (
    GRID_BOX_LENGTH,
    OUTER_LIMIT,
    Hazard,
    HazardKind,
    Scenery,
    SceneryKind,
)
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import RaceFrame, Text
from hotlapper.domain.pictures import Picture
from hotlapper.domain.race import Race
from tests.fakes import Player, make_circuit

ENTER = Command.CONFIRM
CIRCUIT = make_circuit("Test Park", 1000)
ONE_SECOND = 60


@pytest.fixture
def player() -> Player:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.wait_for_green()
    return player


def race(player: Player) -> Race:
    screen = player.game.screen
    assert isinstance(screen, Racing)
    return screen.race


def race_view(player: Player) -> RaceFrame:
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    return frame


def test_confirming_a_car_starts_the_race_on_pole_position() -> None:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER, ENTER)
    pole = CIRCUIT.grid[0]

    assert pole.at - GRID_BOX_LENGTH < race(player).distance < pole.at
    assert race(player).lateral == pole.across
    assert race(player).speed == 0
    race_view(player)


def test_holding_accelerate_gathers_speed(player: Player) -> None:
    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)

    assert race(player).speed > 0


def test_braking_stops_the_car_without_reversing(player: Player) -> None:
    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)
    player.hold(Controls(brake=True))
    player.wait(ONE_SECOND)

    assert race(player).speed == 0


def test_the_brake_wins_over_the_accelerator(player: Player) -> None:
    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)
    speed = race(player).speed
    player.hold(Controls(accelerate=True, brake=True))
    player.wait(ONE_SECOND)

    assert race(player).speed < speed


@pytest.mark.parametrize(
    ("slow", "fast", "direction"),
    [
        pytest.param(
            Controls(steer_left_slow=True),
            Controls(steer_left_fast=True),
            -1,
            id="left",
        ),
        pytest.param(
            Controls(steer_right_slow=True),
            Controls(steer_right_fast=True),
            1,
            id="right",
        ),
    ],
)
def test_steering_moves_the_car_across_the_road_faster_with_the_fast_key(
    player: Player, slow: Controls, fast: Controls, direction: int
) -> None:
    start = race(player).lateral
    player.hold(slow)
    player.wait(10)
    slow_move = (race(player).lateral - start) * direction
    player.hold(fast)
    player.wait(10)
    fast_move = (race(player).lateral - start) * direction - slow_move

    assert 0 < slow_move < fast_move


def test_steering_stops_at_the_outer_limit(player: Player) -> None:
    player.hold(Controls(steer_right_fast=True, accelerate=True))
    player.wait(5 * ONE_SECOND)

    assert race(player).lateral == CIRCUIT.width / 2 + OUTER_LIMIT


def test_the_road_moves_towards_the_car_as_it_drives(player: Player) -> None:
    standing = race_view(player).polygons
    player.wait(ONE_SECOND)
    assert race_view(player).polygons == standing

    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)
    assert race_view(player).polygons != standing


def test_scenery_and_hazards_come_closer_as_the_car_drives() -> None:
    circuit = make_circuit(
        "Test Park",
        hazards=[Hazard(HazardKind.ROCKS, at=100, across=0, length=5, width=2)],
        scenery=[Scenery(SceneryKind.TREE, at=100, across=-20)],
    )
    player = Player([circuit])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.wait_for_green()
    before = race_view(player).sprites
    player.hold(Controls(accelerate=True))
    player.wait(3 * ONE_SECOND)
    after = race_view(player).sprites

    assert {sprite.picture for sprite in before} == {Picture.TREE, Picture.ROCK}
    assert max(s.height for s in after) > max(s.height for s in before)


def test_closing_the_window_quits_from_a_race(player: Player) -> None:
    player.press(Command.QUIT)

    assert not player.game.running


def test_driving_over_glass_and_rocks_flashes_both_faults() -> None:
    hazards = [
        Hazard(kind=kind, at=at, across=0, length=5, width=10)
        for kind, at in ((HazardKind.GLASS, 100), (HazardKind.ROCKS, 120))
    ]
    player = Player([make_circuit("Hazard Park", 1000, hazards=hazards)])
    player.press(ENTER, ENTER, ENTER, ENTER)
    player.wait_for_green()
    player.hold(Controls(accelerate=True))
    player.wait(15 * ONE_SECOND)
    messages: set[str] = set()
    for _ in range(ONE_SECOND):
        player.wait(1)
        messages |= {
            shape.string
            for shape in race_view(player).overlay
            if isinstance(shape, Text)
        }

    assert race(player).punctured
    assert race(player).holed_tank
    assert messages == {"PUNCTURE", "HOLED TANK"}


def test_stopping_in_the_pit_area_tops_up_the_tank_and_lets_the_car_go(
    player: Player,
) -> None:
    player.hold(Controls(accelerate=True, steer_right_fast=True))
    while race(player).lateral < CIRCUIT.width / 4:
        player.wait(1)
    player.hold(Controls(accelerate=True))
    while race(player).crossings == 0 or race(player).distance < CIRCUIT.pit_area.at:
        player.wait(1)
    player.hold(Controls(brake=True))
    while race(player).speed > 0:
        player.wait(1)
    overlay = race_view(player).overlay

    assert race(player).pitting
    assert "PIT STOP" in [shape.string for shape in overlay if isinstance(shape, Text)]
    player.hold(Controls(accelerate=True))
    while race(player).pitting:
        player.wait(1)
    assert race(player).fuel == 1
    player.wait(ONE_SECOND)
    assert race(player).speed > 0
