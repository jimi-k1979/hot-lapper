import math
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from random import Random
from typing import Final

from hotlapper.domain.sound import SoundCue, SoundEvent

type Hz = float
type Cycles = float
type Samples = list[float]
type Poles = tuple[float, float]

SAMPLE_RATE: Final = 44_100
BUFFER: Final = 1024
ENGINE_DUTY: Final = 0.25
SQUARE: Final = 0.5
IDLE_HZ: Final[Hz] = 50.0
MAX_REVS_HZ: Final[Hz] = 300.0
ENGINE_LEVEL: Final = 0.4
BEEP_LEVEL: Final = 0.4
OUT_OF_FUEL_SECONDS: Final = 1.0
RUMBLE_SMOOTHING: Final = 0.02
RUMBLE_LEVEL: Final = 7.0
SQUEAL_HZ: Final[Hz] = 1500.0
SQUEAL_WOBBLE: Final = 0.15
SQUEAL_WOBBLES_HZ: Final[Hz] = 20.0
SQUEAL_LEVEL: Final = 0.15


@dataclass(frozen=True, slots=True)
class Tone:
    hz: Hz
    seconds: float


TONES: Final[Mapping[SoundEvent, Tone]] = {
    SoundEvent.RED_LIGHT: Tone(440, 0.15),
    SoundEvent.GREEN_LIGHT: Tone(880, 0.5),
    SoundEvent.MENU_MOVE: Tone(660, 0.04),
    SoundEvent.MENU_CONFIRM: Tone(990, 0.07),
}


def pulse(
    phase: Cycles, start: Hz, end: Hz, count: int, duty: float
) -> tuple[Samples, Cycles]:
    samples = []
    slide = (end - start) / count if count else 0
    for i in range(count):
        samples.append(1 - duty if phase < duty else -duty)
        phase = (phase + (start + slide * i) / SAMPLE_RATE) % 1
    return samples, phase


@dataclass(frozen=True, slots=True)
class Noise:
    seconds: float
    level: float
    rumble: bool = False


NOISES: Final[Mapping[SoundEvent, tuple[Noise, ...]]] = {
    SoundEvent.HAZARD_HIT: (Noise(0.15, 0.6),),
    SoundEvent.BLOW_UP: (Noise(0.3, 1.0), Noise(1.5, 15.0, rumble=True)),
}


def wobbling_square(
    phase: Cycles, wobble: Cycles, count: int
) -> tuple[Samples, Cycles, Cycles]:
    samples = []
    for _ in range(count):
        samples.append(1 - SQUARE if phase < SQUARE else -SQUARE)
        hz = SQUEAL_HZ * (1 + SQUEAL_WOBBLE * math.sin(2 * math.pi * wobble))
        phase = (phase + hz / SAMPLE_RATE) % 1
        wobble = (wobble + SQUEAL_WOBBLES_HZ / SAMPLE_RATE) % 1
    return samples, phase, wobble


def low_pass(noise: Samples, poles: Poles, smoothing: float) -> tuple[Samples, Poles]:
    first, second = poles
    samples = []
    for sample in noise:
        first += smoothing * (sample - first)
        second += smoothing * (first - second)
        samples.append(second)
    return samples, (first, second)


def dying_away(samples: Samples, samples_left: int, total: int) -> Samples:
    return [
        sample * ((samples_left - i) / total) ** 2 for i, sample in enumerate(samples)
    ]


@dataclass(slots=True)
class _Burst:
    noise: Noise
    samples_left: int
    waiting: int = 0
    poles: Poles = (0, 0)


@dataclass(slots=True)
class _Slide:
    hz: Hz
    samples_left: int


@dataclass(slots=True)
class _Beep:
    hz: Hz
    samples_left: int
    phase: Cycles = 0


