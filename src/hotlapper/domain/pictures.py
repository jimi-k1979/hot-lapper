from collections.abc import Mapping
from enum import Enum, auto
from typing import Final

from hotlapper.domain.palette import Colour

type Pixels = tuple[tuple[Colour | None, ...], ...]


class Picture(Enum):
    TREE = auto()
    BUSH = auto()
    MARQUEE = auto()
    GRANDSTAND = auto()
    MARKER_POST = auto()
    ARROW_LEFT = auto()
    ARROW_RIGHT = auto()
    ROCK = auto()
    SPARKLE = auto()


_COLOURS: Final = {
    ".": None,
    "K": Colour.BLACK,
    "W": Colour.WHITE,
    "N": Colour.NAVY,
    "D": Colour.DARK_GREEN,
    "F": Colour.FOREST,
    "L": Colour.LIGHT_GREY,
    "M": Colour.MID_GREY,
    "R": Colour.RED,
    "A": Colour.AMBER,
    "B": Colour.BROWN,
    "T": Colour.TEAL,
}


def _pixels(art: str) -> Pixels:
    return tuple(tuple(_COLOURS[pixel] for pixel in row) for row in art.split())


_ARROW_RIGHT: Final = _pixels("""
    AAAAAAAAAAAAAAAA
    AAKKKAAAAKKKAAAA
    AAAKKKAAAAKKKAAA
    AAAAKKKAAAAKKKAA
    AAAAAKKKAAAAKKKA
    AAAAKKKAAAAKKKAA
    AAAKKKAAAAKKKAAA
    AAKKKAAAAKKKAAAA
    AAAAAAAAAAAAAAAA
    ..KK........KK..
    ..KK........KK..
    ..KK........KK..
""")

PICTURES: Final[Mapping[Picture, Pixels]] = {
    Picture.TREE: _pixels("""
        .....FF.....
        ...FFFFFF...
        ..FFDDFFFF..
        ..FDDDDFFFF.
        .FFDDDFFFFF.
        .FFFDFFFFFFF
        FFFFFFFFDDFF
        FFDDFFFDDDFF
        FDDDDFFFDFFF
        FFDDFFFFFFFF
        FFFFFFDDFFF.
        .FFFFDDDDFF.
        .FFFFFDDFFF.
        ..FFFFFFFF..
        ....FBBF....
        .....BB.....
        .....BB.....
        .....BB.....
        .....BB.....
        ....BBBB....
    """),
    Picture.BUSH: _pixels("""
        ....FFFF....FF..
        ..FFFDDFFFFFFFF.
        .FFFDDDDFFFDDFFF
        .FFFFDDFFFDDDDFF
        FFDDFFFFFFFDDFFF
        FDDDDFFFFFFFFFFF
        FFDDFFFFDDFFFFF.
        .FFFFFFFFFFFFF..
    """),
    Picture.MARQUEE: _pixels("""
        ....WW......WW......WW....
        ...WWWL....WWWL....WWWL...
        .WWWWWLLWWWWWWLLWWWWWWLLW.
        WWWWWWLLLWWWWWLLLWWWWWLLLW
        RRRRRRRRRRRRRRRRRRRRRRRRRR
        .LWWWWWWLWWWWWWWLWWWWWWWL.
        .LWNNNNWLWKKKKKWLWNNNNNWL.
        .LWNNNNWLWKKKKKWLWNNNNNWL.
        .LWWWWWWLWKKKKKWLWWWWWWWL.
        .LWWWWWWLWKKKKKWLWWWWWWWL.
    """),
    Picture.GRANDSTAND: _pixels("""
        ........................TTTT
        ............TTTTTTTTTTTTTTTT
        TTTTTTTTTTTTTTTTTTTTTTTTTTTT
        TTTTTTTTTTTTNNNNNNNNNNNNNNNN
        .KNNNNNNNNNNNNNNNNNNNNNNNNK.
        .KNWNRNNWNANNWNRNNWNANNWRNK.
        .KLLLLLLLLLLLLLLLLLLLLLLLLK.
        .KRNWNANNWNRNNWNANNWNRNNWNK.
        .KLLLLLLLLLLLLLLLLLLLLLLLLK.
        .KNANWNRNNWNANNWNRNNWNANNWK.
        .KLLLLLLLLLLLLLLLLLLLLLLLLK.
        .KMMMMMMMMMMMMMMMMMMMMMMMMK.
    """),
    Picture.MARKER_POST: _pixels("""
        AAAA
        AAAA
        KKKK
        AAAA
        AAAA
        .LL.
        .LL.
        .LL.
        .LL.
        .LL.
        .LL.
        .LL.
    """),
    Picture.ARROW_LEFT: tuple(row[::-1] for row in _ARROW_RIGHT),
    Picture.ARROW_RIGHT: _ARROW_RIGHT,
    Picture.ROCK: _pixels("""
        ..LLBB..
        .LLBBBB.
        BBBBBBBB
        BBBBBBKB
        .KKKKKK.
    """),
    Picture.SPARKLE: _pixels("""
        ..W..
        ..W..
        WWWWW
        ..W..
        ..W..
    """),
}
