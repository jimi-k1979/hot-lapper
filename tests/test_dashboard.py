import pytest

from hotlapper.domain.car import CAR_ROSTER, CarSpec
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import Dashboard, RaceFrame
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from tests.fakes import Player, make_circuit

ENTER = Command.CONFIRM
CIRCUIT = make_circuit("Test Park", 1000)
ONE_SECOND = 60
A_FEW_TICKS = 3


def start(car: int = 0) -> Player:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER, *[Command.DOWN] * car, ENTER)
    return player


def start_racing(car: int = 0) -> Player:
    player = start(car)
    player.wait_for_green()
    return player


def dashboard(player: Player) -> Dashboard:
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    return frame.dashboard


def test_the_speed_dial_shows_mph() -> None:
    frame = race_frame(CIRCUIT, CAR_ROSTER[0], Race(distance=0, speed=44.704))

    assert frame.dashboard.mph == pytest.approx(100)


def test_the_speed_dial_follows_the_car() -> None:
    player = start_racing()
    assert dashboard(player).mph == 0

    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)

    assert dashboard(player).mph > 0


@pytest.mark.parametrize(
    ("controls", "steering"),
    [
        (Controls(steer_left_fast=True), -2),
        (Controls(steer_left_slow=True), -1),
        (Controls(), 0),
        (Controls(steer_right_slow=True), 1),
        (Controls(steer_right_fast=True), 2),
        (Controls(steer_right_slow=True, steer_right_fast=True), 2),
        (Controls(steer_left_fast=True, steer_right_fast=True), 0),
    ],
)
def test_the_wheel_follows_the_steering_keys(controls: Controls, steering: int) -> None:
    player = start_racing()
    player.hold(controls)
    player.wait(A_FEW_TICKS)

    assert dashboard(player).steering == steering


def test_the_wheel_centres_when_the_keys_are_released() -> None:
    player = start_racing()
    player.hold(Controls(steer_left_fast=True))
    player.wait(A_FEW_TICKS)
    player.hold(Controls())
    player.wait(A_FEW_TICKS)

    assert dashboard(player).steering == 0


def test_the_hub_shows_the_gear_or_a_for_the_automatic() -> None:
    hubs = [
        race_frame(CIRCUIT, car, Race(distance=0, gear=3)).dashboard.gear
        for car in CAR_ROSTER
    ]

    assert hubs == ["A", "3", "3"]


def test_a_manual_car_starts_in_first_gear() -> None:
    assert dashboard(start(car=1)).gear == "1"


def test_the_gear_keys_change_a_manual_cars_gear_one_at_a_time() -> None:
    player = start_racing(car=1)
    hubs = []
    for command in (Command.GEAR_UP, Command.GEAR_UP, Command.GEAR_DOWN):
        player.press(command)
        player.wait(A_FEW_TICKS)
        hubs.append(dashboard(player).gear)

    assert hubs == ["2", "3", "2"]


def test_only_the_manual_cars_show_engine_heat() -> None:
    heats = [
        race_frame(CIRCUIT, car, Race(distance=0, heat=0.4)).dashboard.heat
        for car in CAR_ROSTER
    ]

    assert heats == [None, 0.4, 0.4]


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_the_rev_dial_shows_the_revs_against_the_cars_redline(car: CarSpec) -> None:
    shown = race_frame(CIRCUIT, car, Race(distance=0, revs=5000)).dashboard

    assert shown.revs == 5000
    assert (shown.redline, shown.max_revs) == (car.redline, car.max_revs)
    assert shown.revs < shown.redline < shown.max_revs


def test_the_rev_dial_and_heat_bar_follow_the_engine() -> None:
    player = start_racing(car=2)
    idle = dashboard(player).revs
    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)
    pulling = dashboard(player).revs
    player.wait(9 * ONE_SECOND)
    over_revved = dashboard(player)

    assert idle < pulling < over_revved.redline < over_revved.revs
    assert over_revved.heat is not None
    assert over_revved.heat > 0


def test_the_bars_show_the_fuel_wear_and_body_damage() -> None:
    race = Race(distance=0, fuel=0.8, engine_wear=0.1, tyre_wear=0.5, body_damage=0.9)
    shown = race_frame(CIRCUIT, CAR_ROSTER[0], race).dashboard

    assert shown.fuel == 0.8
    assert shown.engine_wear == 0.1
    assert shown.tyre_wear == 0.5
    assert shown.body_damage == 0.9


def test_a_race_starts_with_a_full_tank_and_a_cold_undamaged_car() -> None:
    shown = dashboard(start(car=2))

    assert shown.fuel == 1
    assert shown.heat == 0
    assert shown.engine_wear == pytest.approx(0, abs=1e-4)
    assert (shown.tyre_wear, shown.body_damage) == (0, 0)


def test_the_fuel_and_condition_bars_follow_the_car_as_it_is_driven() -> None:
    player = start_racing()
    player.hold(Controls(accelerate=True))
    player.wait(10 * ONE_SECOND)
    shown = dashboard(player)

    assert shown.fuel < 1
    assert shown.engine_wear > 0
    assert shown.tyre_wear > 0
    assert shown.body_damage == 0
