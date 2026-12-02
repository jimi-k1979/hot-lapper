from dataclasses import replace

import pygame

from hotlapper.adapters.circuit_loader import load_circuits
from hotlapper.adapters.pygame_display import PygameDisplay
from hotlapper.adapters.pygame_keyboard import PygameKeyboard
from hotlapper.adapters.pygame_sound import SilentSound, open_sound
from hotlapper.domain.car import CAR_ROSTER
from hotlapper.domain.controls import Command, Controls
from hotlapper.domain.frame import Sprite
from hotlapper.domain.menus import (
    TitleItem,
    car_select_frame,
    circuit_select_frame,
    results_frame,
    title_frame,
)
from hotlapper.domain.overlay import PauseItem
from hotlapper.domain.pictures import Picture
from hotlapper.domain.race import RaceOutcome, start_race
from hotlapper.domain.race_view import race_frame
from hotlapper.domain.sound import SoundCue, SoundEvent


def test_the_display_opens_draws_the_menus_and_closes() -> None:
    with PygameDisplay() as display:
        display.present(title_frame(TitleItem.START, None))
        display.toggle_fullscreen()
        display.present(circuit_select_frame(load_circuits(), 0, {}, laps=3))
        display.toggle_fullscreen()
        display.present(car_select_frame(0))
        [circuit, *_] = load_circuits()
        for car in CAR_ROSTER:
            race = start_race(circuit, 3)
            display.present(race_frame(circuit, car, race))
            display.present(race_frame(circuit, car, race, PauseItem.RESUME))
        display.present(results_frame(RaceOutcome.RETIRED, 2, 77_408, 77_408, True, ()))
        assert pygame.display.get_init()

    assert not pygame.display.get_init()


def test_the_display_draws_every_picture() -> None:
    sprites = tuple(
        Sprite(picture, x=10, y=10, width=30, height=20, hidden_below=20)
        for picture in Picture
    )
    with PygameDisplay() as display:
        [circuit, *_] = load_circuits()
        frame = race_frame(circuit, CAR_ROSTER[0], start_race(circuit, 3))
        display.present(replace(frame, sprites=sprites))


def test_the_display_draws_the_off_road_overlays() -> None:
    with PygameDisplay() as display:
        [circuit, *_] = load_circuits()
        off = replace(start_race(circuit, 3), stranded_timer=0.1)
        stranded = replace(off, outcome=RaceOutcome.STRANDED)
        for race in (off, stranded):
            display.present(race_frame(circuit, CAR_ROSTER[0], race))


def test_the_keyboard_turns_pygame_events_into_controls() -> None:
    with PygameDisplay():
        keyboard = PygameKeyboard()
        for key in [
            pygame.K_UP,
            pygame.K_DOWN,
            pygame.K_LEFT,
            pygame.K_RIGHT,
            pygame.K_RETURN,
            pygame.K_ESCAPE,
            pygame.K_F11,
            pygame.K_j,
            pygame.K_l,
            pygame.K_z,
        ]:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        pygame.event.post(pygame.event.Event(pygame.QUIT))

        assert keyboard.poll() == Controls(
            commands=(
                Command.UP,
                Command.DOWN,
                Command.LEFT,
                Command.RIGHT,
                Command.CONFIRM,
                Command.BACK,
                Command.FULLSCREEN,
                Command.GEAR_DOWN,
                Command.GEAR_UP,
                Command.QUIT,
            )
        )
        assert keyboard.poll() == Controls()


def test_sound_falls_back_to_silence_when_the_device_will_not_open() -> None:
    with open_sound() as sound:
        assert isinstance(sound, SilentSound)
        assert pygame.mixer.get_init()
        sound.update(SoundCue(revs=0.5, events=(SoundEvent.MENU_CONFIRM,)))

    assert not pygame.mixer.get_init()
