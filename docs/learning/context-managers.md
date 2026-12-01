# Context managers

A `with` block guarantees that clean-up runs however the block is left, once it has been entered: by falling off the end, by `return` or by an exception.

```python
with PygameDisplay() as display:
    Game(..., display, ...).run()
```

Any class with two special methods works:

- `__enter__(self)` runs at the start of the block. Its return value is what `as` binds.
- `__exit__(self, exc_type, exc, traceback)` runs at the end, whenever `__enter__` has returned successfully. The three arguments describe the exception that is propagating, or are all `None`. Returning nothing (`None`) lets any exception carry on.

## `Self`

`__enter__` returns the display itself, and is annotated `-> Self` (from `typing`). `Self` means "an instance of whatever class this method was called on", so a subclass would get its own type back without overriding the annotation.

## Why here

pygame's display must be initialised before the window opens and shut down afterwards, or the window can linger after an error. Putting `pygame.display.init()` in `__enter__` and `pygame.display.quit()` in `__exit__` ties the window's lifetime to the block in `main`. The smoke test checks that the display is shut down once the block ends.

## Writing one as a generator: `@contextmanager`

`contextlib.contextmanager` turns a generator function (see [generators](generators.md)) into a context manager, with no class needed:

```python
@contextmanager
def _atomic_write(path: Path) -> Iterator[TextIO]:
    temporary = path.with_name(f"{path.name}.tmp")
    try:
        with temporary.open("w", encoding="utf-8") as file:
            yield file
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
```

Everything before the `yield` is the `__enter__` half, and the yielded value is what `as` binds. Everything after it is the `__exit__` half. If the `with` block raises, the exception is raised again at the `yield`, so an ordinary `try`/`finally` does the clean-up.

Writing straight over the lap records could leave half a file behind if the write failed. Instead, the new records go into a temporary file beside the old one. The inner `with` closes that file, so all of it has been handed to the operating system, and then `os.replace` swaps it into place in one step. Anyone opening the records sees either the old file or the new one, never a mixture. The temporary file has to be in the same directory because a swap in one step only works within one filesystem.

If the block raises, `os.replace` is skipped and the old records are untouched. Either way, `finally` removes the temporary file. After a successful swap it has already gone, which is why `missing_ok=True` is there.

A class still suits `PygameDisplay`, because the display has other methods and keeps its state between frames. The atomic write is only a set-up and a clean-up, so a generator is shorter.

## In the code

- [`adapters/pygame_display.py`](../../src/hotlapper/adapters/pygame_display.py): `PygameDisplay.__enter__` and `__exit__`
- [`adapters/lap_record_store.py`](../../src/hotlapper/adapters/lap_record_store.py): `_atomic_write`
- [`__main__.py`](../../src/hotlapper/__main__.py): the `with` block
