# `frozenset` and hashable dataclasses

A `frozenset` is a `set` that can't change after it's made. It has the same set operations (`in`, `-`, `|`, `&`), but no `add` or `remove`.

The race uses one to remember which hazards the car is touching:

```python
@dataclass(frozen=True, slots=True)
class Race:
    ...
    touching: frozenset[Hazard] = frozenset()
```

## Why not a `set`?

`Race` is a frozen dataclass: every step builds a new `Race` with `replace` instead of changing the old one. A plain `set` field would break that promise, because anyone holding the old `Race` could still call `race.touching.add(...)` and change it. A `frozenset` can't be changed, so the old race stays as it was.

The default is safe for the same reason. A mutable default such as `= set()` would be one object shared by every `Race`, which `dataclass` refuses. An empty `frozenset()` can be shared, because nobody can change it.

## Why can a `Hazard` go in a set?

Set members must be *hashable*: they need a `__hash__` that never changes. `@dataclass(frozen=True)` writes `__hash__` (and `__eq__`) from the fields, so two hazards with the same kind, place and size are equal and hash the same. An unfrozen dataclass gets `__eq__` but no `__hash__`, so putting one in a set raises `TypeError`.

## Set difference finds what's new

"Once per pass" means a hazard hits as the car first touches it, not on every step it stays over it. Set difference says exactly that:

```python
touching = _touching(race, circuit)
for hazard in touching - race.touching:
    ...
```

`touching - race.touching` is the hazards touched now that weren't touched a step ago. A hazard the car is still over isn't in it, and one the car has left and comes back to is in it again.

See `_hit_hazards` in `src/hotlapper/domain/race.py`.
