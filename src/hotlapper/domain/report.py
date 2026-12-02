from collections.abc import Iterator, Mapping, Sequence
from typing import Final

from hotlapper.domain.race import Race, RaceOutcome

CAUSES: Final[Mapping[RaceOutcome, str]] = {
    RaceOutcome.OUT_OF_FUEL: "SHE RAN DRY AND ROLLED TO A HALT.",
    RaceOutcome.BROKEN_DOWN: "THE ENGINE GAVE UP ON YOU.",
    RaceOutcome.WRECKED: "ONE HIT TOO MANY FOR THE CHASSIS.",
    RaceOutcome.STRANDED: "YOU SAT TOO LONG OFF THE ROAD.",
    RaceOutcome.RETIRED: "YOU CALLED IT A DAY.",
}
ENGINE_SENTENCES: Final = (
    "THE ENGINE IS SWEET AS A NUT.",
    "THE ENGINE IS STARTING TO TIRE.",
    "THE ENGINE IS ON ITS LAST LEGS.",
    "THE ENGINE IS FIT FOR SCRAP.",
)
TYRES_SENTENCES: Final = (
    "THE TYRES ARE AS GOOD AS NEW.",
    "THE TYRES HAVE PLENTY LEFT IN THEM.",
    "THE TYRES ARE WEARING THIN.",
    "THE TYRES ARE BALD.",
)
BODY_SENTENCES: Final = (
    "THE BODYWORK IS WITHOUT A MARK.",
    "THE BODYWORK HAS A FEW DENTS.",
    "THE BODYWORK IS BADLY BENT.",
    "THE BODYWORK IS HANGING OFF.",
)
PUNCTURE: Final = "ONE TYRE IS PUNCTURED."
HOLED_TANK: Final = "THE FUEL TANK IS HOLED."


def mechanics_report(race: Race, outcome: RaceOutcome) -> tuple[str, ...]:
    return tuple(_sentences(race, outcome))


def _sentences(race: Race, outcome: RaceOutcome) -> Iterator[str]:
    if outcome in CAUSES:
        yield CAUSES[outcome]
    yield _band(ENGINE_SENTENCES, race.engine_wear)
    yield _band(TYRES_SENTENCES, race.tyre_wear)
    yield _band(BODY_SENTENCES, race.body_damage)
    if race.punctured:
        yield PUNCTURE
    if race.holed_tank:
        yield HOLED_TANK


def _band(sentences: Sequence[str], harm: float) -> str:
    return sentences[min(int(harm * len(sentences)), len(sentences) - 1)]
