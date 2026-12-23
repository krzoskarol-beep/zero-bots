#!/usr/bin/env python3
"""
Zero Bots — moja własna flota (projekt niezależny od Karol Quant AI).
Dwie strategie o najlepszych dowodach w literaturze, zero czarów:

BOT A "Trend" — time-series momentum (Moskowitz/Ooi/Pedersen 2012; sto lat danych
  dla trend following): na każdym aktywie pozycja długa tylko, gdy cena jest nad
  swoim trendem (głosowanie 3 horyzontów: zwrot 20/60/120 dni > 0), wielkość pozycji
  skalowana odwrotnie do zmienności (vol targeting). Dzienny interwał = mało transakcji
  = koszty nie zjadają wyniku.
BOT B "Rotation" — momentum przekrojowe: co tydzień portfel trzyma 2 najsilniejsze
  aktywa z koszyka (zwrot 90 dni), reszta w gotówce, gdy lider też spada (zwrot < 0).

Koszty w backteście: prowizja 0,26% + poślizg 0,05% od każdej zmiany pozycji.
Ocena: pełny okres + podział na połowy (1. połowa = "in-sample", 2. = "out-of-sample").
Paper trading only.
"""
import math
import os

FEE = 0.0026
SLIP = 0.0005
ASSETS = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOT", "LINK", "LTC"]
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def load():
    series = {}
    for a in ASSETS:
        rows = []
        with open(os.path.join(DATA, f"{a}.csv")) as f:
            for line in f:
                ts, close = line.strip().split(",")
                rows.append((int(ts), float(close)))
        series[a] = rows
    # wspólna oś czasu (te same ts dla wszystkich par z Krakena)
    ts_list = [t for t, _ in series["BTC"]]
    closes = {a: [c for _, c in series[a]] for a in ASSETS}
    return ts_list, closes


def ret(closes, i, n):
    if i < n:
        return 0.0
    return closes[i] / closes[i - n] - 1.0


def vol(closes, i, n=20):
    if i < n:
        return 0.0
    rets = [closes[j] / closes[j - 1] - 1.0 for j in range(i - n + 1, i + 1)]
    m = sum(rets) / n
    return math.sqrt(sum((r - m) ** 2 for r in rets) / n)


def run_bot_a(closes, start_i, end_i, capital=10_000.0):
    """Trend TSMOM + vol targeting. Zwraca (equity_curve, n_trades, costs)."""
    target_vol = 0.02  # 2% dziennej zmienności na aktywo docelowo
    cash, pos = capital, {a: 0.0 for a in ASSETS}
    curve, n_trades, costs = [], 0, 0.0
    for i in range(start_i, end_i):
        equity = cash + sum(pos[a] * closes[a][i] for a in ASSETS)
        curve.append(equity)
        if i < 120:
            continue
        # docelowe wagi
        weights = {}
        for a in ASSETS:
            votes = sum(1 for n in (20, 60, 120) if ret(closes[a], i, n) > 0)
            v = vol(closes[a], i)
            w = (votes / 3.0) * min(1.0, target_vol / v) if v > 0 else 0.0
            weights[a] = w / len(ASSETS) * 3  # normalizacja: maks. ~37% na aktywo przy pełnym sygnale
        tot = sum(weights.values())
        if tot > 1.0:
            weights = {a: w / tot for a, w in weights.items()}
        # rebalance tylko, gdy odchyłka > 5 p.p. (mniej kosztów)
        for a in ASSETS:
            cur_val = pos[a] * closes[a][i]
            tgt_val = weights[a] * equity
            if abs(tgt_val - cur_val) > 0.05 * equity:
                delta = tgt_val - cur_val
                cost = abs(delta) * (FEE + SLIP)
                cash -= delta + cost
                pos[a] += delta / closes[a][i]
                costs += cost
                n_trades += 1
    final = cash + sum(pos[a] * closes[a][end_i - 1] for a in ASSETS)
    return curve, final, n_trades, costs


