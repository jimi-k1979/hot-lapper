# `type` aliases

Python 3.12 added the `type` statement (PEP 695) for naming a type:

```python
type Seconds = float
type Frame = MenuFrame | RaceFrame
type Rect = tuple[int, int, int, int]
```

An alias is not a new type. Any `float` is accepted where `Seconds` is expected. What it adds is meaning: `def now(self) -> Seconds` says more than `-> float`. It also gives one place to change if the underlying type ever changes. The right-hand side is evaluated lazily, so an alias can refer to classes defined further down the file.

## Why here

- `Seconds` documents the unit at every port and in the loop.
- `Revs`, `Newtons` and `NewtonMetres` keep the units of the car model clear, but mypy won't catch one being used as another, since all three are `float`.
- `LapTime` is an `int`: a whole number of milliseconds. Whole numbers compare exactly, so two laps either tie or one is faster by at least a millisecond.
- `LapRecords` is a `Mapping[CircuitId, LapTime]`. `Mapping` has no methods that change it, so mypy stops anyone changing the records in place. A new record or a reset always makes a new mapping, and that is how the loop knows there is something to save.
- `Screen` names the union of screen states (`Title | CircuitSelect | LapCount | CarSelect | Racing | Results`). `Frame` has two members: every menu draws with the same parts, so they share `MenuFrame`, and the race has its own `RaceFrame`. A new member changes no signature that uses the alias.
- `Shape` names everything the display can draw in one go (`Box | Line | Text | Polygon | Circle`). The cockpit is a tuple of them, drawn in order, so later shapes cover earlier ones.
- `Rect`, `Pixel` and `RGB` name tuple shapes that would otherwise be repeated.

## In the code

- [`application/ports.py`](../../src/hotlapper/application/ports.py): `Seconds`
- [`application/screens.py`](../../src/hotlapper/application/screens.py): `Screen`
- [`domain/frame.py`](../../src/hotlapper/domain/frame.py): `Frame`, `Shape` and `Pixel`
- [`domain/font.py`](../../src/hotlapper/domain/font.py): `Rect` and `Glyph`
- [`domain/circuit.py`](../../src/hotlapper/domain/circuit.py): `Metres`, `Point` and the `Section` union
- [`domain/lap_time.py`](../../src/hotlapper/domain/lap_time.py): `LapTime` and `LapRecords`
- [`domain/car.py`](../../src/hotlapper/domain/car.py): `Revs`, `Newtons` and `NewtonMetres`
- [`adapters/pygame_display.py`](../../src/hotlapper/adapters/pygame_display.py): `RGB`
