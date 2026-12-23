"""Etap 3: te same zamrożone reguły, inne miejsce handlu. Parametry bez zmian."""
import glob
import random
from lab import *
from zero.config import TREND_V2, CORE
from zero.strategy import trend, hold

END = day("2026-12-22")
SER = {a: spliced(a) for a in CORE}
ETF = dict(fee=0.0, slip=0.0005, weekdays=True, carry=0.0025)
VENUES = {"Kraken taker 0,80%": {}, "Kraken maker 0,40%": dict(fee=0.004, slip=0.0), "ETF u brokera bez prowizji": ETF}


def const(series, x, s, e, **k):
    n = len(series)
    return run(series, {d: {a: x / n for a in series if d in series[a]} for d in range(s - 1, e + 1)}, s, e, 0.05, **k)


def rets(c):
    return [b / a - 1 for a, b in zip(c["curve"], c["curve"][1:])]


def sh(r):
    m = sum(r) / len(r)
    return m / math.sqrt(sum((q - m) ** 2 for q in r) / len(r)) * math.sqrt(365)


def boot(a, b, n=3000, block=30):
    rnd, N, out = random.Random(7), len(a), []
    for _ in range(n):
        i = []
        while len(i) < N:
            k = rnd.randrange(N)
            i += [(k + j) % N for j in range(block)]
        i = i[:N]
        out.append(sh([a[x] for x in i]) - sh([b[x] for x in i]))
    out.sort()
    return f"różnica Sharpe {sh(a)-sh(b):+.2f}, 90% przedział {out[n//20]:+.2f}..{out[-n//20]:+.2f}, P(>0) {sum(x > 0 for x in out)/n*100:.0f}%"


for name, s, e in (("2016-2020 (okres wyboru)", day("2016-03-01"), day("2020-12-31")), ("2021-2026 (okres kontrolny)", day("2021-01-01"), END)):
    T = targets(SER, lambda h, d: trend(h, CORE, **TREND_V2), s, e)
    BH = targets(SER, lambda h, d: hold(h, CORE), s, e)
    print("\n##", name)
    for v, k in VENUES.items():
        r = run(SER, T, s, e, 0.10, **k)
        c = const(SER, r["expo"], s, e, **k)
        print(line("v2, " + v, r)); print(line(f"  stałe {r['expo']*100:.0f}%", c)); print("  ", boot(rets(r), rets(c)))
    print(line("kup i trzymaj, ETF", run(SER, BH, s, e, 0.0, once=True, **{**ETF, "weekdays": False})))

print("\n## Czy wyczucie momentu działa szerzej? Każda moneta osobno, 2021-2026, koszt 0,05%")
s, wins, rows = day("2021-01-01"), 0, []
for f in sorted(glob.glob(os.path.join(HIST, "*.csv"))):
    a = os.path.basename(f)[:-4].upper()
    p = coinmetrics(a)
    if not p or min(p) > s - 201:
        continue
    e = min(max(p), END)
    T = targets({a: p}, lambda h, d: trend(h, (a,), **TREND_V2), s, e)
    r = run({a: p}, T, s, e, 0.10, fee=0, slip=0.0005)
    c = const({a: p}, r["expo"], s, e, fee=0, slip=0.0005)
    rows.append((r["sharpe"] - c["sharpe"], a, r["sharpe"], c["sharpe"], r["dd"], c["dd"]))
rows.sort(reverse=True)
for q in rows:
    print(f"{q[1]:<5} trend {q[2]:5.2f}  stała ekspozycja {q[3]:5.2f}  różnica {q[0]:+.2f}")
print(f"trend lepszy w {sum(q[0] > 0 for q in rows)} z {len(rows)}, mediana różnicy {rows[len(rows)//2][0]:+.2f}")
