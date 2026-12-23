"""Szacunek podatku: FIFO, rozliczenie na koniec roku, strata przechodzi dalej."""
import datetime as dt

from .config import TAX_LONG, TAX_SHORT


class Taxes:
    def __init__(self, short=TAX_SHORT, long=TAX_LONG):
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


def estimate(trades, units, prices, today):
    """Ile podatku łącznie należałoby zapłacić, gdyby dziś wszystko sprzedać."""
    t, due, year = Taxes(), 0.0, None
    for x in trades:
        when = dt.date.fromisoformat(x["time"][:10])
        if year and when.year != year:
            due += t.settle()
        year = when.year
        q, usd, fee = float(x["qty"]), float(x["usd"]), float(x["fee"])
        if q <= 0:
            continue
        if x["side"] == "buy":
            t.buy(x["asset"], q, usd + fee, when.toordinal())
        else:
            t.sell(x["asset"], q, usd - fee, when.toordinal())
    if year and today.year != year:
        due += t.settle()
    for a, u in units.items():
        if u > 0 and t.lots.get(a):
            t.sell(a, u, u * prices[a], today.toordinal())
    return due + t.settle()
