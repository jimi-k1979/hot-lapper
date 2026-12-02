import logging
import os
from pathlib import Path

from hotlapper.adapters.circuit_loader import load_circuits
from hotlapper.adapters.clock import PerfCounterClock
from hotlapper.adapters.lap_record_store import JsonLapRecordStore
from hotlapper.adapters.pygame_display import PygameDisplay
from hotlapper.adapters.pygame_keyboard import PygameKeyboard
from hotlapper.adapters.pygame_sound import open_sound
from hotlapper.application.loop import Game


def lap_records_path() -> Path:
    data_home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data_home) / "hot-lapper" / "lap-records.json"


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    circuits = load_circuits()
    store = JsonLapRecordStore(lap_records_path())
    with PygameDisplay() as display, open_sound() as sound:
        Game(
            PerfCounterClock(), PygameKeyboard(), display, sound, store, circuits
        ).run()


if __name__ == "__main__":
    main()
