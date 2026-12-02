from typing import Protocol

from hotlapper.domain.controls import Controls
from hotlapper.domain.frame import Frame
from hotlapper.domain.lap_time import LapRecords
from hotlapper.domain.sound import SoundCue

type Seconds = float


class Clock(Protocol):
    def now(self) -> Seconds: ...


class Keyboard(Protocol):
    def poll(self) -> Controls: ...


class Renderer(Protocol):
    def present(self, frame: Frame) -> None: ...

    def toggle_fullscreen(self) -> None: ...


class Sound(Protocol):
    def update(self, cue: SoundCue) -> None: ...


class LapRecordStore(Protocol):
    def load(self) -> LapRecords: ...

    def save(self, records: LapRecords) -> None: ...
