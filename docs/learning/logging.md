# Logging

`logging` reports problems that shouldn't stop the program. The code that finds a problem says what happened. A separate piece of code, set up once, decides where messages go and which ones matter.

```python
logger = logging.getLogger(__name__)

logger.warning("Can't save the lap records to %s: %s", self._path, error)
```

- **A logger per module.** `__name__` is the module's full name, so every message says where it came from. Loggers form a tree along the dots in their names, and messages travel up to the *root logger*.
- **Levels.** Each message has a level, from `DEBUG` up through `INFO`, `WARNING` and `ERROR` to `CRITICAL`. Anything below the chosen level is dropped.
- **Arguments, not f-strings.** The values are passed separately and only put into the message if it is going to be shown.

## Set up once

```python
logging.basicConfig(level=logging.WARNING)
```

`basicConfig` gives the root logger somewhere to send messages, which is stderr unless told otherwise. It's called once, at the start of `main`. An adapter never calls it, because where messages go is a choice for the whole program, just like which adapters to use.

## Why here

A bad lap-records file must never stop the game, so the store catches the error, renames the file to end in `.bad` and carries on with no records. Renaming it stops the next save from destroying it. Without a log message, the records would seem to vanish for no reason. A warning says what went wrong and where the old file is now.

A file that can't be read, perhaps because of its permissions, may still hold good records, so it's left where it is. Saving is turned off for the session as well. `os.replace` needs permission to change the *directory*, not the file, so a save could otherwise replace a file the game can't even read. One warning at start-up says that lap records won't be saved this session.

## Testing it

pytest's `caplog` fixture collects the messages logged during a test. The root logger's default level is `WARNING`, so lower levels are left out unless a test asks for them with `caplog.set_level`. `caplog.records` holds them as objects with a `levelname` and a `getMessage()`, and `caplog.text` is all of them as one string. The tests don't need to call `basicConfig` or read stderr.

## In the code

- [`adapters/lap_record_store.py`](../../src/hotlapper/adapters/lap_record_store.py): `logger`, used by `load`, `save` and `_set_aside`
- [`__main__.py`](../../src/hotlapper/__main__.py): `basicConfig`
- [`tests/test_lap_record_store.py`](../../tests/test_lap_record_store.py): `caplog`
