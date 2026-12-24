"""Godziny giełdy w Nowym Jorku liczone z reguł, bez listy do corocznego uzupełniania.

Reguły zgadzają się z oficjalnym kalendarzem NYSE na lata 2026-2028 (tests/test_market.py).
Nie obejmują zamknięć nadzwyczajnych, np. z powodu żałoby narodowej.
"""
import datetime as dt
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
MON, THU, SAT, SUN = 0, 3, 5, 6


def _nth(year, month, weekday, n):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(year):
    """Niedziela wielkanocna, kalendarz gregoriański (algorytm Meeusa)."""
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def _observed(day):
    """Święto w sobotę przechodzi na piątek, w niedzielę na poniedziałek."""
    return day + dt.timedelta(days={SAT: -1, SUN: 1}.get(day.weekday(), 0))


def holidays(year):
    new_year = dt.date(year, 1, 1)
    days = {_nth(year, 1, MON, 3), _nth(year, 2, MON, 3), _easter(year) - dt.timedelta(days=2),
            dt.date(year, 5, 31) - dt.timedelta(days=dt.date(year, 5, 31).weekday()),
            _observed(dt.date(year, 6, 19)), _observed(dt.date(year, 7, 4)),
            _nth(year, 9, MON, 1), _nth(year, 11, THU, 4), _observed(dt.date(year, 12, 25))}
    if new_year.weekday() != SAT:       # Nowy Rok w sobotę nie jest odbierany
        days.add(_observed(new_year))
    return days


def early_closes(year):
    """Sesje do 13:00: dzień przed 4 lipca i przed Bożym Narodzeniem oraz piątek po Święcie Dziękczynienia.

    Dzień przed świętem jest krótszy tylko wtedy, gdy samo święto wypada od wtorku do piątku."""
    eves = {d - dt.timedelta(days=1) for d in (dt.date(year, 7, 4), dt.date(year, 12, 25))
            if MON < d.weekday() < SAT}
    return eves | {_nth(year, 11, THU, 4) + dt.timedelta(days=1)}


def session(day):
    """(otwarcie, zamknięcie) w UTC albo None, gdy tego dnia nie ma sesji."""
    if day.weekday() >= SAT or day in holidays(day.year):
        return None
    close = dt.time(13) if day in early_closes(day.year) else dt.time(16)
    return tuple(dt.datetime.combine(day, t, NY).astimezone(dt.timezone.utc) for t in (dt.time(12, 59), close))


def is_open(now):
    hours = session(now.astimezone(NY).date())
    return bool(hours) and hours[0] <= now < hours[1]
