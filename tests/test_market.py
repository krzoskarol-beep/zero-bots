"""Kalendarz porównany z https://www.nyse.com/markets/hours-calendars (odczyt 2026-12-24)."""
import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zero import market  # noqa: E402

CLOSED = {
    2026: "01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25",
    2027: "01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24",
    2028: "01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25",
}
SHORT = {2026: "11-27 12-24", 2027: "11-26", 2028: "07-03 11-24"}


def utc(*x):
    return dt.datetime(*x, tzinfo=dt.timezone.utc)


@pytest.mark.parametrize("year", CLOSED)
def test_matches_official_calendar(year):
    day, closed, short = dt.date(year, 1, 1), [], []
    while day.year == year:
        hours = market.session(day)
        if day.weekday() < 5 and hours is None:
            closed.append(f"{day:%m-%d}")
        if hours and hours[1].astimezone(market.NY).hour == 13:
            short.append(f"{day:%m-%d}")
        day += dt.timedelta(days=1)
    assert closed == CLOSED[year].split() and short == SHORT[year].split()


def test_hours_follow_daylight_saving():
    assert market.session(dt.date(2026, 12, 23)) == (utc(2026, 12, 23, 14, 30), utc(2026, 12, 23, 21))
    assert market.session(dt.date(2027, 7, 1)) == (utc(2027, 7, 1, 13, 30), utc(2027, 7, 1, 20))


@pytest.mark.parametrize("now, is_open", [
    (utc(2026, 12, 24, 14, 29), False), (utc(2026, 12, 24, 14, 30), True), (utc(2026, 12, 24, 17, 59), True),
    (utc(2026, 12, 24, 18, 0), False), (utc(2026, 12, 25, 16, 0), False), (utc(2026, 12, 26, 16, 0), False),
    (utc(2026, 12, 23, 2, 0), False), (utc(2026, 12, 28, 20, 59), True), (utc(2026, 12, 28, 21, 0), False)])
def test_is_open(now, is_open):
    assert market.is_open(now) is is_open


def test_easter():
    for y, m, d in ((2024, 3, 31), (2025, 4, 20), (2026, 4, 5), (2030, 4, 21), (2038, 4, 25)):
        assert market._easter(y) == dt.date(y, m, d)
