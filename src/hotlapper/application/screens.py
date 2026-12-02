from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import Final

from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.circuit import Circuit
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import Frame
from hotlapper.domain.lap_time import LapRecords, LapTime, breaks_record
from hotlapper.domain.menus import (
    Answer,
    TitleItem,
    car_select_frame,
    circuit_select_frame,
    results_frame,
    title_frame,
)
from hotlapper.domain.overlay import PauseItem
from hotlapper.domain.race import (
    RED_LIGHTS,
    Race,
    RaceOutcome,
    drive,
    lights_on,
    start_race,
)
from hotlapper.domain.race_view import race_frame
from hotlapper.domain.report import mechanics_report
from hotlapper.domain.sound import SoundCue, SoundEvent, race_cue, race_events

FIRST_LAP_COUNT: Final = 3
MIN_LAPS: Final = 1
MAX_LAPS: Final = 15
STRANDED_SHOWN_FOR: Final = 2.5


@dataclass(frozen=True, slots=True)
class Choices:
    circuit: int = 0
    laps: int = FIRST_LAP_COUNT
    car: int = 0


@dataclass(frozen=True, slots=True)
class Title:
    choices: Choices = Choices()
    item: TitleItem = TitleItem.START
    reset: Answer | None = None


@dataclass(frozen=True, slots=True)
class CircuitSelect:
    choices: Choices


@dataclass(frozen=True, slots=True)
class LapCount:
    choices: Choices
    laps: int


@dataclass(frozen=True, slots=True)
class CarSelect:
    choices: Choices


@dataclass(frozen=True, slots=True)
class Racing:
    choices: Choices
    race: Race
    pause: PauseItem | None = None
    ended_for: float = 0


@dataclass(frozen=True, slots=True)
class Results:
    choices: Choices
    outcome: RaceOutcome
    lap: int
    best_lap: LapTime | None
    report: tuple[str, ...]
    record_broken: bool = False


type Screen = Title | CircuitSelect | LapCount | CarSelect | Racing | Results


def transition(
    screen: Screen,
    controls: Controls,
    circuits: Sequence[Circuit],
    records: LapRecords,
    dt: float,
) -> tuple[Screen | None, LapRecords, tuple[SoundEvent, ...]]:
    next_screen: Screen | None = screen
    race_commands: list[Command] = []
    events: list[SoundEvent] = []
    for command in controls.commands:
        match next_screen:
            case None:
                break
            case Racing(pause=None):
                race_commands.append(command)
            case Title(reset=Answer.YES) if command is Command.CONFIRM:
                records = {}
        on = _on(next_screen, command, circuits)
        events.extend(_menu_blip(command, next_screen, on))
        next_screen, records = _update_records(next_screen, on, circuits, records)
    match next_screen:
        case Racing(pause=None):
            race_controls = replace(controls, commands=tuple(race_commands))
            raced, race_sounds = _race_on(next_screen, race_controls, circuits, dt)
            events.extend(race_sounds)
            next_screen, records = _update_records(
                next_screen, raced, circuits, records
            )
    events.extend(_light_beeps(screen, next_screen))
    return next_screen, records, tuple(events)


def _light_beeps(screen: Screen, next_screen: Screen | None) -> Iterator[SoundEvent]:
    for light in range(_lights_on(screen), _lights_on(next_screen)):
        yield SoundEvent.RED_LIGHT if light < RED_LIGHTS else SoundEvent.GREEN_LIGHT


def _lights_on(screen: Screen | None) -> int:
    match screen:
        case Racing(race=race):
            return lights_on(race.until_green)
    return 0


def _menu_blip(
    command: Command, screen: Screen, next_screen: Screen | None
) -> Iterator[SoundEvent]:
    if next_screen is None or next_screen == screen:
        return
    match command:
        case Command.UP | Command.DOWN | Command.LEFT | Command.RIGHT:
            yield SoundEvent.MENU_MOVE
        case Command.CONFIRM | Command.BACK:
            yield SoundEvent.MENU_CONFIRM


def _update_records(
    screen: Screen,
    next_screen: Screen | None,
    circuits: Sequence[Circuit],
    records: LapRecords,
) -> tuple[Screen | None, LapRecords]:
    match screen, next_screen:
        case Racing(), Results(choices=choices, best_lap=int() as best_lap) as results:
            circuit_id = circuits[choices.circuit].circuit_id
            if breaks_record(best_lap, records.get(circuit_id)):
                broken = replace(results, record_broken=True)
                return broken, {**records, circuit_id: best_lap}
    return next_screen, records


def _race_on(
    racing: Racing, controls: Controls, circuits: Sequence[Circuit], dt: float
) -> tuple[Racing | Results, tuple[SoundEvent, ...]]:
    choices = racing.choices
    circuit, car = circuits[choices.circuit], CAR_ROSTER[choices.car]
    race = drive(racing.race, controls, circuit, car, dt)
    events = tuple(race_events(racing.race, race))
    match race.outcome:
        case None:
            return replace(racing, race=race), events
        case RaceOutcome.STRANDED if racing.ended_for < STRANDED_SHOWN_FOR:
            return replace(racing, race=race, ended_for=racing.ended_for + dt), events
        case outcome:
            return _results(choices, race, outcome), events


