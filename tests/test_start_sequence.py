from dataclasses import replace

import pytest

from hotlapper.application.loop import STEP
from hotlapper.application.screens import Racing
from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.car import CAR_ROSTER, CarSpec, FreeRevRates
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import Box, Circle, RaceFrame, Shape
from hotlapper.domain.palette import Colour
from hotlapper.domain.race import IDLE_REVS, Race, drive, start_race
from tests.fakes import Player, make_circuit

ENTER = Command.CONFIRM
CIRCUIT = make_circuit("Test Park", 1000)
AUTOMATIC, *MANUALS = CAR_ROSTER
FAST = MANUALS[-1]
COAST = Controls()
THROTTLE = Controls(accelerate=True)
ONE_SECOND = 60
ALMOST_GREEN = 3 * ONE_SECOND - 2


def on_the_grid(car: int = 1) -> Player:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER, *[Command.DOWN] * car, ENTER)
    return player


def racing(player: Player) -> Race:
    screen = player.game.screen
    assert isinstance(screen, Racing)
    return screen.race


def overlay(player: Player) -> tuple[Shape, ...]:
    frame = player.frame
    assert isinstance(frame, RaceFrame)
    return frame.overlay


def lit(player: Player) -> list[Colour]:
    lamps = [shape for shape in overlay(player) if isinstance(shape, Circle)]
    return [
        lamp.colour
        for lamp in sorted(lamps, key=lambda lamp: lamp.centre)
        if lamp.colour in (Colour.RED, Colour.LIGHT_GREEN)
    ]


def test_three_reds_then_green_come_on_a_second_apart() -> None:
    player = on_the_grid()
    changes = [(player.game.steps, lit(player))]
    for _ in range(4 * ONE_SECOND):
        player.wait(1)
        if lit(player) != changes[-1][1]:
            changes.append((player.game.steps, lit(player)))

    red, green = Colour.RED, Colour.LIGHT_GREEN
    start = changes[0][0]
    assert [lights for _, lights in changes] == [
        [red],
        [red, red],
        [red, red, red],
        [green],
    ]
    for second, (step, _) in enumerate(changes):
        assert step - start == pytest.approx(second * ONE_SECOND, abs=1)


def test_the_lights_hang_in_a_black_gantry_box_in_the_middle_of_the_screen() -> None:
    shapes = overlay(on_the_grid())
    [gantry] = [shape for shape in shapes if isinstance(shape, Box)]
    lamps = [shape for shape in shapes if isinstance(shape, Circle)]

    assert gantry.colour is Colour.BLACK
    assert 2 * gantry.x + gantry.width == CANVAS_WIDTH
    assert len({lamp.centre for lamp in lamps}) == 4
    for lamp in lamps:
        x, y = lamp.centre
        assert gantry.x <= x - lamp.radius
        assert x + lamp.radius <= gantry.x + gantry.width
        assert gantry.y <= y - lamp.radius
        assert y + lamp.radius <= gantry.y + gantry.height


def test_the_gantry_goes_away_once_the_race_is_under_way() -> None:
    player = on_the_grid()
    player.wait(5 * ONE_SECOND)

    assert overlay(player) == ()


def test_the_car_starts_centred_on_pole_position_at_rest_in_first_and_cold() -> None:
    race = racing(on_the_grid())
    pole = CIRCUIT.grid[0]

    assert race.distance == pole.at - 2.5
    assert race.lateral == pole.across
    assert (race.speed, race.gear, race.revs, race.heat) == (0, 1, 1500, 0)


