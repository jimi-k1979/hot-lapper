# Generators

A function containing `yield` is a *generator function*. Calling it runs none of its body. Instead it returns an iterator, and each `next()` runs the body up to the next `yield` and hands back that value.

```python
def glyph_rects(
    string: str, x: int, y: int, scale: int = 1, font: Font = Font.LARGE
) -> Iterator[Rect]:
    for index, char in enumerate(string):
        ...
                if bit == "#":
                    yield (left + column * scale, y + row * scale, scale, scale)
```

The caller just loops over it:

```python
for rect in glyph_rects(string, x, y, scale, font):
    canvas.fill(colour, rect)
```

## Why here

Turning text into lit pixels is font knowledge, so it belongs in the domain (ADR 0001). Drawing them belongs to the adapter. A generator splits the work cleanly: the domain produces rectangles one at a time, and the adapter fills each one as it arrives, without a list of every pixel being built first. The return type is `Iterator[Rect]` from `collections.abc`.

## Handing on another iterator: `yield from`

`yield from iterator` yields every item of another iterator in turn. `visible_segments` builds its iterator from `itertools` pieces (see [itertools](itertools.md)) and hands it on this way.

Generators also chain. `_spans` loops over `visible_segments`, works out each segment's sideways bend, and yields one span at a time, so the road is built strip by strip without a list of segments in between.

The cockpit is built the same way. `cockpit_shapes` uses `yield from` on one small generator per part, and the order of those lines is the order the parts are drawn in. `race_frame` collects them with `tuple(...)`, because a frame must be immutable and a generator can only be looped over once.

## In the code

- [`domain/font.py`](../../src/hotlapper/domain/font.py): `glyph_rects`
- [`domain/menus.py`](../../src/hotlapper/domain/menus.py): `_chequer` and `_picture`, yielding boxes
- [`adapters/pygame_display.py`](../../src/hotlapper/adapters/pygame_display.py): `_draw_shapes`
- [`domain/road.py`](../../src/hotlapper/domain/road.py): `visible_segments`, `_spans` and `_paintwork`
- [`domain/cockpit.py`](../../src/hotlapper/domain/cockpit.py): `cockpit_shapes` and the parts it yields from
- [`domain/overlay.py`](../../src/hotlapper/domain/overlay.py): `timing_strip_shapes`, and `overlay_shapes`, which yields nothing when there are no lights, warnings or pause menu to show
- [`domain/standing.py`](../../src/hotlapper/domain/standing.py): `standing_sprites` and `_standing`
- [`domain/hazard_view.py`](../../src/hotlapper/domain/hazard_view.py): `hazard_polygons` and `sparkles`, both fed by `_pieces`
- [`domain/skyline.py`](../../src/hotlapper/domain/skyline.py): `_block`, `_mound` and `_gable`, yielding skyline columns, and `_wooded`, which takes one of them and yields the same columns with treetops added
- [`domain/report.py`](../../src/hotlapper/domain/report.py): `_sentences`, which yields only the sentences that apply, gathered into a tuple by `mechanics_report`
- [`tests/autopilot.py`](../../tests/autopilot.py): `autopilot_laps`, an endless generator (see below)
- [`tests/autopilot.py`](../../tests/autopilot.py): `flying_lap`, calling `next` twice on one generator

## Generators that never end

`autopilot_laps` loops `while True`, yielding the race after every step. It never finishes, but that's fine: it only works out the next step when it's asked for one. The caller decides when to stop. `islice(laps, steps)` takes a fixed number of steps, and `next(race for race in laps if ...)` runs until the first race that matches.

`flying_lap` in `tests/autopilot.py` calls `next` twice on the *same* generator. The first call drives until the flying lap starts. The second picks up from exactly that point and drives on until the race is over. Nothing is driven twice.
