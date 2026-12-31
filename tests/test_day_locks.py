from datetime import datetime

import pytest

from crossword.days import IST, DayLocked, check_day, days_for, ist_day

NOW = datetime(2027, 1, 5, 12, tzinfo=IST)


def test_the_agreed_split_has_not_changed():
    """Locked at Gate 1. If this fails, someone edited config/days.json."""
    assert days_for("dev") == ["2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13"]
    assert days_for("validate") == [f"2026-12-{d}" for d in range(14, 22)]
    assert days_for("learn") == [f"2026-12-{d}" for d in range(24, 29)]


def test_no_day_is_in_two_groups():
    every = [day for command in ("dev", "validate", "learn", "final") for day in days_for(command)]
    assert len(every) == len(set(every))


@pytest.mark.parametrize("command", ["dev", "learn", "validate"])
def test_final_days_open_only_for_the_final_command(command):
    for day in days_for("final"):
        with pytest.raises(DayLocked):
            check_day(day, command, NOW)
        check_day(day, "final", NOW)


@pytest.mark.parametrize("command", ["dev", "learn", "final"])
def test_validation_days_open_only_for_the_validate_command(command):
    with pytest.raises(DayLocked):
        check_day("2026-12-14", command, NOW)


def test_unlisted_days_and_unknown_commands_are_refused():
    with pytest.raises(DayLocked):
        check_day("2026-12-22", "dev", NOW)
    with pytest.raises(DayLocked):
        check_day("2026-12-10", "peek", NOW)


def test_a_day_opens_only_once_it_is_over_in_india():
    day = days_for("final")[-1]
    end = datetime.fromisoformat(day).replace(hour=23, minute=59, tzinfo=IST)
    with pytest.raises(DayLocked):
        check_day(day, "final", end)


@pytest.mark.parametrize("utc, day", [("2026-12-09T18:29:59Z", "2026-12-09"), ("2026-12-09T18:30:00Z", "2026-12-10"),
                                      ("2026-12-10T18:29:59Z", "2026-12-10"), ("2026-12-10T18:30:00Z", "2026-12-11")])
def test_a_news_day_runs_midnight_to_midnight_in_india(utc, day):
    assert ist_day(utc) == day
