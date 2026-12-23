"""Księgowość portfela: jedna implementacja dla backtestu i testu na papierze."""


class Portfolio:
    def __init__(self, cash, units=None):
        self.cash = float(cash)
        self.units = dict(units or {})

    def equity(self, prices):
        return self.cash + sum(u * prices[a] for a, u in self.units.items() if u)

    def rebalance(self, targets, mid, band, fee, buy=None, sell=None):
        """Doprowadza portfel do wag `targets`. Zwraca listę wykonanych transakcji.

        - handluje tylko, gdy odchyłka przekracza `band` (udział w kapitale),
        - gdy cel wynosi zero, zamyka pozycję zawsze, niezależnie od `band`,
        - najpierw sprzedaje, potem kupuje; nigdy nie wydaje więcej, niż ma gotówki.
        """
        buy, sell = buy or mid, sell or mid
        equity = self.equity(mid)
        orders = []
        for a, w in targets.items():
            now = self.units.get(a, 0.0) * mid[a]
            diff = w * equity - now
            if abs(diff) > band * equity or (w == 0 and now > 0):
                orders.append((diff, a, w))
        trades = []
        for diff, a, w in sorted(orders):
            if diff < 0:
                qty = self.units[a] if w == 0 else min(self.units[a], -diff / mid[a])
                gross = qty * sell[a]
                cost = gross * fee
                self.cash += gross - cost
                self.units[a] -= qty
                side, price = "sell", sell[a]
            else:
                gross = min(diff, max(self.cash, 0.0) / (1 + fee))
                if gross <= 0:
                    continue
                cost = gross * fee
                qty = gross / buy[a]
                self.cash -= gross + cost
                self.units[a] = self.units.get(a, 0.0) + qty
                side, price = "buy", buy[a]
            trades.append({"asset": a, "side": side, "qty": qty, "price": price,
                           "usd": gross, "fee": cost})
        return trades
