from dataclasses import dataclass
from enum import StrEnum, auto
from itertools import pairwise
from typing import Final

from hotlapper.domain.palette import Colour

type Revs = float
type NewtonMetres = float
type Newtons = float


class Transmission(StrEnum):
    AUTOMATIC = auto()
    MANUAL = auto()


@dataclass(frozen=True, slots=True)
class ShiftPoints:
    up: Revs
    down: Revs


@dataclass(frozen=True, slots=True)
class SteeringRates:
    slow: float
    fast: float


@dataclass(frozen=True, slots=True)
class FreeRevRates:
    rise: float
    fall: float


@dataclass(frozen=True, slots=True)
class CarSpec:
    name: str
    colour: Colour
    trim: Colour
    description: str
    target_lap_seconds: float
    target_tyre_life_km: float
    redline: Revs
    torque_curve: tuple[tuple[Revs, NewtonMetres], ...]
    drag: float
    engine_braking: Newtons
    braking: float
    grip: float
    steering_rates: SteeringRates
    ratios: tuple[float, ...]
    final_drive: float
    free_revs: FreeRevRates
    launch_time: float
    heat_wear_factor: float
    tyre_wear_per_km: float
    debris_body_damage: float
    fuel_burn: float
    shift_points: ShiftPoints | None = None

    @property
    def transmission(self) -> Transmission:
        return Transmission.AUTOMATIC if self.shift_points else Transmission.MANUAL

    @property
    def max_revs(self) -> Revs:
        revs, _ = self.torque_curve[-1]
        return revs

    @property
    def highest_held_revs(self) -> Revs:
        automatic = self.transmission is Transmission.AUTOMATIC
        return self.redline if automatic else self.max_revs

    def torque_at(self, revs: Revs) -> NewtonMetres:
        for (low, low_torque), (high, high_torque) in pairwise(self.torque_curve):
            if revs < high:
                along = (revs - low) / (high - low)
                return low_torque + (high_torque - low_torque) * along
        return 0

    def gearing(self, gear: int) -> float:
        return self.ratios[gear - 1] * self.final_drive


CAR_ROSTER: Final = (
    CarSpec(
        name="STALWART",
        colour=Colour.TEAL,
        trim=Colour.LIGHT_GREY,
        description="TOUGH AND SIMPLE: IT CHANGES GEAR ITSELF",
        target_lap_seconds=95,
        target_tyre_life_km=120,
        redline=8000,
        torque_curve=((0, 130), (3000, 180), (6000, 185), (8000, 145), (9000, 0)),
        drag=0.25,
        engine_braking=900,
        braking=20,
        grip=2.9,
        steering_rates=SteeringRates(slow=2.5, fast=6),
        ratios=(2.8, 1.8, 1.3, 1.0),
        final_drive=3.1,
        free_revs=FreeRevRates(rise=5000, fall=4000),
        launch_time=1.2,
        heat_wear_factor=100,
        tyre_wear_per_km=0.0058,
        debris_body_damage=0.17,
        fuel_burn=0.0024,
        shift_points=ShiftPoints(up=7000, down=3500),
    ),
    CarSpec(
        name="MERIDIAN",
        colour=Colour.RED,
        trim=Colour.AMBER,
        description="QUICK AND FORGIVING IN EQUAL MEASURE",
        target_lap_seconds=77,
        target_tyre_life_km=80,
        redline=10000,
        torque_curve=((0, 125), (4000, 190), (8000, 200), (10000, 165), (11000, 0)),
        drag=0.3,
        engine_braking=1200,
        braking=25,
        grip=4.4,
        steering_rates=SteeringRates(slow=3, fast=7),
        ratios=(2.8, 2.0, 1.5, 1.2, 1.0),
        final_drive=4.0,
        free_revs=FreeRevRates(rise=8000, fall=6000),
        launch_time=1.0,
        heat_wear_factor=232,
        tyre_wear_per_km=0.0074,
        debris_body_damage=0.25,
        fuel_burn=0.0021,
    ),
    CarSpec(
        name="KESTREL",
        colour=Colour.BLUE,
        trim=Colour.SKY,
        description="BLISTERING PACE FOR A PERFECT DRIVER",
        target_lap_seconds=70,
        target_tyre_life_km=50,
        redline=11500,
        torque_curve=((0, 135), (5000, 215), (9500, 240), (11500, 205), (12500, 0)),
        drag=0.4,
        engine_braking=1500,
        braking=30,
        grip=4.9,
        steering_rates=SteeringRates(slow=3.5, fast=8),
        ratios=(2.8, 2.1, 1.65, 1.35, 1.15, 1.0),
        final_drive=4.5,
        free_revs=FreeRevRates(rise=11000, fall=8000),
        launch_time=0.8,
        heat_wear_factor=570,
        tyre_wear_per_km=0.0108,
        debris_body_damage=0.34,
        fuel_burn=0.0023,
    ),
)


def pace(car: CarSpec) -> float:
    fastest = min(other.target_lap_seconds for other in CAR_ROSTER)
    return fastest / car.target_lap_seconds


def durability(car: CarSpec) -> float:
    longest = max(other.target_tyre_life_km for other in CAR_ROSTER)
    return car.target_tyre_life_km / longest