def run_bot_b(closes, start_i, end_i, capital=10_000.0):
    """Rotacja momentum 90d, top 2, rebalance co 7 dni."""
    cash, pos = capital, {a: 0.0 for a in ASSETS}
    curve, n_trades, costs = [], 0, 0.0
    for i in range(start_i, end_i):
        equity = cash + sum(pos[a] * closes[a][i] for a in ASSETS)
        curve.append(equity)
        if i < 90 or (i - start_i) % 7 != 0:
            continue
        ranked = sorted(ASSETS, key=lambda a: ret(closes[a], i, 90), reverse=True)
        picks = [a for a in ranked[:2] if ret(closes[a], i, 90) > 0]
        weights = {a: (1.0 / len(picks) if a in picks else 0.0) for a in ASSETS} if picks else {a: 0.0 for a in ASSETS}
        for a in ASSETS:
            cur_val = pos[a] * closes[a][i]
            tgt_val = weights[a] * equity
            if abs(tgt_val - cur_val) > 0.02 * equity:
                delta = tgt_val - cur_val
                cost = abs(delta) * (FEE + SLIP)
                cash -= delta + cost
                pos[a] += delta / closes[a][i]
                costs += cost
                n_trades += 1
    final = cash + sum(pos[a] * closes[a][end_i - 1] for a in ASSETS)
    return curve, final, n_trades, costs


def stats(curve, capital=10_000.0):
    if len(curve) < 2:
        return {}
    total = curve[-1] / capital - 1.0
    days = len(curve)
    cagr = (curve[-1] / capital) ** (365 / days) - 1.0
    rets = [curve[i] / curve[i - 1] - 1.0 for i in range(1, len(curve))]
    m = sum(rets) / len(rets)
    sd = math.sqrt(sum((r - m) ** 2 for r in rets) / len(rets))
    sharpe = (m / sd * math.sqrt(365)) if sd > 0 else 0.0
    peak, maxdd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v)
        maxdd = min(maxdd, v / peak - 1.0)
    return {"total_pct": total * 100, "cagr_pct": cagr * 100, "sharpe": sharpe, "maxdd_pct": maxdd * 100}


def bench_btc(closes, start_i, end_i, capital=10_000.0):
    return capital * closes["BTC"][end_i - 1] / closes["BTC"][start_i]


def bench_equal(closes, start_i, end_i, capital=10_000.0):
    return sum(capital / len(ASSETS) * closes[a][end_i - 1] / closes[a][start_i] for a in ASSETS)


def report(name, fn, closes, n):
    mid = n // 2
    for label, (s, e) in [("PEŁNY OKRES", (0, n)), ("1. połowa", (0, mid)), ("2. połowa (out-of-sample)", (mid, n))]:
        curve, final, trades, costs = fn(closes, s, e)
        st = stats([10_000.0] + curve) if label != "PEŁNY OKRES" else stats(curve)
        st = stats(curve)
        print(f"{name} | {label}: wynik {st['total_pct']:+.1f}% | Sharpe {st['sharpe']:.2f} | max obsunięcie {st['maxdd_pct']:.1f}% | transakcji {trades} | koszty {costs:,.0f} USD")
    print()


def main():
    ts_list, closes = load()
    n = len(ts_list)
    import time as _t
    print(f"Dane: {n} dni ({_t.strftime('%Y-%m-%d', _t.gmtime(ts_list[0]))} → {_t.strftime('%Y-%m-%d', _t.gmtime(ts_list[-1]))}), koszyk: {', '.join(ASSETS)}")
    print(f"Benchmark BTC buy&hold: {(closes['BTC'][-1]/closes['BTC'][0]-1)*100:+.1f}% | koszyk po równo: {(bench_equal(closes,0,n)/10_000-1)*100:+.1f}%\n")
    report("BOT A Trend   ", run_bot_a, closes, n)
    report("BOT B Rotation", run_bot_b, closes, n)


if __name__ == "__main__":
    main()
