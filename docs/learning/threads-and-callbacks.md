# Threads and callbacks

Most of Hot Lapper runs on one thread: the game loop. Sound is different. SDL asks for the next buffer of samples about 43 times a second, whenever the sound card is ready for it. It doesn't wait for the game loop to get round to it. To do this, SDL calls a Python function on its own *audio thread*. The game loop keeps running at the same time.

```python
self._device = AudioDevice(..., chunksize=BUFFER, callback=self._fill)
```

`self._fill` is a *bound method*, so SDL gets a callable that already knows which `PygameSound` it belongs to.

## Passing data between threads: `deque`

Two threads touch the `Synth`. The game loop hands it a `SoundCue` each frame, and the audio thread reads cues when it renders. If one thread changed a list while the other looped over it, the result would depend on timing.

```python
self._cues: deque[SoundCue] = deque()

def cue(self, cue: SoundCue) -> None:      # game loop
    self._cues.append(cue)

def _take_cues(self) -> None:              # audio thread
    while self._cues:
        cue = self._cues.popleft()
```

`collections.deque` documents `append` and `popleft` as *thread-safe*: each one happens whole, so no lock is needed. That makes it the usual way to hand things from one thread to another when a full `queue.Queue` (with blocking and timeouts) would be more than needed. Everything else in the `Synth`, such as the engine's phase and the beeps that are playing, is only touched by the audio thread, so it needs no protection.

## Never let an exception escape

An exception that escapes the callback isn't reported like one in the game loop. It runs on SDL's thread, and it crashes the whole process. So `_fill` catches `Exception`, logs it once, and plays silence from then on:

```python
try:
    if not self._failed:
        ...
        return
except Exception:
    self._failed = True
    logger.exception("The sound failed, so carrying on in silence")
with suppress(Exception):
    buffer[:] = bytes(len(buffer))
```

Catching every exception is normally a mistake, because it hides bugs. Here it's the right choice, because the alternative is losing the game. `logger.exception` logs the full traceback, so the bug isn't hidden. `contextlib.suppress` is a short way to write `try: ... except Exception: pass` around writing the silence.

## Raw samples: `array`

The callback gets a buffer of raw bytes to fill. The device was opened as `AUDIO_F32`, meaning 32-bit floats.

```python
buffer[:] = array("f", samples).tobytes()
```

`array.array("f", ...)` stores Python floats packed as C 32-bit floats, and `tobytes()` gives their raw bytes. Assigning to `buffer[:]` copies the bytes into the buffer SDL gave us. Writing `buffer = ...` would only rebind the local name and SDL would never see the samples. `array("f").itemsize` (4) is how many bytes each sample takes, which turns the buffer's length in bytes into a count of samples.

## Opening and closing it: `@contextmanager`

`open_sound` uses `@contextmanager` (see [context managers](context-managers.md)). It tries to open the device first, and only then yields:

```python
sound = _open()
try:
    yield sound or SilentSound()
finally:
    ...
```

The `yield` isn't inside the `try ... except` that handles a failed open. An exception raised in the body of the `with` block comes back into the generator at the `yield`. If that `yield` were inside the `except` handler's `try`, a `pygame.error` from the game itself would be mistaken for a failure to open the sound.

## In the code

- [`adapters/pygame_sound.py`](../../src/hotlapper/adapters/pygame_sound.py): `PygameSound._fill`, `open_sound`
- [`adapters/synth.py`](../../src/hotlapper/adapters/synth.py): `Synth.cue` and `Synth._take_cues`
