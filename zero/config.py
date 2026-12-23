"""Zamrożone reguły floty. Zmiana reguł = nowy bot pod nową nazwą, nie edycja starego."""
from .strategy import hold, trend, trend_v1

BASKET = ("BTC", "ETH", "SOL", "XRP", "ADA", "DOT", "LINK", "LTC")
CORE = ("BTC", "ETH")
CAPITAL = 10_000.0

# Wybrane wyłącznie na latach 2014-2020 (research/study_dev.py). To środek siatki,
# a nie jej najlepszy punkt: wyniki sąsiadów są podobne, więc parametry nie są kluczowe.
TREND_V2 = {"horizons": (20, 50, 100, 200), "target_vol": 0.50, "vol_days": 30}

# Kraken Pro, taker, według obrotu z 30 dni (cennik z grudnia 2026).
KRAKEN_TIERS = ((25_000, 0.0035), (10_000, 0.0038), (2_500, 0.0060), (0, 0.0080))
# ETF: cena spot jako przybliżenie, 0,05% na stronę, opłata funduszu 0,25% rocznie,
# handel tylko w godzinach giełdy w Nowym Jorku.
ETF_SLIP, ETF_CARRY = 0.0005, 0.0025


def _v2(h):
    return trend(h, CORE, **TREND_V2)


def _const(h):
    return {a: 0.45 / len(CORE) for a in CORE}


BOTS = {
    "trend_v2_etf": {"venue": "etf", "assets": CORE, "band": 0.10, "fn": _v2,
                     "opis": "Trend v2 przez ETF (główny kandydat)"},
    "stale_45": {"venue": "etf", "assets": CORE, "band": 0.05, "fn": _const,
                 "opis": "Stałe 45% w BTC i ETH (rywal do pobicia)"},
    "trzymaj": {"venue": "etf", "assets": CORE, "band": 0.0, "once": True,
                "fn": lambda h: hold(h, CORE), "opis": "Kup i trzymaj BTC i ETH"},
    "trend_v2_kraken": {"venue": "kraken", "assets": CORE, "band": 0.10, "fn": _v2,
                        "opis": "Trend v2 na Krakenie"},
    "trend_v1": {"venue": "kraken", "assets": BASKET, "band": 0.05,
                 "fn": lambda h: trend_v1(h, BASKET), "opis": "Bot A v1, 8 monet (stare reguły)"},
}
