import logging
from array import array
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from typing import Final

import pygame
from pygame._sdl2 import sdl2
from pygame._sdl2.audio import AUDIO_F32, AudioDevice

from hotlapper.adapters.synth import BUFFER, SAMPLE_RATE, Synth
from hotlapper.domain.sound import SoundCue

logger = logging.getLogger(__name__)

SAMPLE_BYTES: Final = array("f").itemsize


class SilentSound:
    def update(self, cue: SoundCue) -> None:
        pass


class PygameSound:
    def __init__(self) -> None:
        self._synth = Synth()
        self._failed = False
        self._device = AudioDevice(
            devicename=None,
            iscapture=False,
            frequency=SAMPLE_RATE,
            audioformat=AUDIO_F32,
            numchannels=1,
            chunksize=BUFFER,
            allowed_changes=0,
            callback=self._fill,
        )
        self._device.pause(0)

    def update(self, cue: SoundCue) -> None:
        self._synth.cue(cue)

    def close(self) -> None:
        self._device.close()

    def _fill(self, _device: AudioDevice, buffer: memoryview) -> None:
        try:
            if not self._failed:
                samples = self._synth.render(len(buffer) // SAMPLE_BYTES)
                buffer[:] = array("f", samples).tobytes()
                return
        except Exception:
            self._failed = True
            logger.exception("The sound failed, so carrying on in silence")
        with suppress(Exception):
            buffer[:] = bytes(len(buffer))


@contextmanager
def open_sound() -> Iterator[PygameSound | SilentSound]:
    sound = _open()
    try:
        yield sound or SilentSound()
    finally:
        if sound is not None:
            sound.close()
        pygame.mixer.quit()


def _open() -> PygameSound | None:
    try:
        pygame.mixer.init()
        return PygameSound()
    except (pygame.error, sdl2.error) as error:
        logger.warning("Can't open the sound, so playing in silence: %s", error)
        return None
