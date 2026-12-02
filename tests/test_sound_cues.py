import pytest

from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.sound import SoundCue, SoundEvent
from tests.fakes import Player, make_circuit

CIRCUIT = make_circuit("Test Park")
ENTER = Command.CONFIRM
ONE_SECOND = 60
MOVE = SoundEvent.MENU_MOVE
CONFIRM = SoundEvent.MENU_CONFIRM
RED = SoundEvent.RED_LIGHT
GREEN = SoundEvent.GREEN_LIGHT


def test_the_title_screen_sends_a_silent_cue_each_frame() -> None:
    player = Player([CIRCUIT])
    player.wait(2)

    assert player.cues == [SoundCue(revs=None), SoundCue(revs=None)]


def on_the_grid(car: int = 1) -> Player:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER, *[Command.DOWN] * car, ENTER)
    return player


def engine(cue: SoundCue) -> float:
    assert cue.revs is not None
    return cue.revs


def test_an_idling_engine_sounds_at_the_bottom_of_its_range() -> None:
    player = on_the_grid()
    player.wait(1)

    assert player.cues[-1].revs == 0


def test_revving_on_the_grid_raises_the_engine_note_within_its_range() -> None:
    player = on_the_grid()
    player.hold(Controls(accelerate=True))
    player.wait(ONE_SECOND)
    revs = [engine(cue) for cue in player.cues[-ONE_SECOND:]]

    assert revs == sorted(revs)
    assert 0 < revs[-1] <= 1


def test_the_pause_menu_silences_the_engine() -> None:
    player = on_the_grid()
    player.press(Command.BACK)

    assert player.cues[-1].revs is None


def events(player: Player) -> list[SoundEvent]:
    return [event for cue in player.cues for event in cue.events]


@pytest.mark.parametrize(
    ("presses", "heard"),
    [
        ([Command.DOWN], [MOVE]),
        ([Command.DOWN, Command.UP], [MOVE, MOVE]),
        ([ENTER], [CONFIRM]),
        ([ENTER, Command.RIGHT], [CONFIRM, MOVE]),
        ([ENTER, Command.BACK], [CONFIRM, CONFIRM]),
        ([ENTER, ENTER, Command.LEFT, ENTER], [CONFIRM, CONFIRM, MOVE, CONFIRM]),
    ],
)
def test_each_menu_press_that_does_something_blips(
    presses: list[Command], heard: list[SoundEvent]
) -> None:
    player = Player([CIRCUIT, make_circuit("Second Park")])
    player.press(*presses)

    assert events(player) == heard


def test_a_press_that_does_nothing_is_silent() -> None:
    player = Player([CIRCUIT])
    player.press(Command.UP, ENTER, Command.LEFT)

    assert events(player) == [CONFIRM]


def test_pausing_and_choosing_on_the_pause_menu_blip() -> None:
    player = on_the_grid()
    before = len(events(player))
    player.press(Command.BACK, Command.DOWN, Command.UP, ENTER)

    assert events(player)[before:] == [CONFIRM, MOVE, MOVE, CONFIRM]


def test_each_start_light_beeps_as_it_comes_on_a_second_apart() -> None:
    player = Player([CIRCUIT])
    player.press(ENTER, ENTER, ENTER)
    choosing = len(player.cues)
    player.press(ENTER)
    player.wait(4 * ONE_SECOND)
    heard = [
        (frame, event)
        for frame, cue in enumerate(player.cues[choosing:])
        for event in cue.events
    ]

    assert [event for _, event in heard] == [CONFIRM, RED, RED, RED, GREEN]
    [chosen, first, second, third, green] = [frame for frame, _ in heard]
    assert chosen == first
    assert [second - first, third - second, green - third] == pytest.approx(
        [ONE_SECOND] * 3, abs=1
    )
