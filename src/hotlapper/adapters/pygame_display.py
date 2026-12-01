from collections.abc import Iterable, Mapping
from types import TracebackType
from typing import Final, Self, assert_never

import pygame

from hotlapper.domain.canvas import CANVAS_HEIGHT, CANVAS_WIDTH
from hotlapper.domain.font import glyph_rects
from hotlapper.domain.frame import (
    Box,
    Circle,
    Frame,
    Line,
    MenuFrame,
    Polygon,
    RaceFrame,
    Shape,
    Sprite,
    Text,
)
from hotlapper.domain.palette import Colour
from hotlapper.domain.pictures import PICTURES, Pixels

type RGB = tuple[int, int, int]

EARTHY: Final[Mapping[Colour, RGB]] = {
    Colour.BLACK: (20, 18, 28),
    Colour.WHITE: (236, 236, 224),
    Colour.SKY: (110, 170, 226),
    Colour.PALE_SKY: (196, 220, 236),
    Colour.NAVY: (48, 62, 100),
    Colour.LIGHT_GREEN: (100, 168, 64),
    Colour.DARK_GREEN: (70, 132, 48),
    Colour.FOREST: (36, 90, 50),
    Colour.LIGHT_GREY: (170, 170, 176),
    Colour.MID_GREY: (120, 118, 124),
    Colour.DARK_GREY: (98, 96, 104),
    Colour.RED: (206, 48, 40),
    Colour.AMBER: (238, 180, 44),
    Colour.BROWN: (120, 78, 46),
    Colour.TEAL: (40, 160, 150),
    Colour.BLUE: (40, 110, 200),
}

FRAMES_PER_SECOND: Final = 60
WINDOW_MARGIN: Final = 64
BORDER: Final[RGB] = (0, 0, 0)
TRANSPARENT: Final = len(Colour)


def whole_scale(width: int, height: int) -> int:
    return max(1, min(width // CANVAS_WIDTH, height // CANVAS_HEIGHT))


def _indexed_surface(width: int, height: int) -> pygame.Surface:
    surface = pygame.Surface((width, height), depth=8)
    surface.set_palette([EARTHY[colour] for colour in Colour])
    return surface


def _picture_surface(pixels: Pixels) -> pygame.Surface:
    surface = _indexed_surface(len(pixels[0]), len(pixels))
    surface.set_colorkey(TRANSPARENT)
    for y, row in enumerate(pixels):
        for x, colour in enumerate(row):
            surface.set_at((x, y), TRANSPARENT if colour is None else colour)
    return surface


class PygameDisplay:
    def __init__(self) -> None:
        self._fullscreen = False
        self._pacer = pygame.time.Clock()
        self._canvas = _indexed_surface(CANVAS_WIDTH, CANVAS_HEIGHT)
        self._pictures = {
            picture: _picture_surface(pixels) for picture, pixels in PICTURES.items()
        }

    def __enter__(self) -> Self:
        pygame.display.init()
        pygame.display.set_caption("Hot Lapper")
        self._window = self._open_window()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        pygame.display.quit()

    def toggle_fullscreen(self) -> None:
        self._fullscreen = not self._fullscreen
        self._window = self._open_window()

    def present(self, frame: Frame) -> None:
        match frame:
            case MenuFrame(
                background=background, texts=texts, boxes=boxes, lines=lines
            ):
                self._canvas.fill(background)
                self._draw_shapes(boxes)
                self._draw_shapes(lines)
                self._draw_shapes(texts)
            case RaceFrame(
                boxes=boxes,
                polygons=polygons,
                sprites=sprites,
                cockpit=cockpit,
                timing_strip=timing_strip,
                overlay=overlay,
            ):
                self._draw_shapes(boxes)
                self._draw_shapes(polygons)
                for sprite in sprites:
                    self._draw_sprite(sprite)
                self._draw_shapes(cockpit)
                self._draw_shapes(timing_strip)
                self._draw_shapes(overlay)
            case _:
                assert_never(frame)
        self._show_canvas()
        self._pacer.tick(FRAMES_PER_SECOND)

    def _draw_shapes(self, shapes: Iterable[Shape]) -> None:
        canvas = self._canvas
        for shape in shapes:
            match shape:
                case Box(x=x, y=y, width=width, height=height, colour=colour):
                    canvas.fill(colour, (x, y, width, height))
                case Line(start=start, end=end, colour=colour, thickness=thickness):
                    pygame.draw.line(canvas, colour, start, end, thickness)
                case Polygon(points=points, colour=colour):
                    pygame.draw.polygon(canvas, colour, points)
                case Circle(
                    centre=centre, radius=radius, colour=colour, thickness=thickness
                ):
                    pygame.draw.circle(canvas, colour, centre, radius, thickness)
                case Text(
                    x=x, y=y, string=string, colour=colour, scale=scale, font=font
                ):
                    for rect in glyph_rects(string, x, y, scale, font):
                        canvas.fill(colour, rect)
                case _:
                    assert_never(shape)

    def _draw_sprite(self, sprite: Sprite) -> None:
        picture = self._pictures[sprite.picture]
        scaled = pygame.transform.scale(picture, (sprite.width, sprite.height))
        self._canvas.set_clip((0, 0, CANVAS_WIDTH, sprite.hidden_below))
        self._canvas.blit(scaled, (sprite.x, sprite.y))
        self._canvas.set_clip(None)

    def _open_window(self) -> pygame.Surface:
        if self._fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        desktop_width, desktop_height = pygame.display.get_desktop_sizes()[0]
        scale = whole_scale(
            desktop_width - WINDOW_MARGIN, desktop_height - WINDOW_MARGIN
        )
        return pygame.display.set_mode((CANVAS_WIDTH * scale, CANVAS_HEIGHT * scale))

    def _show_canvas(self) -> None:
        scale = whole_scale(*self._window.get_size())
        scaled = pygame.transform.scale_by(self._canvas, scale)
        self._window.fill(BORDER)
        self._window.blit(
            scaled, scaled.get_rect(center=self._window.get_rect().center)
        )
        pygame.display.flip()