class Synth:
    def __init__(self) -> None:
        self._cues: deque[SoundCue] = deque()
        self._revs: float | None = None
        self._engine_hz: Hz | None = None
        self._engine_phase: Cycles = 0
        self._slide: _Slide | None = None
        self._beeps: list[_Beep] = []
        self._bursts: list[_Burst] = []
        self._random = Random()
        self._squealing = False
        self._squeal_phase: Cycles = 0
        self._squeal_wobble: Cycles = 0
        self._rumbling = False
        self._rumble_poles: Poles = (0, 0)

    def cue(self, cue: SoundCue) -> None:
        self._cues.append(cue)

    def render(self, count: int) -> Samples:
        self._take_cues()
        mix = self._engine(count)
        _mix_in(mix, self._squeal(count))
        _mix_in(mix, self._rumble(count))
        for beep in self._beeps:
            _mix_in(mix, self._beep(beep, count))
        for burst in self._bursts:
            _mix_in(mix, self._burst(burst, count))
        self._beeps = [beep for beep in self._beeps if beep.samples_left > 0]
        self._bursts = [burst for burst in self._bursts if burst.samples_left > 0]
        return [max(-1.0, min(sample, 1.0)) for sample in mix]

    def _take_cues(self) -> None:
        while self._cues:
            cue = self._cues.popleft()
            self._revs = cue.revs
            self._squealing = cue.tyre_squeal
            self._rumbling = cue.grass_rumble
            for event in cue.events:
                if event in TONES:
                    tone = TONES[event]
                    self._beeps.append(_Beep(tone.hz, _samples(tone.seconds)))
                if event is SoundEvent.OUT_OF_FUEL and self._engine_hz is not None:
                    samples = _samples(OUT_OF_FUEL_SECONDS)
                    self._slide = _Slide(self._engine_hz, samples)
                waiting = self._bursts_left() if event is SoundEvent.BLOW_UP else 0
                for noise in NOISES.get(event, ()):
                    samples = _samples(noise.seconds)
                    self._bursts.append(_Burst(noise, samples, waiting))

    def _engine(self, count: int) -> Samples:
        if self._revs is None:
            self._engine_hz = None
            sliding = self._sliding(count)
            return sliding + [0.0] * (count - len(sliding))
        self._slide = None
        hz = IDLE_HZ + (MAX_REVS_HZ - IDLE_HZ) * self._revs
        start = hz if self._engine_hz is None else self._engine_hz
        samples, self._engine_phase = pulse(
            self._engine_phase, start, hz, count, ENGINE_DUTY
        )
        self._engine_hz = hz
        return [ENGINE_LEVEL * sample for sample in samples]

    def _sliding(self, count: int) -> Samples:
        slide = self._slide
        if slide is None:
            return []
        total = _samples(OUT_OF_FUEL_SECONDS)
        left = slide.samples_left
        length = min(count, left)
        start, end = slide.hz * left / total, slide.hz * (left - length) / total
        samples, self._engine_phase = pulse(
            self._engine_phase, start, end, length, ENGINE_DUTY
        )
        slide.samples_left -= length
        if slide.samples_left == 0:
            self._slide = None
        fading = [(left - i) / total for i in range(length)]
        return [
            ENGINE_LEVEL * fade * sample
            for fade, sample in zip(fading, samples, strict=True)
        ]

    def _beep(self, beep: _Beep, count: int) -> Samples:
        playing = min(count, beep.samples_left)
        samples, beep.phase = pulse(beep.phase, beep.hz, beep.hz, playing, SQUARE)
        beep.samples_left -= playing
        return [BEEP_LEVEL * sample for sample in samples]

    def _burst(self, burst: _Burst, count: int) -> Samples:
        waiting = min(count, burst.waiting)
        burst.waiting -= waiting
        length = min(count - waiting, burst.samples_left)
        samples = self._noise(length)
        total = _samples(burst.noise.seconds)
        if burst.noise.rumble:
            falling = RUMBLE_SMOOTHING * burst.samples_left / total
            samples, burst.poles = low_pass(samples, burst.poles, falling)
        samples = dying_away(samples, burst.samples_left, total)
        burst.samples_left -= length
        return [0.0] * waiting + [burst.noise.level * sample for sample in samples]

    def _squeal(self, count: int) -> Samples:
        if not self._squealing:
            return []
        samples, self._squeal_phase, self._squeal_wobble = wobbling_square(
            self._squeal_phase, self._squeal_wobble, count
        )
        return [SQUEAL_LEVEL * sample for sample in samples]

    def _rumble(self, count: int) -> Samples:
        if not self._rumbling:
            return []
        samples, self._rumble_poles = low_pass(
            self._noise(count), self._rumble_poles, RUMBLE_SMOOTHING
        )
        return [RUMBLE_LEVEL * sample for sample in samples]

    def _bursts_left(self) -> int:
        return max(
            (burst.waiting + burst.samples_left for burst in self._bursts), default=0
        )

    def _noise(self, count: int) -> Samples:
        return [self._random.uniform(-1, 1) for _ in range(count)]


def _mix_in(mix: Samples, samples: Samples) -> None:
    for i, sample in enumerate(samples):
        mix[i] += sample


def _samples(seconds: float) -> int:
    return round(seconds * SAMPLE_RATE)
