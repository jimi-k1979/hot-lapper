from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, auto
from typing import Final

PATCH_TIME: Final = 6.0
REFUEL_TIME: Final = 10.0
TYRE_TIME: Final = 4.0
BODY_REPAIR_TIME: Final = 20.0


class Job(Enum):
    PATCH = auto()
    REFUEL = auto()
    TYRES = auto()
    BODY = auto()


@dataclass(frozen=True, slots=True)
class PitStop:
    arriving_fuel: float
    patch_tank: bool = False
    change_tyres: bool = False
    arriving_body_damage: float = 0
    elapsed: float = 0

    @property
    def jobs(self) -> Mapping[Job, float]:
        return {
            Job.PATCH: PATCH_TIME if self.patch_tank else 0,
            Job.REFUEL: (1 - self.arriving_fuel) * REFUEL_TIME,
            Job.TYRES: TYRE_TIME if self.change_tyres else 0,
            Job.BODY: self.arriving_body_damage * BODY_REPAIR_TIME,
        }

    @property
    def done(self) -> bool:
        return self.elapsed >= sum(self.jobs.values())

    @property
    def fuel(self) -> float:
        return self.arriving_fuel + (1 - self.arriving_fuel) * self.progress(Job.REFUEL)

    @property
    def body_damage(self) -> float:
        return self.arriving_body_damage * (1 - self.progress(Job.BODY))

    @property
    def tank_patched(self) -> bool:
        return self.patch_tank and self.progress(Job.PATCH) == 1

    @property
    def tyres_changed(self) -> bool:
        return self.change_tyres and self.progress(Job.TYRES) == 1

    def progress(self, *jobs: Job) -> float:
        start = worked = needed = 0.0
        for job, time in self.jobs.items():
            if job in jobs:
                worked += max(0.0, min(self.elapsed - start, time))
                needed += time
            start += time
        return worked / needed if needed else 1
