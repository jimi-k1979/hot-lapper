from dataclasses import replace

import pytest

from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.frame import Box, Shape, Text
from hotlapper.domain.overlay import PIT_BAR_WIDTH
from hotlapper.domain.palette import Colour
from hotlapper.domain.pit_stop import PitStop
from hotlapper.domain.race import Race
from hotlapper.domain.race_view import race_frame
from tests.fakes import make_circuit

CIRCUIT = make_circuit("Test Park", 1000)
ROW_HEIGHT = 8
# Half a tank (5 s), new tyres (4 s) and half the body (10 s).
BIG_JOB = PitStop(arriving_fuel=0.5, change_tyres=True, arriving_body_damage=0.5)


def overlay(stop: PitStop) -> tuple[Shape, ...]:
    race = Race(distance=30, lateral=3, clock=60, pit_stop=stop)
    return race_frame(CIRCUIT, CAR_ROSTER[0], race).overlay


def filled(shapes: tuple[Shape, ...], label: str) -> float:
    [text] = [s for s in shapes if isinstance(s, Text) and s.string == label]
    bars = [
        shape
        for shape in shapes
        if isinstance(shape, Box)
        and shape.colour is Colour.LIGHT_GREEN
        and text.y <= shape.y < text.y + ROW_HEIGHT
    ]
    return sum(bar.width for bar in bars) / PIT_BAR_WIDTH


def test_a_pit_stop_box_shows_while_pitting() -> None:
    labels = {s.string for s in overlay(BIG_JOB) if isinstance(s, Text)}

    assert {"PIT STOP", "FUEL", "TYRES", "BODY"} <= labels


def test_there_is_no_box_once_the_stop_is_done() -> None:
    done = PitStop(arriving_fuel=1, elapsed=0)
    labels = {s.string for s in overlay(done) if isinstance(s, Text)}

    assert "PIT STOP" not in labels


@pytest.mark.parametrize(
    ("elapsed", "fuel", "tyres", "body"),
    [
        pytest.param(2.5, 0.5, 0, 0, id="refuelling"),
        pytest.param(7, 1, 0.5, 0, id="changing tyres"),
        pytest.param(14, 1, 1, 0.5, id="repairing the body"),
    ],
)
def test_each_bar_fills_as_its_job_is_done(
    elapsed: float, fuel: float, tyres: float, body: float
) -> None:
    shapes = overlay(replace(BIG_JOB, elapsed=elapsed))

    assert filled(shapes, "FUEL") == pytest.approx(fuel, abs=0.05)
    assert filled(shapes, "TYRES") == pytest.approx(tyres, abs=0.05)
    assert filled(shapes, "BODY") == pytest.approx(body, abs=0.05)


def test_patching_the_tank_counts_towards_the_fuel_bar() -> None:
    patching = PitStop(arriving_fuel=1, patch_tank=True, elapsed=3)

    assert filled(overlay(patching), "FUEL") == pytest.approx(0.5, abs=0.05)


def test_a_job_with_nothing_to_do_shows_full() -> None:
    refuelling_only = PitStop(arriving_fuel=0.5, elapsed=1)

    assert filled(overlay(refuelling_only), "TYRES") == 1
    assert filled(overlay(refuelling_only), "BODY") == 1
