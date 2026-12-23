#!/usr/bin/env python3
"""
Paper trading BOT A "Trend" — forward test od 2026-12-22.
Każdy przebieg: odświeża dane dzienne z Krakena, przelicza strategię od startu
(deterministycznie, te same reguły co backtest v1) i dopisuje stan do state.json.
Tylko papier — żadnych prawdziwych zleceń.
"""
import json
import os
import time
import urllib.request

from bots import load, ret, vol, ASSETS, FEE, SLIP

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
PAIRS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD",
         "ADA": "ADAUSD", "DOT": "DOTUSD", "LINK": "LINKUSD", "LTC": "LTCUSD"}
CAPITAL = 10_000.0
PAPER_START = "2026-12-22"


def refresh_data():
    for a, p in PAIRS.items():
        url = f"https://api.kraken.com/0/public/OHLC?pair={p}&interval=1440"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        key = [k for k in d["result"] if k != "last"][0]
        rows = d["result"][key][:-1]  # ostatnia świeca dzienna jest niepełna — odrzucamy
        with open(os.path.join(HERE, "data", f"{a}.csv"), "w") as f:
            for x in rows:
                f.write(f"{int(x[0])},{x[4]}\n")
        time.sleep(0.2)


def simulate(closes, start_i):
    """Bot A v1 od start_i ze świeżym kapitałem 10 000 i zerowymi pozycjami.
    Sygnały liczone na pełnej historii, transakcje tylko od start_i (forward paper)."""
    n = len(closes["BTC"])
    cash, pos = CAPITAL, {a: 0.0 for a in ASSETS}
    trades, costs = [], 0.0
    equity_curve = []
    for i in range(start_i, n):
        equity = cash + sum(pos[a] * closes[a][i] for a in ASSETS)
        equity_curve.append(equity)
        if i < 120:
            continue
        weights = {}
        for a in ASSETS:
            votes = sum(1 for L in (20, 60, 120) if ret(closes[a], i, L) > 0)
            v = vol(closes[a], i)
            w = (votes / 3.0) * min(1.0, 0.02 / v) if v > 0 else 0.0
            weights[a] = w / len(ASSETS) * 3
        tot = sum(weights.values())
        if tot > 1.0:
            weights = {a: w / tot for a, w in weights.items()}
        for a in ASSETS:
            cur = pos[a] * closes[a][i]
            tgt = weights[a] * equity
            if abs(tgt - cur) > 0.05 * equity:
                d = tgt - cur
                c = abs(d) * (FEE + SLIP)
                cash -= d + c
                pos[a] += d / closes[a][i]
                costs += c
                trades.append({"i": i, "asset": a, "delta_usd": round(d, 2)})
    return equity_curve, pos, cash, trades, costs


def main():
    refresh_data()
    ts_list, closes = load()
    prev = {}
    if os.path.exists(STATE):
        with open(STATE) as f:
            prev = json.load(f)
    start_i = prev.get("start_i")
    if start_i is None:
        start_i = len(ts_list) - 1  # dziś: start od bieżącej ceny, zero pozycji, 10 000 gotówki
    curve, pos, cash, trades, costs = simulate(closes, start_i)
    equity_now = curve[-1] if curve else CAPITAL
    state = {
        "bot": "A Trend v1 (TSMOM 20/60/120 + vol targeting)",
        "paper_start": PAPER_START,
        "start_i": start_i,
        "last_run_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
        "last_candle": time.strftime("%Y-%m-%d", time.gmtime(ts_list[-1])),
        "capital": CAPITAL,
        "equity": round(equity_now, 2),
        "pnl_since_start_usd": round(equity_now - CAPITAL, 2),
        "cash": round(cash, 2),
        "positions": {a: round(pos[a] * closes[a][-1], 2) for a in ASSETS if pos[a] * closes[a][-1] > 1},
        "trades_total": len(trades),
        "trades_since_paper_start": len(trades),
        "costs_total_usd": round(costs, 2),
    }
    with open(STATE, "w") as f:
        json.dump(state, f, indent=1, ensure_ascii=False)
    print(json.dumps(state, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
