"""Zamrożone reguły floty. Zmiana reguł = nowy bot pod nową nazwą, nie edycja starego."""
from .strategy import hold, trend, trend_v1

BASKET = ("BTC", "ETH", "SOL", "XRP", "ADA", "DOT", "LINK", "LTC")
CORE = ("BTC", "ETH")

# Wybrane wyłącznie na latach 2014-2020 (research/study_dev.py). To środek siatki,
# a nie jej najlepszy punkt: wyniki sąsiadów są podobne, więc parametry nie są kluczowe.
TREND_V2 = {"horizons": (20, 50, 100, 200), "target_vol": 0.50, "vol_days": 30}

BOTS = {
    "trend_v2": {"assets": CORE, "band": 0.10, "fn": lambda h: trend(h, CORE, **TREND_V2),
                 "opis": "Trend v2: BTC i ETH, 20/50/100/200 dni, ryzyko 50%"},
    "trend_v1": {"assets": BASKET, "band": 0.05, "fn": lambda h: trend_v1(h, BASKET),
                 "opis": "Bot A v1: 8 monet, 20/60/120 dni (stare reguły)"},
    "hold_core": {"assets": CORE, "band": 1.0, "fn": lambda h: hold(h, CORE),
                  "opis": "Punkt odniesienia: kup i trzymaj BTC i ETH"},
}