@pytest.mark.parametrize("command", [Command.GEAR_UP, Command.GEAR_DOWN])
def test_the_car_gears_and_steering_are_locked_until_green(command: Command) -> None:
    player = on_the_grid()
    start = racing(player)
    player.hold(Controls(accelerate=True, steer_left_fast=True))
    for _ in range(ALMOST_GREEN // 2):
        player.press(command)
        player.wait(1)
        held = racing(player)
        assert (held.distance, held.lateral) == (start.distance, start.lateral)
        assert (held.speed, held.gear, held.steering) == (0, 1, 0)
        assert held.clock == 0


def test_a_gear_change_pressed_while_held_is_not_saved_up_for_green() -> None:
    player = on_the_grid()
    player.press(Command.GEAR_UP)
    player.wait_for_green()
    player.wait(ONE_SECOND)

    assert racing(player).gear == 1


def test_the_race_clock_starts_on_green() -> None:
    player = on_the_grid()
    while lit(player) != [Colour.LIGHT_GREEN]:
        assert racing(player).clock == 0
        player.wait(1)

    assert racing(player).clock == 0
    player.wait(ONE_SECOND)
    assert racing(player).clock == pytest.approx(1)


def test_the_car_is_free_to_go_on_green() -> None:
    player = on_the_grid()
    player.hold(Controls(accelerate=True, steer_right_slow=True))
    player.wait_for_green()
    player.press(Command.GEAR_UP)
    player.wait(ONE_SECOND)

    start, race = racing(on_the_grid()), racing(player)
    assert race.speed > 0
    assert race.lateral > start.lateral
    assert race.gear == 2


def held_for(seconds: float, controls: Controls, car: CarSpec, race: Race) -> Race:
    for _ in range(round(seconds / STEP)):
        race = drive(replace(race, until_green=1), controls, CIRCUIT, car, STEP)
    return race


@pytest.mark.parametrize("car", MANUALS, ids=lambda car: car.name)
def test_a_held_manual_revs_up_to_max_revs_and_back_to_idle(car: CarSpec) -> None:
    half_a_second = held_for(0.5, THROTTLE, car, start_race(CIRCUIT))
    flat_out = held_for(3, THROTTLE, car, half_a_second)
    falling = held_for(0.5, COAST, car, flat_out)
    idling = held_for(5, COAST, car, falling)

    assert IDLE_REVS < half_a_second.revs < flat_out.revs == car.max_revs
    assert IDLE_REVS == idling.revs < falling.revs < flat_out.revs


def test_held_revs_rise_and_fall_at_the_cars_free_rev_rates() -> None:
    car = replace(FAST, free_revs=FreeRevRates(rise=6000, fall=3000))
    risen = held_for(1, THROTTLE, car, start_race(CIRCUIT))
    fallen = held_for(1, COAST, car, risen)

    assert risen.revs == pytest.approx(7500)
    assert fallen.revs == pytest.approx(4500)


def test_the_brake_wins_over_the_accelerator_while_held() -> None:
    both = Controls(accelerate=True, brake=True)

    assert held_for(1, both, FAST, start_race(CIRCUIT)).revs == IDLE_REVS


def test_holding_a_manual_above_the_redline_heats_it_and_idling_cools_it() -> None:
    hot = held_for(3, THROTTLE, FAST, start_race(CIRCUIT))
    cooler = held_for(3, COAST, FAST, hot)

    assert hot.heat > cooler.heat > 0


def test_a_held_automatic_revs_no_higher_than_its_redline_and_never_heats() -> None:
    flat_out = held_for(10, THROTTLE, AUTOMATIC, start_race(CIRCUIT))

    assert flat_out.revs == AUTOMATIC.redline
    assert flat_out.heat == 0


def test_the_rev_dial_follows_the_throttle_while_held() -> None:
    def dial(player: Player) -> float:
        frame = player.frame
        assert isinstance(frame, RaceFrame)
        return frame.dashboard.revs

    player = on_the_grid()
    idle = dial(player)
    player.hold(THROTTLE)
    player.wait(ONE_SECOND)
    revved = dial(player)
    player.hold(COAST)
    player.wait(ONE_SECOND // 2)

    assert idle < dial(player) < revved


def on_green(car: CarSpec, revs: float) -> Race:
    held = replace(start_race(CIRCUIT), until_green=STEP / 2, revs=revs)
    return drive(held, THROTTLE, CIRCUIT, car, STEP)


def launched(seconds: float, controls: Controls, car: CarSpec, race: Race) -> Race:
    for _ in range(round(seconds / STEP)):
        race = drive(race, controls, CIRCUIT, car, STEP)
    return race


def test_on_green_the_engine_pulls_with_the_torque_at_the_held_revs() -> None:
    car = replace(
        FAST,
        torque_curve=((0, 100), (6000, 220), (12000, 0)),
        ratios=(3.0, 2.0),
        final_drive=4.0,
        free_revs=FreeRevRates(rise=0, fall=0),
    )
    race = launched(STEP, THROTTLE, car, on_green(car, revs=6000))

    # 220 Nm geared by 12 through a 0.33 m tyre is 8,000 N, less 100 N of drag.
    assert race.speed / STEP == pytest.approx((8000 - 100) / 600)


def test_the_held_revs_blend_to_the_road_speed_over_the_launch_time() -> None:
    car = replace(FAST, launch_time=1, free_revs=FreeRevRates(rise=0, fall=0))
    green = on_green(car, revs=9500)
    # Off the throttle the car stays put, so its road speed means idle revs.
    halfway = launched(0.5, COAST, car, green)
    done = launched(0.6, COAST, car, halfway)

    assert green.revs == 9500
    assert halfway.revs == pytest.approx((9500 + IDLE_REVS) / 2)
    assert done.revs == IDLE_REVS


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_after_the_launch_the_revs_match_the_road_speed_again(car: CarSpec) -> None:
    race = launched(
        car.launch_time + 2 * STEP, THROTTLE, car, on_green(car, car.redline)
    )
    unlaunched = replace(race, launch_left=0, revs=IDLE_REVS)

    assert race.speed > 0
    assert drive(race, THROTTLE, CIRCUIT, car, STEP) == drive(
        unlaunched, THROTTLE, CIRCUIT, car, STEP
    )


@pytest.mark.parametrize("car", CAR_ROSTER, ids=lambda car: car.name)
def test_revving_before_green_gives_a_quicker_launch(car: CarSpec) -> None:
    idling = launched(1, THROTTLE, car, on_green(car, IDLE_REVS))
    revved = launched(1, THROTTLE, car, on_green(car, car.redline * 0.8))

    assert revved.speed > idling.speed


def test_high_held_revs_do_not_make_the_automatic_change_up() -> None:
    green = on_green(AUTOMATIC, AUTOMATIC.redline)

    assert launched(0.5, THROTTLE, AUTOMATIC, green).gear == 1


def test_a_launch_through_the_loop_pulls_away_with_the_revs_falling() -> None:
    player = on_the_grid(car=2)
    player.hold(THROTTLE)
    while racing(player).until_green > 0:
        player.wait(1)
    held = racing(player)
    player.wait(ONE_SECOND // 2)

    assert held.speed == 0
    assert racing(player).speed > 0
    assert IDLE_REVS < racing(player).revs < held.revs
