"""Etap 1: wybór reguł WYŁĄCZNIE na latach 2014-2020. Okres 2021+ nie jest tu liczony."""
import itertools
from lab import *
from zero.strategy import trend, hold

S, E = day("2014-01-01"), day("2020-12-31")
ALL = ["BTC", "ETH", "XRP", "ADA", "LINK", "LTC"]
SER = {a: {d: p for d, p in spliced(a).items() if d <= E} for a in ALL}
UNI = {"BTC": ["BTC"], "BTC+ETH": ["BTC", "ETH"], "6 monet": ALL}
HOR = {"szybki 10/20/40": (10, 20, 40), "średni 20/60/120": (20, 60, 120),
       "wolny 50/100/200": (50, 100, 200), "szeroki 20/50/100/200": (20, 50, 100, 200)}
for u, assets in UNI.items():
    ser = {a: SER[a] for a in assets}
    bh = targets(ser, lambda h, d: hold(h, list(h)), S, E)
    print("\n##", u); print(line("kup i trzymaj", run(ser, bh, S, E, 0.10)))
    for (hn, h), tv in itertools.product(HOR.items(), (0.3, 0.5, 9.0)):
        t = targets(ser, lambda x, d: trend(x, assets, h, tv), S, E)
        for band in (0.05, 0.10, 0.20):
            print(line(f"{hn} v{tv} b{band}", run(ser, t, S, E, band)))