def _on(screen: Screen, command: Command, circuits: Sequence[Circuit]) -> Screen | None:
    if command is Command.QUIT:
        return None
    match screen:
        case Title(reset=None):
            return _title(screen, command)
        case Title():
            return _reset_confirmation(screen, command)
        case CircuitSelect():
            return _circuit_select(screen, command, len(circuits))
        case LapCount():
            return _lap_count(screen, command)
        case CarSelect():
            return _car_select(screen, command, circuits)
        case Racing(pause=PauseItem() as item):
            return _pause_menu(screen, item, command)
        case Racing():
            return _racing(screen, command)
        case Results(choices=choices):
            return CircuitSelect(choices) if command is Command.CONFIRM else screen


def _title(title: Title, command: Command) -> Screen | None:
    items = list(TitleItem)
    match command, title.item:
        case ((Command.UP | Command.DOWN), item):
            index = _moved(items.index(item), command, 0, len(items) - 1)
            return replace(title, item=items[index])
        case Command.CONFIRM, TitleItem.START:
            return CircuitSelect(title.choices)
        case Command.CONFIRM, TitleItem.RESET:
            return replace(title, reset=Answer.NO)
        case (Command.CONFIRM, TitleItem.QUIT) | (Command.BACK, _):
            return None
    return title


def _reset_confirmation(title: Title, command: Command) -> Screen:
    match command:
        case Command.LEFT:
            return replace(title, reset=Answer.YES)
        case Command.RIGHT:
            return replace(title, reset=Answer.NO)
        case Command.CONFIRM | Command.BACK:
            return replace(title, reset=None)
    return title


def _circuit_select(
    select: CircuitSelect, command: Command, circuit_count: int
) -> Screen:
    choices = select.choices
    match command:
        case Command.LEFT | Command.RIGHT:
            circuit = _moved(choices.circuit, command, 0, circuit_count - 1)
            return CircuitSelect(replace(choices, circuit=circuit))
        case Command.CONFIRM:
            return LapCount(choices, choices.laps)
        case Command.BACK:
            return Title(choices)
    return select


def _lap_count(prompt: LapCount, command: Command) -> Screen:
    match command:
        case Command.LEFT | Command.RIGHT:
            laps = _moved(prompt.laps, command, MIN_LAPS, MAX_LAPS)
            return replace(prompt, laps=laps)
        case Command.CONFIRM:
            return CarSelect(replace(prompt.choices, laps=prompt.laps))
        case Command.BACK:
            return CircuitSelect(prompt.choices)
    return prompt


def _car_select(
    select: CarSelect, command: Command, circuits: Sequence[Circuit]
) -> Screen:
    choices = select.choices
    match command:
        case Command.UP | Command.DOWN:
            car = _moved(choices.car, command, 0, len(CAR_ROSTER) - 1)
            return CarSelect(replace(choices, car=car))
        case Command.CONFIRM:
            circuit = circuits[choices.circuit]
            return Racing(choices, start_race(circuit, choices.laps))
        case Command.BACK:
            return CircuitSelect(choices)
    return select


def _racing(racing: Racing, command: Command) -> Racing:
    if command is Command.BACK and racing.race.outcome is None:
        return replace(racing, pause=PauseItem.RESUME)
    return racing


def _pause_menu(racing: Racing, item: PauseItem, command: Command) -> Racing | Results:
    items = list(PauseItem)
    match command, item:
        case ((Command.UP | Command.DOWN), _):
            index = _moved(items.index(item), command, 0, len(items) - 1)
            return replace(racing, pause=items[index])
        case (Command.CONFIRM, PauseItem.RESUME) | (Command.BACK, _):
            return replace(racing, pause=None)
        case Command.CONFIRM, PauseItem.RETIRE:
            return _results(racing.choices, racing.race, RaceOutcome.RETIRED)
    return racing


def _results(choices: Choices, race: Race, outcome: RaceOutcome) -> Results:
    report = mechanics_report(race, outcome)
    return Results(choices, outcome, race.lap, race.best_lap, report)


def _moved(value: int, command: Command, lowest: int, highest: int) -> int:
    step = -1 if command in (Command.UP, Command.LEFT) else 1
    return max(lowest, min(value + step, highest))


def frame_for(
    screen: Screen, circuits: Sequence[Circuit], records: LapRecords
) -> Frame:
    match screen:
        case Title(item=item, reset=reset):
            return title_frame(item, reset)
        case CircuitSelect(choices=choices):
            return circuit_select_frame(circuits, choices.circuit, records)
        case LapCount(choices=choices, laps=laps):
            return circuit_select_frame(circuits, choices.circuit, records, laps)
        case CarSelect(choices=choices):
            return car_select_frame(choices.car)
        case Racing(choices=choices, race=race, pause=pause):
            circuit, car = circuits[choices.circuit], CAR_ROSTER[choices.car]
            return race_frame(circuit, car, race, pause)
        case Results(choices=choices, outcome=outcome, lap=lap, best_lap=best_lap):
            record = records.get(circuits[choices.circuit].circuit_id)
            return results_frame(
                outcome, lap, best_lap, record, screen.record_broken, screen.report
            )


def cue_for(
    screen: Screen, circuits: Sequence[Circuit], events: tuple[SoundEvent, ...]
) -> SoundCue:
    match screen:
        case Racing(choices=choices, race=race, pause=None):
            circuit, car = circuits[choices.circuit], CAR_ROSTER[choices.car]
            return race_cue(race, circuit, car, events)
    return SoundCue(revs=None, events=events)
