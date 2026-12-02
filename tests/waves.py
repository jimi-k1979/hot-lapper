from itertools import pairwise


def rising_edges(samples: list[float]) -> int:
    return sum(1 for a, b in pairwise(samples) if a < 0 <= b)
