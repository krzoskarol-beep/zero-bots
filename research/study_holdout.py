"""Etap 2: jedno sprawdzenie zamrożonych reguł na latach 2021-2026."""
import itertools
import random
from lab import *
from zero.config import TREND_V2, CORE
from zero.strategy import trend, trend_v1, hold

S, E = day("2021-01-01"), day("2026-12-22")
SER = {a: spliced(a) for a in ("BTC", "ETH", "XRP", "ADA", "DOT", "LINK", "LTC")}
core = {a: SER[a] for a in CORE}
T = targets(core, lambda h, d: trend(h, CORE, **TREND_V2), S, E)
BH = targets(core, lambda h, d: hold(h, CORE), S, E)
v2 = run(core, T, S, E, 0.10)
bh = run(core, BH, S, E, 0.0, once=True)
x = v2["expo"]
const = run(core, {d: {a: x / 2 for a in CORE} for d in BH}, S, E, 0.05)
A7 = tuple(SER)
V1 = targets(SER, lambda h, d: trend_v1(h, A7), S, E)
print("# Okres kontrolny 2021-01-01 .. 2026-12-22, prowizja 0,80% + 0,10%, wykonanie dzień po sygnale")
print(line("Trend v2 (zamrożony)", v2)); print(line("Kup i trzymaj BTC+ETH", bh))
print(line(f"Stałe {x*100:.0f}% w BTC+ETH", const)); print(line("Bot A v1 (7 monet, bez SOL)", run(SER, V1, S, E, 0.05)))

print("\n# Rok po roku: v2 / kup i trzymaj / stała ekspozycja")
for y in range(2021, 2027):
    a, b = day(f"{y}-01-01") - S, min(day(f"{y}-12-31") + 1, E) - S
    print(y, *(f"{(c['curve'][b] / c['curve'][a] - 1)*100:+7.1f}%" for c in (v2, bh, const)))

print("\n# Koszty i opóźnienie")
for fee, lag in ((0, 1), (0.004, 1), (0.008, 0), (0.008, 1), (0.008, 2), (0.008, 3), (0.012, 1)):
    print(line(f"prowizja {fee*100:.1f}% opóźnienie {lag} d", run(core, T, S, E, 0.10, fee=fee, lag=lag)))

print("\n# Cała siatka parametrów na okresie kontrolnym")
res = []
for u in (("BTC",), CORE, A7):
    ser = {a: SER[a] for a in u}
    b = run(ser, targets(ser, lambda h, d: hold(h, u), S, E), S, E, 0.0, once=True)
    print(line("kup i trzymaj " + "+".join(u)[:18], b))
    for h, tv in itertools.product(((10, 20, 40), (20, 60, 120), (50, 100, 200), (20, 50, 100, 200)), (0.3, 0.5, 9.0)):
        t = targets(ser, lambda z, d: trend(z, u, h, tv), S, E)
        for band in (0.05, 0.10, 0.20):
            r = run(ser, t, S, E, band)
            res.append((r["sharpe"], r["cagr"], r["dd"], r["sharpe"] > b["sharpe"], r["dd"] > b["dd"], len(u)))
for k in (1, 2, 7):
    q = [r for r in res if r[5] == k]; sh = sorted(r[0] for r in q); cg = sorted(r[1] for r in q)
    print(f"monet {k}: Sharpe {sh[0]:.2f}..{sh[len(sh)//2]:.2f}..{sh[-1]:.2f}  CAGR {cg[0]*100:.0f}%..{cg[len(cg)//2]*100:.0f}%..{cg[-1]*100:.0f}%"
          f"  lepszy Sharpe niż k&t: {sum(r[3] for r in q)}/{len(q)}  mniejsze obsunięcie: {sum(r[4] for r in q)}/{len(q)}")

print("\n# Bootstrap blokowy (30 dni, 4000 prób): v2 minus porównanie")
def rets(c): return [b / a - 1 for a, b in zip(c["curve"], c["curve"][1:])]
def sh(r):
    m = sum(r) / len(r); return m / math.sqrt(sum((q - m) ** 2 for q in r) / len(r)) * math.sqrt(365)
R, B, C = rets(v2), rets(bh), rets(const); rnd = random.Random(7); n = len(R); d1, d2, s2 = [], [], []
for _ in range(4000):
    idx = []
    while len(idx) < n:
        k = rnd.randrange(n); idx += [(k + j) % n for j in range(30)]
    idx = idx[:n]; a, b, c = (sh([z[i] for i in idx]) for z in (R, B, C)); s2.append(a); d1.append(a - b); d2.append(a - c)
for nme, q in (("Sharpe v2", s2), ("v2 - kup i trzymaj", d1), ("v2 - stała ekspozycja", d2)):
    q.sort(); print(f"{nme:<24} mediana {q[2000]:+.2f}  90% przedział {q[200]:+.2f}..{q[3800]:+.2f}  P(>0) {sum(z > 0 for z in q)/4000*100:.0f}%")

print("\n# Losowy moment startu, trzymanie 12 i 36 miesięcy")
for L in (365, 1095):
    v = [(v2["curve"][i + L] / v2["curve"][i] - 1, bh["curve"][i + L] / bh["curve"][i] - 1) for i in range(n - L)]
    print(f"{L} dni: v2 na plusie {sum(a > 0 for a, _ in v)/len(v)*100:.0f}%, k&t {sum(b > 0 for _, b in v)/len(v)*100:.0f}%;"
          f" najgorszy v2 {min(a for a, _ in v)*100:.0f}%, k&t {min(b for _, b in v)*100:.0f}%")
