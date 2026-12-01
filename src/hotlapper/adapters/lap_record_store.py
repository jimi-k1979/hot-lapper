import json
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

from hotlapper.domain.lap_time import LapRecords

logger = logging.getLogger(__name__)


class JsonLapRecordStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._can_save = True

    def load(self) -> LapRecords:
        try:
            return _parse(self._path.read_text("utf-8"))
        except FileNotFoundError:
            return {}
        except OSError as error:
            self._can_save = False
            logger.warning(
                "Can't read %s, so lap records won't be saved this session: %s",
                self._path,
                error,
            )
            return {}
        except (ValueError, RecursionError) as error:
            self._set_aside(error)
            return {}

    def save(self, records: LapRecords) -> None:
        if not self._can_save:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with _atomic_write(self._path) as file:
                json.dump({"version": 1, "records": dict(records)}, file)
        except OSError as error:
            logger.warning("Can't save the lap records to %s: %s", self._path, error)

    def _set_aside(self, problem: Exception) -> None:
        bad = self._path.with_name(f"{self._path.name}.bad")
        logger.warning("Can't use the lap records, so moving to %s: %s", bad, problem)
        try:
            self._path.replace(bad)
        except OSError as error:
            logger.warning("Can't set %s aside: %s", self._path, error)


def _parse(text: str) -> LapRecords:
    match json.loads(text):
        case {"version": 1, "records": dict() as records} if all(
            type(time) is int and time > 0 for time in records.values()
        ):
            return records
    raise ValueError("not version 1 lap records")


@contextmanager
def _atomic_write(path: Path) -> Iterator[TextIO]:
    temporary = path.with_name(f"{path.name}.tmp")
    try:
        with temporary.open("w", encoding="utf-8") as file:
            yield file
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
