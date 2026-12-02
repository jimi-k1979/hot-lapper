import pytest

from hotlapper.adapters.synth import BUFFER, SAMPLE_RATE, Synth
from hotlapper.domain.sound import SoundCue, SoundEvent
from tests.waves import rising_edges

SILENT = SoundCue(revs=None)


def play(synth: Synth, seconds: float) -> list[float]:
    samples: list[float] = []
    while len(samples) < seconds * SAMPLE_RATE:
        samples += synth.render(BUFFER)
    return samples[: round(seconds * SAMPLE_RATE)]


def sounding(samples: list[float]) -> list[float]:
    return [sample for sample in samples if sample != 0]


def beep(*events: SoundEvent) -> list[float]:
    synth = Synth()
    synth.cue(SoundCue(revs=None, events=events))
    return play(synth, 1)


def test_a_new_synth_is_silent() -> None:
    assert sounding(Synth().render(BUFFER)) == []


@pytest.mark.parametrize(("revs", "hz"), [(0, 50), (0.5, 175), (1, 300)])
def test_the_engine_note_rises_in_pitch_with_the_revs(revs: float, hz: float) -> None:
    synth = Synth()
    synth.cue(SoundCue(revs=revs))
    synth.render(BUFFER)

    assert rising_edges(play(synth, 1)) == pytest.approx(hz, abs=2)


def test_the_engine_falls_silent_when_the_cue_carries_no_revs() -> None:
    synth = Synth()
    synth.cue(SoundCue(revs=0.5))
    synth.render(BUFFER)
    synth.cue(SILENT)

    assert sounding(synth.render(BUFFER)) == []


@pytest.mark.parametrize(
    ("event", "hz", "seconds"),
    [(SoundEvent.RED_LIGHT, 440, 0.15), (SoundEvent.GREEN_LIGHT, 880, 0.5)],
)
def test_a_start_light_beeps_at_its_pitch_for_its_time(
    event: SoundEvent, hz: float, seconds: float
) -> None:
    samples = sounding(beep(event))

    assert len(samples) == round(seconds * SAMPLE_RATE)
    assert rising_edges(samples) == pytest.approx(hz * seconds, abs=1)


def test_a_confirm_blip_is_higher_and_longer_than_a_move_blip() -> None:
    move = sounding(beep(SoundEvent.MENU_MOVE))
    confirm = sounding(beep(SoundEvent.MENU_CONFIRM))

    assert 0 < len(move) < len(confirm)
    assert rising_edges(move) / len(move) < rising_edges(confirm) / len(confirm)


def test_two_events_in_one_cue_both_play() -> None:
    together = beep(SoundEvent.MENU_CONFIRM, SoundEvent.GREEN_LIGHT)
    green = beep(SoundEvent.GREEN_LIGHT)
    blip = len(sounding(beep(SoundEvent.MENU_CONFIRM)))

    assert together[:blip] != green[:blip]
    assert together[blip:] == green[blip:]


def test_everything_at_once_stays_within_full_scale() -> None:
    synth = Synth()
    synth.cue(SoundCue(revs=1, events=tuple(SoundEvent) * 3))

    assert all(-1 <= sample <= 1 for sample in play(synth, 1))
