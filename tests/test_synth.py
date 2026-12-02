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


def play_cue(cue: SoundCue, seconds: float) -> list[float]:
    synth = Synth()
    synth.cue(cue)
    return play(synth, seconds)


def beep(*events: SoundEvent) -> list[float]:
    return play_cue(SoundCue(revs=None, events=events), 1)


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


def test_running_out_of_fuel_slides_the_engine_note_down_to_silence_in_a_second() -> (
    None
):
    synth = Synth()
    synth.cue(SoundCue(revs=0.5))
    synth.render(BUFFER)
    synth.cue(SoundCue(revs=None, events=(SoundEvent.OUT_OF_FUEL,)))
    samples = play(synth, 2)
    sliding = sounding(samples)
    quarter = len(sliding) // 4

    assert len(sliding) == pytest.approx(SAMPLE_RATE, rel=0.02)
    assert sounding(samples[SAMPLE_RATE + BUFFER :]) == []
    assert rising_edges(sliding[:quarter]) > 2 * rising_edges(sliding[-quarter:])
    assert loudness(sliding[-quarter:]) < loudness(sliding[:quarter])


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


def loudness(samples: list[float]) -> float:
    return max(abs(sample) for sample in samples)


def test_a_hazard_hit_is_a_noise_burst_that_dies_away_in_a_moment() -> None:
    samples = sounding(beep(SoundEvent.HAZARD_HIT))
    tenth = len(samples) // 10

    assert len(samples) == pytest.approx(0.15 * SAMPLE_RATE, rel=0.01)
    assert rising_edges(samples) > len(samples) / 10
    assert loudness(samples[-tenth:]) < loudness(samples[:tenth]) / 10


def test_a_blow_up_is_a_loud_burst_falling_to_a_rumble_over_a_second_and_a_half() -> (
    None
):
    samples = sounding(play_cue(SoundCue(revs=None, events=(SoundEvent.BLOW_UP,)), 2))
    hit = sounding(beep(SoundEvent.HAZARD_HIT))
    tenth = len(samples) // 10
    start, end = samples[:tenth], samples[-tenth:]

    assert len(samples) == pytest.approx(1.5 * SAMPLE_RATE, rel=0.01)
    assert loudness(samples) > loudness(hit)
    assert rising_edges(end) < rising_edges(start) / 10


def test_the_blow_ups_rumble_falls_in_pitch_as_it_dies_away() -> None:
    samples = sounding(play_cue(SoundCue(revs=None, events=(SoundEvent.BLOW_UP,)), 2))
    tenth = len(samples) // 10
    after_the_burst, near_the_end = (
        samples[3 * tenth : 5 * tenth],
        samples[-2 * tenth :],
    )

    assert rising_edges(near_the_end) < rising_edges(after_the_burst) / 2


def test_a_wreck_holds_the_blow_up_until_the_thud_has_played() -> None:
    wreck = SoundCue(revs=None, events=(SoundEvent.HAZARD_HIT, SoundEvent.BLOW_UP))
    samples = play_cue(wreck, 2)
    thud = len(sounding(beep(SoundEvent.HAZARD_HIT)))

    assert len(sounding(samples)) == pytest.approx(1.65 * SAMPLE_RATE, rel=0.01)
    assert loudness(samples[thud - 100 : thud]) < loudness(samples[thud : thud + 100])


def test_the_tyres_squeal_at_about_one_and_a_half_kilohertz_while_cued() -> None:
    synth = Synth()
    synth.cue(SoundCue(revs=None, tyre_squeal=True))
    squealing = play(synth, 1)
    synth.cue(SILENT)
    synth.render(BUFFER)

    assert rising_edges(squealing) == pytest.approx(1500, rel=0.05)
    assert len(set(squealing)) == 2
    assert sounding(synth.render(BUFFER)) == []


def test_the_squeal_wobbles_in_pitch() -> None:
    squealing = play_cue(SoundCue(revs=None, tyre_squeal=True), 1)
    hundredths = [
        rising_edges(squealing[i : i + SAMPLE_RATE // 100])
        for i in range(0, SAMPLE_RATE, SAMPLE_RATE // 100)
    ]

    assert max(hundredths) - min(hundredths) >= 2


def test_the_grass_rumbles_low_while_cued() -> None:
    synth = Synth()
    synth.cue(SoundCue(revs=None, grass_rumble=True))
    rumbling = play(synth, 1)
    synth.cue(SILENT)
    synth.render(BUFFER)

    assert 20 < rising_edges(rumbling) < 300
    assert loudness(rumbling) > 0.2
    assert sounding(synth.render(BUFFER)) == []


def test_everything_at_once_stays_within_full_scale() -> None:
    synth = Synth()
    everything = SoundCue(
        revs=1, grass_rumble=True, tyre_squeal=True, events=tuple(SoundEvent) * 3
    )
    synth.cue(everything)

    assert all(-1 <= sample <= 1 for sample in play(synth, 1))
