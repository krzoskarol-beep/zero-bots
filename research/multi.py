"""Backtest wielorynkowy: sesje giełdowe, dywidendy, odsetki od gotówki, podatki."""
from lab import *
from zero.config import TREND_V2
from zero.strategy import trend

TRAD = ("SPY", "EFA", "IEF", "GLD", "DBC", "VNQ")
CRYPTO = {"BTC": "IBIT", "ETH": "ETHA"}
ALL = TRAD + tuple(CRYPTO)


def etf(t):
    """(cena bez dywidend, cena z dywidendami) w dniach sesji."""
    p, r = {}, {}
    with open(os.path.join(HIST, f"etf_{t}.csv")) as f:
        for d, c, a in csv.reader(f):
            p[day(d)], r[day(d)] = float(c), float(a)
    return p, r


def fill(s, end):
    """Weekendy i święta dostają ostatnią znaną cenę, więc horyzonty są w dniach kalendarzowych."""
    out, last = {}, None
    for d in range(min(s), end + 1):
        last = s.get(d, last)
        out[d] = last
    return out


def load(end):
    signal, value = {}, {}
    for t in TRAD:
        p, r = etf(t)
        signal[t], value[t] = fill(p, end), fill(r, end)
    for c, fund in CRYPTO.items():
        spot = spliced(c)
        signal[c] = spot
        first = min(spot)
        net = {d: p * (1 - 0.0025) ** ((d - first) / 365) for d, p in spot.items()}
        _, r = etf(fund)
        r, start = fill(r, end), min(r)
        k = net[start] / r[start]
        value[c] = {d: (r[d] * k if d >= start else p) for d, p in net.items()}
    return signal, value, sorted(etf("SPY")[0])


def cash_rates(end):
    with open(os.path.join(HIST, "DTB3.csv")) as f:
        return fill({day(d): float(v) / 100 for d, v in csv.reader(f)}, end)


class Taxes:
    """FIFO, rozliczenie na koniec roku, strata przechodzi dalej."""

    def __init__(self, short=0.29, long=0.20):
        self.short, self.long = short, long
        self.lots, self.gain, self.carry = {}, [0.0, 0.0], 0.0

    def buy(self, a, qty, cost, d):
        self.lots.setdefault(a, []).append([qty, cost / qty, d])

    def sell(self, a, qty, net, d):
        price, lots = net / qty, self.lots[a]
        while qty > 1e-12 and lots:
            lot = lots[0]
            q = min(qty, lot[0])
            self.gain[d - lot[2] > 365] += q * (price - lot[1])
            lot[0] -= q
            qty -= q
            if lot[0] <= 1e-12:
                lots.pop(0)

    def settle(self):
        s, l = self.gain
        s += self.carry
        if s < 0:
            l, s = l + s, 0.0
        if l < 0:
            s, l = s + l, 0.0
        self.carry = min(0.0, s) + min(0.0, l)
        self.gain = [0.0, 0.0]
        return max(0.0, s) * self.short + max(0.0, l) * self.long


def simulate(value, sessions, tgt, start, end, band, slip=0.0005, lag=1, rates=None, tax=False):
    """Sygnał z zamknięcia d-lag (dni kalendarzowe wstecz od sesji), handel na zamknięciu sesji d."""
    pf, curve, expo, n = Portfolio(1.0), [], [], 0
    days = [d for d in sessions if start <= d <= end]
    t, prev, year = Taxes() if tax else None, None, None
    for i, d in enumerate(days):
        px = {a: s[d] for a, s in value.items() if d in s}
        if prev is not None and rates:
            pf.cash *= 1 + max(0.0, rates[prev] - 0.0025) * (d - prev) / 365
        y = iso(d)[:4]
        if t and year and y != year:
            pf.cash -= t.settle()
        year, prev = y, d
        curve.append(pf.equity(px))
        src = days[max(0, i - lag + 1)] - 1
        w = {a: x for a, x in tgt.get(src, {}).items() if a in px}
        if pf.cash < 0:            # podatek większy niż gotówka: sprzedaj proporcjonalnie
            k = 1 + pf.cash / sum(u * px[a] for a, u in pf.units.items())
            for a in pf.units:
                if pf.units[a]:
                    q = pf.units[a] * (1 - k)
                    pf.cash += q * px[a]
                    t.sell(a, q, q * px[a], d)
                    pf.units[a] -= q
        tr = [] if src not in tgt else pf.rebalance(w, px, band, 0.0, {a: p * (1 + slip) for a, p in px.items()},
                          {a: p * (1 - slip) for a, p in px.items()})
        for x in tr:
            if t:
                (t.buy if x["side"] == "buy" else t.sell)(x["asset"], x["qty"], x["usd"], d)
        n += len(tr)
        eq = pf.equity(px)
        expo.append({a: u * px[a] / eq for a, u in pf.units.items() if u})
    final = 0.0
    if t:                          # sprzedaż wszystkiego na końcu
        for a, u in pf.units.items():
            if u > 1e-12:
                t.sell(a, u, u * px[a], d)
        final = t.settle()
    years = (days[-1] - days[0]) / 365.25
    r = [b / a - 1 for a, b in zip(curve, curve[1:])]
    rf = [max(0.0, rates[a]) * (b - a) / 365 if rates else 0.0 for a, b in zip(days, days[1:])]
    ex = [x - f for x, f in zip(r, rf)]
    m = sum(ex) / len(ex)
    sd = math.sqrt(sum((x - m) ** 2 for x in ex) / len(ex))
    peak, dd = 0.0, 0.0
    for v in curve:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1)
    avg = {a: sum(e.get(a, 0) for e in expo) / len(expo) for a in value}
    return {"cagr": (curve[-1] - final) ** (1 / years) - 1, "sharpe": m / sd * math.sqrt(252), "dd": dd,
            "vol": sd * math.sqrt(252), "trades_y": n / years, "avg": avg, "expo": sum(avg.values()),
            "curve": curve, "days": days, "ex": ex}


def constant(like, value, start, end):
    """Rywal: w każdym dniu równe udziały dostępnych rynków o średniej ekspozycji bota."""
    x, out = like["expo"], {}
    for d in range(start - 10, end + 1):
        on = [a for a, s in value.items() if d in s and min(s) <= d - 201]
        out[d] = {a: x / len(on) for a in on}
    return out
