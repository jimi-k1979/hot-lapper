from dataclasses import dataclass
from enum import StrEnum, auto
from typing import Final

from hotlapper.domain.palette import Colour


class Transmission(StrEnum):
    AUTOMATIC = auto()
    MANUAL = auto()


@dataclass(frozen=True, slots=True)
class Car:
    name: str
    transmission: Transmission
    colour: Colour
    trim: Colour
    description: str
    target_lap_seconds: float
    target_tyre_life_km: float
    redline: float
    max_revs: float


CAR_ROSTER: Final = (
    Car(
        name="STALWART",
        transmission=Transmission.AUTOMATIC,
        colour=Colour.TEAL,
        trim=Colour.LIGHT_GREY,
        description="TOUGH AND SIMPLE: IT CHANGES GEAR ITSELF",
        target_lap_seconds=95,
        target_tyre_life_km=120,
        redline=8000,
        max_revs=9000,
    ),
    Car(
        name="MERIDIAN",
        transmission=Transmission.MANUAL,
        colour=Colour.RED,
        trim=Colour.AMBER,
        description="QUICK AND FORGIVING IN EQUAL MEASURE",
        target_lap_seconds=77,
        target_tyre_life_km=80,
        redline=10000,
        max_revs=11000,
    ),
    Car(
        name="KESTREL",
        transmission=Transmission.MANUAL,
        colour=Colour.BLUE,
        trim=Colour.SKY,
        description="BLISTERING PACE FOR A PERFECT DRIVER",
        target_lap_seconds=70,
        target_tyre_life_km=50,
        redline=11500,
        max_revs=12500,
    ),
)


def pace(car: Car) -> float:
    fastest = min(other.target_lap_seconds for other in CAR_ROSTER)
    return fastest / car.target_lap_seconds


def durability(car: Car) -> float:
    longest = max(other.target_tyre_life_km for other in CAR_ROSTER)
    return car.target_tyre_life_km / longest
