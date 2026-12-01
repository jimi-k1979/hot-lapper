# Frozen, slotted dataclasses

`@dataclass` writes `__init__`, `__repr__` and `__eq__` for you from the class's annotated fields. Two options turn it into a good value type:

- **`frozen=True`**: assigning to a field after construction raises `FrozenInstanceError`. To "change" a value you build a new one, usually with `dataclasses.replace(old, field=new)`. Frozen instances are also hashable.
- **`slots=True`**: the class gets `__slots__` instead of a per-instance `__dict__`. Instances are smaller and faster, and, even on a class that isn't frozen, a typo such as `point.z = 1` fails instead of quietly adding a new attribute.

```python
@dataclass(frozen=True, slots=True)
class Controls:
    accelerate: bool = False
    brake: bool = False
    commands: tuple[Command, ...] = ()
```

Fields that hold collections use `tuple`, not `list`, so the value is immutable all the way down.

## Why here

A `Controls` snapshot is shared by every fixed step in a tick, and a `Frame` is handed from the core to the renderer. If either could be changed in place, one part of the game could change what another part sees. Being frozen rules that out, and `==` comparisons make the tests read naturally (`assert player.game.screen == CircuitSelect(Choices(circuit=1))`).

The loop uses `replace` to clear the edge commands after the first step: `replace(controls, commands=())`. The race uses it to move the car: `drive` replaces only the fields that driving changes, so the fuel and wear carry over untouched. The screen flow uses it to move a menu's cursor: `replace(title, item=TitleItem.QUIT)` is a new `Title` with every other field copied.

A frozen dataclass instance can be a field's default, as in `choices: Choices = Choices()`. Dataclasses refuse mutable defaults such as a list, because every instance would share the one object, but a frozen instance can never change, so sharing it is safe.

A frozen dataclass can still have values that are worked out rather than stored. `@property` makes a method read like an attribute. `circuit.length` is worked out from the segments each time, so it can never disagree with them. A car's `max_revs` is likewise read from the last point of its torque curve, where the torque reaches zero.

A property can also rule out combinations that make no sense. Only an automatic has shift points, so `CarSpec` stores `shift_points: ShiftPoints | None = None` and works out `transmission` from it. If both were stored, a manual with shift points could be created by mistake. Checking `car.shift_points is not None` also tells mypy that it is a `ShiftPoints` from there on. Fields with defaults must come after those without, so `shift_points` is the last field.

## In the code

- [`domain/controls.py`](../../src/hotlapper/domain/controls.py): `Controls`
- [`domain/frame.py`](../../src/hotlapper/domain/frame.py): the shapes, `Dashboard`, `MenuFrame` and `RaceFrame`
- [`domain/race.py`](../../src/hotlapper/domain/race.py): `Race`, its `lap` property worked out from the line crossings, and `replace` in `drive`
- [`domain/road.py`](../../src/hotlapper/domain/road.py): `RoadView`, a frozen dataclass with a method, `spot`, that says where a point on the ground appears
- [`domain/car.py`](../../src/hotlapper/domain/car.py): `CarSpec`, its `max_revs` and `transmission` properties, `ShiftPoints`, `SteeringRates` and the car roster
- [`application/screens.py`](../../src/hotlapper/application/screens.py): the screen states and the `Choices` they carry
- [`domain/circuit.py`](../../src/hotlapper/domain/circuit.py): `Straight`, `Corner`, `Segment` and `Circuit`, whose `length` is a `@property` worked out from its segments, as a segment's `gradient` is from its heights
- [`application/loop.py`](../../src/hotlapper/application/loop.py): `replace`
