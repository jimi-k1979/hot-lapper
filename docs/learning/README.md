# Learning notes

Short explainers for the Python features Hot Lapper uses. Each one is written in the pull request that first uses the feature, and links to the code that uses it.

## Explainers

- [Protocols](protocols.md): the ports the core talks through
- [Frozen, slotted dataclasses](dataclasses.md): immutable value types such as `Controls` and `Frame`
- [`match` statements](match.md): branching on screens, frames and keys
- [`type` aliases](type-aliases.md): naming `Seconds`, `Frame` and `Screen`
- [Constructor injection](constructor-injection.md): wiring the game in one composition root
- [Context managers](context-managers.md): the pygame display's lifecycle, `Self`, and `@contextmanager` for the atomic write of the lap records
- [Enums](enums.md): commands, palette colours and the words in circuit files
- [`Final`](final.md): constants mypy won't let you reassign
- [Generic functions](generics.md): one typed `choice` for every enum a circuit file uses
- [Exception chaining](exception-chaining.md): `raise ... from`, and naming the circuit file in a `CircuitDataError`
- [Hypothesis](hypothesis.md): property tests for segment lookup round the loop
- [Generators](generators.md): the font yielding pixel rectangles, and the road's segments and paintwork
- [`itertools`](itertools.md): visible segments wrapping round the loop, and skyline runs
- [Logging](logging.md): warning about a bad lap-records file without stopping the game
- [`frozenset` and hashable dataclasses](frozenset.md): remembering which hazards the car is touching, and hitting each once per pass
- [Threads and callbacks](threads-and-callbacks.md): the sound callback on SDL's audio thread, handing cues over with a `deque`, and writing raw samples with `array`
