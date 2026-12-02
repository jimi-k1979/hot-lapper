from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from hotlapper.domain.sound import SoundCue, SoundEvent

type Hz = float
type Cycles = float
type Samples = list[float]

SAMPLE_RATE: Final = 44_100
BUFFER: Final = 1024
ENGINE_DUTY: Final = 0.25
SQUARE: Final = 0.5
IDLE_HZ: Final[Hz] = 50.0
MAX_REVS_HZ: Final[Hz] = 300.0
ENGINE_LEVEL: Final = 0.4
BEEP_LEVEL: Final = 0.4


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
        self._beeps: list[_Beep] = []

    def cue(self, cue: SoundCue) -> None:
        self._cues.append(cue)

    def render(self, count: int) -> Samples:
        self._take_cues()
        mix = self._engine(count)
        for beep in self._beeps:
            for i, sample in enumerate(self._beep(beep, count)):
                mix[i] += sample
        self._beeps = [beep for beep in self._beeps if beep.samples_left > 0]
        return [max(-1.0, min(sample, 1.0)) for sample in mix]

    def _take_cues(self) -> None:
        while self._cues:
            cue = self._cues.popleft()
            self._revs = cue.revs
            for event in cue.events:
                if event in TONES:
                    tone = TONES[event]
                    samples = round(tone.seconds * SAMPLE_RATE)
                    self._beeps.append(_Beep(tone.hz, samples))

    def _engine(self, count: int) -> Samples:
        if self._revs is None:
            self._engine_hz = None
            return [0.0] * count
        hz = IDLE_HZ + (MAX_REVS_HZ - IDLE_HZ) * self._revs
        start = hz if self._engine_hz is None else self._engine_hz
        samples, self._engine_phase = pulse(
            self._engine_phase, start, hz, count, ENGINE_DUTY
        )
        self._engine_hz = hz
        return [ENGINE_LEVEL * sample for sample in samples]

    def _beep(self, beep: _Beep, count: int) -> Samples:
        playing = min(count, beep.samples_left)
        samples, beep.phase = pulse(beep.phase, beep.hz, beep.hz, playing, SQUARE)
        beep.samples_left -= playing
        return [BEEP_LEVEL * sample for sample in samples]
