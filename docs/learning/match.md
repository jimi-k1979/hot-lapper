# `match` statements

`match` compares one value against a series of *patterns* and runs the first `case` that fits. It is more than a `switch`: patterns can check a value's type and pull out its parts in the same step.

```python
match frame:
    case MenuFrame(background=background, texts=texts):
        self._canvas.fill(background)
```

The kinds of pattern used so far:

- **Class patterns**, `MenuFrame(background=background)`: does the value pass `isinstance(frame, MenuFrame)`? If so, bind its `background` attribute to a local name. `CarSelect()` with no arguments only checks the type, and `Title(reset=None)` checks an attribute's value too.
- **Value patterns**, `case pygame.K_ESCAPE:`: a dotted name is compared with `==`. A bare name such as `case escape:` would instead *capture* anything into a new variable, which is why constants must be dotted.
- **Wildcard**, `case _:`: matches anything. After every member of a union has been matched, `case _: assert_never(frame)` asks mypy to prove that the wildcard can never be reached.
- **Nested patterns**, `Circle(centre=(x, y), radius=radius)`: a pattern inside another. This one, from a test, matches a circle and unpacks its centre in the same step.
- **Keyword captures**, `Corner(turn=turn, radius=radius)`: pull several attributes out at once.
- **Guards**, `case HazardKind.GLASS if not race.punctured:`: the case matches only if the pattern fits *and* the condition is true.
- **Enum members**, `case _SectionKind.STRAIGHT:`: a dotted value pattern. mypy knows when every member has been covered, just as it does for a union.
- **Or-patterns**, `case Command.UP | Command.DOWN:`: the case matches if any of the alternatives does.
- **Sequence patterns**, `match command, title.item:` then `case Command.CONFIRM, TitleItem.QUIT:`: matching a tuple lets one `case` depend on two values at once. Each position takes its own pattern, so `case (Command.BACK, _):` ignores the second.
- **`as` patterns**, `case Racing(pause=PauseItem() as item):`: the race is paused only if `pause` holds a `PauseItem` rather than `None`. `PauseItem()` checks that, and `as item` binds the value, so mypy knows `item` can't be `None`.
- **Capture patterns**, `case outcome:`: a bare name matches whatever is left and binds it. In `_race_on` it comes after `case None:`, so mypy knows the captured `outcome` is a real `RaceOutcome`.
- **Mapping patterns**, `case {"version": 1, "records": dict() as records}`: the value must be a mapping with both keys, and each key's value must fit its own pattern. Extra keys are ignored. `dict()` is a class pattern, so `records` must be a dictionary. The `1` is a **literal pattern**, compared with `==`.
- **Built-in types**, `best_lap=int() as best_lap`: matches any `int` and binds it. `bool` is a subclass of `int`, so `int()` would match `True` as well. JSON can contain `true`, so `_parse` checks each time with `type(time) is int`, which is only true for a real `int`. A `LapTime | None` matched this way becomes a plain `LapTime`, as with `PauseItem()` above.

## Why here

The screen flow and the renderer both branch on *which kind* of screen or frame they have. `Screen` has a member per screen, and `Frame` is a union that will grow. When a new member is added, mypy reports each `match` that no longer covers it. In `_on` and `frame_for`, an unhandled case would fall off the end without returning a value, which is an error. `present` returns nothing, so it ends with `assert_never` instead. Either way, it is hard to forget a branch. The keyboard adapter uses `match` to turn key codes into commands. In the Title menu, matching the command and the highlighted item together reads like a table of what each key does on each item.

## In the code

- [`application/screens.py`](../../src/hotlapper/application/screens.py): `_on`, `frame_for`, `_race_on`, `_pause_menu` and `_update_records`
- [`adapters/lap_record_store.py`](../../src/hotlapper/adapters/lap_record_store.py): `_parse`, checking the shape of the JSON
- [`adapters/pygame_display.py`](../../src/hotlapper/adapters/pygame_display.py): `present`, and `_draw_shapes` over the `Shape` union
- [`adapters/pygame_keyboard.py`](../../src/hotlapper/adapters/pygame_keyboard.py): key codes and event types
- [`domain/circuit.py`](../../src/hotlapper/domain/circuit.py): `_curvature` and `_corner_arrows` over the `Section` union
- [`domain/race.py`](../../src/hotlapper/domain/race.py): `_hit_hazards`, with a guard
- [`tests/test_cockpit.py`](../../tests/test_cockpit.py): `extent`, for nested patterns
- [`adapters/circuit_loader.py`](../../src/hotlapper/adapters/circuit_loader.py): `_section` over the section kinds
