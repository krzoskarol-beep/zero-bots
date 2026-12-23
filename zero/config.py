"""Zamrożone reguły floty. Zmiana reguł = nowy bot pod nową nazwą, nie edycja starego."""
from .strategy import fixed, hold, trend, trend_v1

BASKET = ("BTC", "ETH", "SOL", "XRP", "ADA", "DOT", "LINK", "LTC")
CORE = ("BTC", "ETH")
FIVE = ("SPY", "SCHF", "GLD", "BTC", "ETH")
FUNDS = ("SPY", "SCHF", "GLD")          # ceny z tokenów Krakena, które śledzą te fundusze
ASSETS = BASKET + FUNDS
CAPITAL = 10_000.0

# Wybrane wyłącznie na latach 2014-2020 (research/study_dev.py). To środek siatki,
# a nie jej najlepszy punkt: wyniki sąsiadów są podobne, więc parametry nie są kluczowe.
TREND_V2 = {"horizons": (20, 50, 100, 200), "target_vol": 0.50, "vol_days": 30}

# Kraken Pro, taker, według obrotu z 30 dni (cennik z grudnia 2026).
KRAKEN_TIERS = ((25_000, 0.0035), (10_000, 0.0038), (2_500, 0.0060), (0, 0.0080))
# ETF: 0,05% na stronę, opłata funduszu 0,25% rocznie, handel tylko w godzinach giełdy
# w Nowym Jorku, wolna gotówka na 4% (bony skarbowe z grudnia 2026 minus 0,25%, zaokrąglone).
ETF_SLIP, ETF_CARRY, CASH_RATE = 0.0005, 0.0025, 0.04
# Szacunek podatku: zysk do roku / powyżej roku. To założenie, nie wyliczenie dla konkretnej osoby.
TAX_SHORT, TAX_LONG = 0.29, 0.20

BOTS = {
    "koszyk_5": {"venue": "etf", "assets": FIVE, "band": 0.04, "monthly": True,
                 "fn": lambda h: fixed(FIVE, 0.60),
                 "opis": "Stały koszyk 5 rynków, 60%"},
    "trend_5": {"venue": "etf", "assets": FIVE, "band": 0.04, "monthly": True,
                "fn": lambda h: trend(h, FIVE, **TREND_V2),
                "opis": "Trend na 5 rynkach"},
    "stale_45": {"venue": "etf", "assets": CORE, "band": 0.05, "fn": lambda h: fixed(CORE, 0.45),
                 "opis": "Stałe 45% w BTC i ETH"},
    "trend_v2_etf": {"venue": "etf", "assets": CORE, "band": 0.10,
                     "fn": lambda h: trend(h, CORE, **TREND_V2), "opis": "Trend BTC i ETH, ETF"},
    "trend_v2_kraken": {"venue": "kraken", "assets": CORE, "band": 0.10,
                        "fn": lambda h: trend(h, CORE, **TREND_V2), "opis": "Trend BTC i ETH, Kraken"},
    "trzymaj": {"venue": "etf", "assets": CORE, "band": 0.0, "once": True,
                "fn": lambda h: hold(h, CORE), "opis": "Kup i trzymaj BTC i ETH"},
    "trend_v1": {"venue": "kraken", "assets": BASKET, "band": 0.05,
                 "fn": lambda h: trend_v1(h, BASKET), "opis": "Stary bot A v1, 8 monet"},
}
DUELS = (("trend_5", "koszyk_5"), ("trend_v2_etf", "stale_45"))
