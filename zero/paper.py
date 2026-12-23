"""Test na papierze: jeden przebieg dziennie, bez prawdziwych zleceń.

Stan jest przyrostowy: transakcja raz zapisana w dzienniku nigdy nie jest przeliczana
od nowa. Najpierw pobierane i sprawdzane są wszystkie dane, dopiero potem cokolwiek
jest zapisywane, więc awaria w połowie nie psuje stanu.
"""
import argparse
import csv
import datetime as dt
import json
import os
from zoneinfo import ZoneInfo

from . import kraken, report
from .config import BASKET, BOTS, CAPITAL, ETF_CARRY, ETF_SLIP, KRAKEN_TIERS
from .portfolio import Portfolio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = 86400
TRADE_COLS = ["time", "bot", "asset", "side", "qty", "price", "usd", "fee"]
# Dni bez sesji na NYSE/Nasdaq. Listę trzeba uzupełnić przed 2028 rokiem.
HOLIDAYS = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
            "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}


class DataError(RuntimeError):
    pass


def market_open(now):
    ny = now.astimezone(ZoneInfo("America/New_York"))
    return (ny.weekday() < 5 and ny.date().isoformat() not in HOLIDAYS
            and dt.time(9, 30) <= ny.time() < dt.time(16, 0))


def read_closes(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [(int(t), float(c)) for t, c in csv.reader(f)]


def merge(stored, fresh, asset, today):
    """Dokleja nowe świece do zapisanej historii. Starych nie zmienia."""
    if not fresh or fresh[-1][0] != (today - 1) * DAY:
        raise DataError(f"{asset}: brak wczorajszej zamkniętej świecy")
    old = dict(stored)
    for t, c in fresh:
        if c <= 0:
            raise DataError(f"{asset}: cena {c}")
        if t in old and abs(c / old[t] - 1) > 0.01:
            raise DataError(f"{asset}: Kraken zmienił świecę {t}: {old[t]} -> {c}")
    out = stored + [(t, c) for t, c in fresh if not stored or t > stored[-1][0]]
    if any(b[0] - a[0] != DAY for a, b in zip(out, out[1:])):
        raise DataError(f"{asset}: dziura w historii")
    return out


def check_quote(asset, bid, ask, close):
    mid = (bid + ask) / 2
    if not 0 < bid <= ask or (ask - bid) / mid > 0.03 or abs(mid / close - 1) > 0.5:
        raise DataError(f"{asset}: podejrzane notowanie {bid}/{ask} przy zamknięciu {close}")
    return mid


def kraken_fee(trades, bot, now):
    since = (now - dt.timedelta(days=30)).isoformat()
    volume = sum(float(t["usd"]) for t in trades if t["bot"] == bot and t["time"] >= since)
    return next(fee for limit, fee in KRAKEN_TIERS if volume >= limit)


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return list(csv.DictReader(f))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def to_csv(cols, rows):
    return "\n".join([",".join(cols)] + [",".join(str(r[c]) for c in cols) for r in rows]) + "\n"


def step(now, root=ROOT, api=kraken, dry=False):
    """Jeden dzień testu. Zwraca nowy stan albo None, gdy dzisiejszy przebieg już był."""
    p = lambda *x: os.path.join(root, *x)
    today = int(now.timestamp()) // DAY
    date = now.date().isoformat()
    state = {"start": date, "last_day": None, "bots": {}}
    if os.path.exists(p("paper", "state.json")):
        with open(p("paper", "state.json")) as f:
            state = json.load(f)
    if state["last_day"] == date:
        return None
    if state["last_day"] and state["last_day"] > date:
        raise DataError("zegar cofnął się względem zapisanego stanu")

    # 1. Dane: komplet albo nic.
    closes = {a: merge(read_closes(p("data", a + ".csv")), api.candles(a), a, today) for a in BASKET}
    quotes = {a: api.quote(a) for a in BASKET}
    mid = {a: check_quote(a, *quotes[a], closes[a][-1][1]) for a in BASKET}
    hist = {a: [c for _, c in rows] for a, rows in closes.items()}

    # 2. Decyzje i transakcje.
    trades, equity = read_csv(p("paper", "trades.csv")), read_csv(p("paper", "equity.csv"))
    elapsed = (now.date() - dt.date.fromisoformat(state["last_day"])).days if state["last_day"] else 0
    row = {"date": date}
    for name, bot in BOTS.items():
        s = state["bots"].get(name, {"cash": CAPITAL, "units": {}})
        pf = Portfolio(s["cash"], s["units"])
        targets = bot["fn"]({a: hist[a] for a in bot["assets"]})
        etf = bot["venue"] == "etf"
        if etf:
            pf.units = {a: u * (1 - ETF_CARRY / 365) ** elapsed for a, u in pf.units.items()}
            fee, buy = 0.0, {a: m * (1 + ETF_SLIP) for a, m in mid.items()}
            sell = {a: m * (1 - ETF_SLIP) for a, m in mid.items()}
        else:
            fee = kraken_fee(trades, name, now)
            buy, sell = {a: q[1] for a, q in quotes.items()}, {a: q[0] for a, q in quotes.items()}
        blocked = (etf and not market_open(now)) or (bot.get("once") and any(pf.units.values()))
        done = [] if blocked else pf.rebalance(targets, mid, bot["band"], fee, buy, sell)
        for t in done:
            trades.append(dict(t, time=now.isoformat(timespec="seconds"), bot=name,
                               qty=f"{t['qty']:.8f}", price=f"{t['price']:.6f}",
                               usd=f"{t['usd']:.2f}", fee=f"{t['fee']:.2f}"))
        eq = pf.equity(mid)
        row[name] = f"{eq:.2f}"
        state["bots"][name] = {
            "cash": pf.cash, "units": {a: u for a, u in pf.units.items() if u}, "equity": round(eq, 2),
            "targets": {a: round(w, 4) for a, w in targets.items()},
            "weights": {a: round(u * mid[a] / eq, 4) for a, u in pf.units.items() if u}}
    state["last_day"] = date
    state["last_run"] = now.isoformat(timespec="seconds")
    state["last_candle"] = dt.datetime.fromtimestamp((today - 1) * DAY, dt.timezone.utc).date().isoformat()
    equity.append(row)

    # 3. Zapis. Stan na końcu: to on oznacza dzień jako wykonany.
    if not dry:
        for a, rows in closes.items():
            write(p("data", a + ".csv"), "".join(f"{t},{c}\n" for t, c in rows))
        write(p("paper", "trades.csv"), to_csv(TRADE_COLS, trades))
        write(p("paper", "equity.csv"), to_csv(["date", *BOTS], equity))
        write(p("paper", "wykres.svg"), report.chart(equity))
        write(p("STATUS.md"), report.status(state, equity, trades))
        write(p("paper", "state.json"), json.dumps(state, indent=1, ensure_ascii=False) + "\n")
    return dict(state, report=report.status(state, equity, trades))


def main():
    ap = argparse.ArgumentParser(description="Dzienny przebieg testu na papierze")
    ap.add_argument("--dry-run", action="store_true", help="policz i pokaż, niczego nie zapisuj")
    args = ap.parse_args()
    out = step(dt.datetime.now(dt.timezone.utc), dry=args.dry_run)
    print(out["report"] if out else "Dzisiejszy przebieg już był. Nic do zrobienia.")


if __name__ == "__main__":
    main()
