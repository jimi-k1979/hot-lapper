import pytest

from hotlapper.application.loop import STEP
from hotlapper.application.screens import (
    STRANDED_SHOWN_FOR,
    Choices,
    Racing,
    cue_for,
    transition,
)
from hotlapper.domain.circuit import (
    Circuit,
    Corner,
    Hazard,
    HazardKind,
    Side,
    Straight,
)
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.race import Race
from hotlapper.domain.sound import SoundCue, SoundEvent
from tests.fakes import Player, make_circuit

ENTER = Command.CONFIRM
THROTTLE = Controls(accelerate=True)
COAST = Controls()
OFF_ROAD_KEYS = Controls(steer_left_fast=True, accelerate=True)
ONE_SECOND = 60
HIT = SoundEvent.HAZARD_HIT
BLOW_UP = SoundEvent.BLOW_UP
MOVE = SoundEvent.MENU_MOVE
CONFIRM = SoundEvent.MENU_CONFIRM
AUTOMATIC, FAST = 0, 2
HITS_TO_WRECK_THE_AUTOMATIC = 6
MOST_LAPS = 12


def racing_on(circuit: Circuit, car: int = 1, more_laps: int = 0) -> Player:
    player = Player([circuit])
    player.press(ENTER, ENTER, *[Command.RIGHT] * more_laps, ENTER)
    player.press(*[Command.DOWN] * car, ENTER)
    player.wait_for_green()
    return player


def with_hazard(kind: HazardKind, length: float = 1000) -> Circuit:
    hazard = Hazard(kind=kind, at=100, across=0, length=5, width=10)
    return make_circuit("Hazard Park", length, hazards=[hazard])


def heard(cues: list[SoundCue]) -> list[SoundEvent]:
    return [event for cue in cues for event in cue.events]


@pytest.mark.parametrize(
    ("kind", "events"),
    [
        (HazardKind.GLASS, [HIT]),
        (HazardKind.DEBRIS, [HIT]),
        (HazardKind.ROCKS, [HIT]),
        (HazardKind.OIL, []),
        (HazardKind.WATER, []),
    ],
)
def test_hitting_glass_debris_or_rocks_thuds_once_and_oil_or_water_does_not(
    kind: HazardKind, events: list[SoundEvent]
) -> None:
    player = racing_on(with_hazard(kind))
    green = len(player.cues)
    player.hold(THROTTLE)
    player.wait(10 * ONE_SECOND)

    assert heard(player.cues[green:]) == events


def race_until_results(player: Player) -> list[SoundCue]:
    green = len(player.cues)
    for _ in range(10 * 60 * ONE_SECOND):
        player.wait(1)
        if not isinstance(player.game.screen, Racing):
            return player.cues[green:]
    pytest.fail("the race never ended")


def test_a_wreck_thuds_then_blows_up_and_cuts_the_engine() -> None:
    debris = with_hazard(HazardKind.DEBRIS, length=400)
    player = racing_on(debris, car=AUTOMATIC, more_laps=MOST_LAPS)
    player.hold(THROTTLE)
    cues = race_until_results(player)

    assert heard(cues) == [*[HIT] * HITS_TO_WRECK_THE_AUTOMATIC, BLOW_UP]
    assert cues[-1].events == (HIT, BLOW_UP)
    assert cues[-1].revs is None
    assert cues[-2].revs is not None


def test_a_broken_down_engine_blows_up() -> None:
    player = racing_on(make_circuit("Long Park", 10_000), car=FAST)
    player.hold(THROTTLE)
    cues = race_until_results(player)

    assert heard(cues) == [BLOW_UP]
    assert cues[-1].revs is None


def test_running_dry_slides_the_engine_note_away() -> None:
    circuit = make_circuit("Dry Park")
    rolling_to_a_stop = Racing(Choices(), Race(distance=0, speed=0.001, fuel=0))
    screen, _, events = transition(rolling_to_a_stop, COAST, [circuit], {}, STEP)
    assert screen is not None

    assert events == (SoundEvent.OUT_OF_FUEL,)
    assert cue_for(screen, [circuit], events) == SoundCue(revs=None, events=events)


def test_stranded_stops_every_race_sound_without_an_event() -> None:
    player = racing_on(make_circuit("Grass Park"))
    player.hold(OFF_ROAD_KEYS)
    cues = race_until_results(player)
    ended = next(i for i, cue in enumerate(cues) if cue == SoundCue(revs=None))

    assert heard(cues) == []
    assert cues[ended - 1].grass_rumble
    assert all(cue == SoundCue(revs=None) for cue in cues[ended:])
    assert len(cues) - ended == pytest.approx(STRANDED_SHOWN_FOR * ONE_SECOND, abs=2)


def test_retiring_just_stops_the_engine() -> None:
    player = racing_on(make_circuit("Quiet Park"))
    player.hold(THROTTLE)
    player.wait(ONE_SECOND)
    player.press(Command.BACK, Command.DOWN, ENTER)

    assert heard(player.cues[-3:]) == [CONFIRM, MOVE, CONFIRM]
    assert player.cues[-1].revs is None


def test_the_grass_rumble_stops_when_the_car_stops_off_the_road() -> None:
    player = racing_on(make_circuit("Grass Park"))
    player.hold(OFF_ROAD_KEYS)
    while not player.cues[-1].grass_rumble:
        player.wait(1)
    player.hold(Controls(brake=True))
    player.wait(2 * ONE_SECOND)

    assert player.cues[-1].revs is not None
    assert not player.cues[-1].grass_rumble


def squeals(player: Player) -> list[bool]:
    return [cue.tyre_squeal for cue in player.cues]


@pytest.mark.parametrize("kind", [HazardKind.OIL, HazardKind.WATER])
def test_the_tyres_squeal_on_oil_or_water_and_stop_after_it(kind: HazardKind) -> None:
    player = racing_on(with_hazard(kind))
    player.hold(THROTTLE)
    player.wait(10 * ONE_SECOND)

    assert any(squeals(player))
    assert not player.cues[-1].tyre_squeal


@pytest.mark.parametrize("kind", [None, HazardKind.GLASS])
def test_the_tyres_never_squeal_down_a_straight_even_with_a_puncture(
    kind: HazardKind | None,
) -> None:
    circuit = make_circuit("Straight Park") if kind is None else with_hazard(kind)
    player = racing_on(circuit)
    player.hold(THROTTLE)
    player.wait(10 * ONE_SECOND)

    assert not any(squeals(player))


def test_the_tyres_squeal_at_the_limit_before_the_car_runs_off_the_road() -> None:
    hairpin = Corner(turn=Side.RIGHT, radius=30, enter=5, hold=200, leave=5)
    circuit = make_circuit("Hairpin Park", sections=[Straight(length=200), hairpin])
    player = racing_on(circuit)
    player.hold(THROTTLE)
    while not player.cues[-1].grass_rumble:
        player.wait(1)

    assert any(squeals(player))
    assert not player.cues[-1].tyre_squeal
