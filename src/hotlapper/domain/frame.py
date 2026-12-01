from dataclasses import dataclass

from hotlapper.domain.font import Font
from hotlapper.domain.palette import Colour
from hotlapper.domain.pictures import Picture

type Pixel = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Text:
    x: int
    y: int
    string: str
    colour: Colour
    scale: int = 1
    font: Font = Font.LARGE


@dataclass(frozen=True, slots=True)
class Box:
    x: int
    y: int
    width: int
    height: int
    colour: Colour


@dataclass(frozen=True, slots=True)
class Line:
    start: Pixel
    end: Pixel
    colour: Colour
    thickness: int = 1


@dataclass(frozen=True, slots=True)
class MenuFrame:
    background: Colour
    texts: tuple[Text, ...]
    boxes: tuple[Box, ...] = ()
    lines: tuple[Line, ...] = ()


@dataclass(frozen=True, slots=True)
class Polygon:
    points: tuple[Pixel, ...]
    colour: Colour


@dataclass(frozen=True, slots=True)
class Circle:
    centre: Pixel
    radius: int
    colour: Colour
    thickness: int = 0


type Shape = Box | Line | Text | Polygon | Circle


@dataclass(frozen=True, slots=True)
class Sprite:
    picture: Picture
    x: int
    y: int
    width: int
    height: int
    hidden_below: int


@dataclass(frozen=True, slots=True)
class Dashboard:
    mph: float
    revs: float
    redline: float
    max_revs: float
    gear: str
    steering: int
    heat: float | None
    fuel: float
    engine_wear: float
    tyre_wear: float
    body_damage: float


@dataclass(frozen=True, slots=True)
class RaceFrame:
    boxes: tuple[Box, ...]
    polygons: tuple[Polygon, ...]
    sprites: tuple[Sprite, ...]
    dashboard: Dashboard
    cockpit: tuple[Shape, ...]
    timing_strip: tuple[Shape, ...]
    overlay: tuple[Shape, ...]


type Frame = MenuFrame | RaceFrame
