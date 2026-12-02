import pytest
from hypothesis import given
from hypothesis import strategies as st

from hotlapper.adapters.synth import SAMPLE_RATE, pulse
from tests.waves import rising_edges

ONE_SECOND = SAMPLE_RATE


@given(
    phase=st.floats(0, 1, exclude_max=True),
    hz=st.floats(20, 2000),
    count=st.integers(0, 4096),
    duty=st.sampled_from([0.25, 0.5]),
)
def test_a_pulse_gives_as_many_samples_as_asked_within_full_scale(
    phase: float, hz: float, count: int, duty: float
) -> None:
    samples, _ = pulse(phase, hz, hz, count, duty)

    assert len(samples) == count
    assert all(-1 <= sample <= 1 for sample in samples)


@pytest.mark.parametrize("hz", [50, 300, 440, 880])
def test_a_pulse_repeats_at_its_pitch(hz: float) -> None:
    samples, _ = pulse(0, hz, hz, ONE_SECOND, 0.25)

    assert rising_edges(samples) == pytest.approx(hz, abs=1)


def test_a_pulse_is_high_for_its_duty_and_has_no_offset() -> None:
    samples, _ = pulse(0, 100, 100, ONE_SECOND, 0.25)
    high = [sample for sample in samples if sample > 0]

    assert len(high) / len(samples) == pytest.approx(0.25, abs=0.01)
    assert sum(samples) == pytest.approx(0, abs=len(samples) * 0.01)


def test_the_phase_carries_from_one_buffer_to_the_next() -> None:
    whole, _ = pulse(0.1, 123, 123, 2048, 0.25)
    first, phase = pulse(0.1, 123, 123, 1024, 0.25)
    second, _ = pulse(phase, 123, 123, 1024, 0.25)

    assert first + second == pytest.approx(whole)


def test_a_pulse_slides_from_one_pitch_to_the_next() -> None:
    samples, _ = pulse(0, 50, 300, ONE_SECOND, 0.25)
    first_half, second_half = samples[: ONE_SECOND // 2], samples[ONE_SECOND // 2 :]

    assert rising_edges(samples) == pytest.approx(175, abs=2)
    assert rising_edges(first_half) < rising_edges(second_half)
