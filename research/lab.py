"""Narzędzia badawcze: dane, backtest i miary. Handel wykonuje kod z zero/."""
import csv
import datetime as dt
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)
from zero.portfolio import Portfolio  # noqa: E402

DAY = 86400
HIST = os.path.join(ROOT, "research", "history")
LOOKBACK = 260
FEE = 0.008       # najniższy próg Kraken Pro, taker (grudzień 2026)
SLIP = 0.001      # spread i poślizg


def day(s):
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp()) // DAY


def iso(d):
    return dt.datetime.fromtimestamp(d * DAY, dt.timezone.utc).date().isoformat()


def coinmetrics(asset, field="PriceUSD"):
    out = {}
    with open(os.path.join(HIST, asset.lower() + ".csv")) as f:
        for r in csv.DictReader(f):
            if r.get(field):
                out[day(r["time"][:10])] = float(r[field])
    return out


def kraken(asset):
    with open(os.path.join(ROOT, "data", asset + ".csv")) as f:
        return {int(t) // DAY: float(c) for t, c in csv.reader(f)}


def spliced(asset):
    """Coin Metrics do 2025-01-01, dalej świece Krakena z repo."""
    k = kraken(asset)
    first = min(k)
    s = {d: p for d, p in coinmetrics(asset).items() if d < first}
    s.update(k)
    return s


def targets(series, fn, start, end):
    """{dzień: wagi} liczone wyłącznie z zamknięć do tego dnia włącznie."""
    out = {}
    for d in range(start - 1, end + 1):
        hist = {}
        for a, s in series.items():
            if d in s:
                h = []
                for x in range(d, d - LOOKBACK, -1):
                    if x not in s:
                        break
                    h.append(s[x])
                hist[a] = h[::-1]
        out[d] = fn(hist, d) if hist else {}
    return out


def run(series, tgt, start, end, band, fee=FEE, slip=SLIP, lag=1, once=False, weekdays=False, carry=0.0):
    """Sygnał z zamknięcia dnia d-lag, wykonanie po zamknięciu dnia d.

    once: kup raz i nie ruszaj; weekdays: handel tylko pon-pt (ETF); carry: roczna opłata funduszu."""
    pf = Portfolio(1.0)
    last, curve, n, fees, turnover, expo = {}, [], 0, 0.0, 0.0, []
    for d in range(start, end + 1):
        for a, s in series.items():
            if d in s:
                last[a] = s[d]
        if carry:
            pf.units = {a: u * (1 - carry / 365) for a, u in pf.units.items()}
        curve.append(pf.equity(last))
        w = {a: x for a, x in tgt.get(d - lag, {}).items() if a in last}
        for a, u in pf.units.items():
            if u and a not in w:
                w[a] = 0.0
        skip = (once and any(pf.units.values())) or (weekdays and (d + 3) % 7 >= 5)
        tr = [] if skip else pf.rebalance(w, last, band, fee,
                          buy={a: p * (1 + slip) for a, p in last.items()},
                          sell={a: p * (1 - slip) for a, p in last.items()})
        n += len(tr)
        fees += sum(t["fee"] for t in tr)
        turnover += sum(t["usd"] for t in tr) / curve[-1]
        eq = pf.equity(last)
        expo.append(1 - pf.cash / eq)
    years = len(curve) / 365
    return dict(stats(curve), trades_y=n / years, turn_y=turnover / years,
                expo=sum(expo) / len(expo), curve=curve)


def stats(c):
    r = [b / a - 1 for a, b in zip(c, c[1:])]
    m = sum(r) / len(r)
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / len(r))
    peak, dd = c[0], 0.0
    for v in c:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1)
    return {"total": c[-1] / c[0] - 1, "cagr": (c[-1] / c[0]) ** (365 / len(r)) - 1,
            "sharpe": m / sd * math.sqrt(365) if sd else 0.0, "dd": dd, "vol": sd * math.sqrt(365)}


def line(name, s):
    return (f"{name:<34} CAGR {s['cagr']*100:+7.1f}%  Sharpe {s['sharpe']:5.2f}  DD {s['dd']*100:6.1f}%"
            f"  zmienność {s['vol']*100:4.0f}%  ekspoz. {s['expo']*100:3.0f}%  transakcji/rok {s['trades_y']:4.0f}")
