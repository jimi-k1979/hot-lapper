import pytest

from hotlapper.domain.canvas import CANVAS_WIDTH
from hotlapper.domain.font import ADVANCES, FONTS, Font
from hotlapper.domain.race import Race, RaceOutcome
from hotlapper.domain.report import mechanics_report

NEW_CAR = Race(distance=0)
WORN = Race(distance=0, engine_wear=0.3, tyre_wear=0.6, body_damage=0.9)


def test_a_finished_race_reports_engine_tyres_and_body_in_that_order() -> None:
    report = mechanics_report(NEW_CAR, RaceOutcome.FINISHED)

    assert report == (
        "THE ENGINE IS SWEET AS A NUT.",
        "THE TYRES ARE AS GOOD AS NEW.",
        "THE BODYWORK IS WITHOUT A MARK.",
    )


@pytest.mark.parametrize(
    ("harm", "band"),
    [(0, 0), (0.24, 0), (0.25, 1), (0.49, 1), (0.5, 2), (0.74, 2), (0.75, 3), (1, 3)],
)
def test_each_part_is_described_in_one_of_four_bands(harm: float, band: int) -> None:
    reports = [
        mechanics_report(
            Race(distance=0, engine_wear=level, tyre_wear=level, body_damage=level),
            RaceOutcome.FINISHED,
        )
        for level in (0, 0.25, 0.5, 0.75)
    ]
    race = Race(distance=0, engine_wear=harm, tyre_wear=harm, body_damage=harm)

    assert mechanics_report(race, RaceOutcome.FINISHED) == reports[band]
    assert len({report[0] for report in reports}) == 4


@pytest.mark.parametrize(
    ("outcome", "cause"),
    [
        (RaceOutcome.OUT_OF_FUEL, "SHE RAN DRY AND ROLLED TO A HALT."),
        (RaceOutcome.BROKEN_DOWN, "THE ENGINE GAVE UP ON YOU."),
        (RaceOutcome.WRECKED, "ONE HIT TOO MANY FOR THE CHASSIS."),
        (RaceOutcome.STRANDED, "YOU SAT TOO LONG OFF THE ROAD."),
        (RaceOutcome.RETIRED, "YOU CALLED IT A DAY."),
    ],
)
def test_a_race_that_ended_early_starts_with_its_cause(
    outcome: RaceOutcome, cause: str
) -> None:
    report = mechanics_report(WORN, outcome)

    assert report[0] == cause
    assert report[1:] == mechanics_report(WORN, RaceOutcome.FINISHED)


def test_each_open_fault_gets_a_sentence_at_the_end() -> None:
    faulty = Race(distance=0, punctured_for=3, holed_tank=True)
    report = mechanics_report(faulty, RaceOutcome.FINISHED)

    assert report[:3] == mechanics_report(NEW_CAR, RaceOutcome.FINISHED)
    assert report[3:] == ("ONE TYRE IS PUNCTURED.", "THE FUEL TANK IS HOLED.")


def test_the_fuel_left_is_not_mentioned() -> None:
    nearly_dry = Race(distance=0, fuel=0.01)

    assert mechanics_report(nearly_dry, RaceOutcome.FINISHED) == mechanics_report(
        NEW_CAR, RaceOutcome.FINISHED
    )


def test_every_sentence_fits_across_the_screen_in_the_large_font() -> None:
    faulty = Race(distance=0, punctured_for=3, holed_tank=True)
    sentences = {
        sentence
        for outcome in RaceOutcome
        for level in (0, 0.25, 0.5, 0.75)
        for race in (
            faulty,
            Race(distance=0, engine_wear=level, tyre_wear=level, body_damage=level),
        )
        for sentence in mechanics_report(race, outcome)
    }

    assert all(
        len(sentence) * ADVANCES[Font.LARGE] <= CANVAS_WIDTH for sentence in sentences
    )
    assert set("".join(sentences)) <= FONTS[Font.LARGE].keys()
