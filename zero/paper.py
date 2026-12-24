"""Test na papierze: jeden przebieg dziennie, bez prawdziwych zleceń.

Stan jest przyrostowy: transakcja raz zapisana w dzienniku nigdy nie jest przeliczana
od nowa. Najpierw pobierane i sprawdzane są dane, potem liczone są decyzje, na końcu
idzie zapis. Awaria jednego rynku wstrzymuje tylko boty, które go używają; ponowny
przebieg tego samego dnia nadrabia wyłącznie te wstrzymane.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys

from . import kraken, market, report, taxes
from .config import (ASSETS, BOTS, CAPITAL, CASH_RATE, ETF_CARRY, ETF_SLIP, KRAKEN_TIERS)
from .portfolio import Portfolio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = 86400
TRADE_COLS = ["time", "bot", "asset", "side", "qty", "price", "usd", "fee"]
class DataError(RuntimeError):
    pass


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
            raise DataError(f"{asset}: Kraken zmienił zapisaną świecę (podział lub korekta)")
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
    return "\n".join([",".join(cols)] + [",".join(str(r.get(c, "") or "") for c in cols) for r in rows]) + "\n"


def audit(name, before, after, pf, done, mid):
    """Kontrola księgowa po każdym dniu: kapitał może zmienić tylko koszt transakcji."""
    cost = sum(t["fee"] + abs(t["price"] - mid[t["asset"]]) * t["qty"] for t in done)
    if abs(before - cost - after) > 0.01 or pf.cash < -0.01 or any(u < 0 for u in pf.units.values()):
        raise AssertionError(f"{name}: księgowość się nie zgadza ({before:.2f} - {cost:.2f} != {after:.2f})")


def fetch(root, api, today):
    closes, quotes, mid, problems = {}, {}, {}, {}
    for a in ASSETS:
        try:
            rows = merge(read_closes(os.path.join(root, "data", a + ".csv")), api.candles(a), a, today)
            q = api.quote(a)
            mid[a] = check_quote(a, *q, rows[-1][1])
            closes[a], quotes[a] = rows, q
        except Exception as e:
            problems[a] = str(e) if isinstance(e, DataError) else f"{a}: {type(e).__name__}: {e}"
    return closes, quotes, mid, problems


def step(now, root=ROOT, api=kraken, dry=False):
    """Jeden dzień testu. Zwraca nowy stan albo None, gdy wszystko na dziś jest zrobione.

    W dniu sesji przebieg przed otwarciem giełdy niczego nie robi i zwraca {"waiting": otwarcie}:
    inaczej dzień zostałby zużyty, zanim portfele ETF mogą handlować."""
    p = lambda *x: os.path.join(root, *x)
    today, date = int(now.timestamp()) // DAY, now.date().isoformat()
    state = {"start": date, "last_day": None, "bots": {}}
    if os.path.exists(p("paper", "state.json")):
        with open(p("paper", "state.json")) as f:
            state = json.load(f)
    last = {n: b.get("last_day", state["last_day"]) for n, b in state["bots"].items()}
    if any(d and d > date for d in last.values()):
        raise DataError("zegar cofnął się względem zapisanego stanu")
    todo = [n for n in BOTS if last.get(n) != date]
    if not todo:
        return None
    hours = market.session(now.date())
    if hours and now < hours[0] and not dry:
        return {"waiting": hours[0].isoformat(timespec="minutes")}

    closes, quotes, mid, problems = fetch(root, api, today)
    halted = {n: [problems[a] for a in BOTS[n]["assets"] if a in problems] for n in todo}
    if all(halted.values()):
        raise DataError("żaden bot nie ma kompletu danych: " + "; ".join(problems.values()))
    hist = {a: [c for _, c in rows] for a, rows in closes.items()}

    trades, equity = read_csv(p("paper", "trades.csv")), read_csv(p("paper", "equity.csv"))
    if not equity or equity[-1]["date"] != date:
        equity.append({"date": date})
    row = equity[-1]
    for name in todo:
        if halted[name]:
            continue
        bot = BOTS[name]
        s = state["bots"].get(name, {"start": date, "cash": CAPITAL, "units": {}})
        pf = Portfolio(s["cash"], s["units"])
        targets = bot["fn"]({a: hist[a] for a in bot["assets"]})
        if any(w < 0 for w in targets.values()) or sum(targets.values()) > 1 + 1e-9:
            raise AssertionError(f"{name}: niedozwolone wagi {targets}")
        etf, month = bot["venue"] == "etf", s.get("month")
        if etf:
            days = (now.date() - dt.date.fromisoformat(last[name])).days if last.get(name) else 0
            pf.cash *= 1 + CASH_RATE * days / 365
            pf.units = {a: u * (1 - ETF_CARRY / 365) ** days for a, u in pf.units.items()}
            fee, buy = 0.0, {a: m * (1 + ETF_SLIP) for a, m in mid.items()}
            sell = {a: m * (1 - ETF_SLIP) for a, m in mid.items()}
        else:
            fee = kraken_fee(trades, name, now)
            buy, sell = {a: q[1] for a, q in quotes.items()}, {a: q[0] for a, q in quotes.items()}
        waits = ((etf and not market.is_open(now)) or (bot.get("once") and any(pf.units.values()))
                 or (bot.get("monthly") and month == date[:7]))
        before = pf.equity(mid)
        done = [] if waits else pf.rebalance(targets, mid, bot["band"], fee, buy, sell)
        eq = pf.equity(mid)
        audit(name, before, eq, pf, done, mid)
        for t in done:
            trades.append(dict(t, time=now.isoformat(timespec="seconds"), bot=name,
                               qty=f"{t['qty']:.8f}", price=f"{t['price']:.6f}",
                               usd=f"{t['usd']:.2f}", fee=f"{t['fee']:.2f}"))
        units = {a: u for a, u in pf.units.items() if u}
        due = taxes.estimate([t for t in trades if t["bot"] == name], units, mid, now.date())
        row[name] = f"{eq:.2f}"
        state["bots"][name] = {
            "start": s.get("start", state["start"]), "last_day": date,
            "month": month if waits else date[:7],
            "cash": pf.cash, "units": units, "equity": round(eq, 2), "after_tax": round(eq - due, 2),
            "targets": {a: round(w, 4) for a, w in targets.items()},
            "weights": {a: round(u * mid[a] / eq, 4) for a, u in units.items()}}
    state["last_day"] = date
    state["last_run"] = now.isoformat(timespec="seconds")
    state["last_candle"] = dt.datetime.fromtimestamp((today - 1) * DAY, dt.timezone.utc).date().isoformat()
    state["problems"] = sorted({x for v in halted.values() for x in v})
    late = hours and now >= hours[1]
    state["note"] = "przebieg był po zamknięciu giełdy, więc portfele ETF dziś nie handlowały" if late else ""
    text = report.status(state, equity, trades)

    # Zapis. Stan na końcu: to on oznacza dzień jako wykonany.
    if not dry:
        for a, rows in closes.items():
            write(p("data", a + ".csv"), "".join(f"{t},{c}\n" for t, c in rows))
        write(p("paper", "trades.csv"), to_csv(TRADE_COLS, trades))
        write(p("paper", "equity.csv"), to_csv(["date", *BOTS], equity))
        write(p("paper", "wykres.svg"), report.chart(equity))
        write(p("STATUS.md"), text)
        write(p("paper", "state.json"), json.dumps(state, indent=1, ensure_ascii=False) + "\n")
    return dict(state, report=text)


DONE, FAILED, PARTIAL, WAITING = 0, 1, 2, 3      # kody wyjścia; Python sam zwraca 1 przy wyjątku


def main():
    ap = argparse.ArgumentParser(description="Dzienny przebieg testu na papierze")
    ap.add_argument("--dry-run", action="store_true", help="policz i pokaż, niczego nie zapisuj")
    args = ap.parse_args()
    out = step(dt.datetime.now(dt.timezone.utc), dry=args.dry_run)
    if out is None:
        print("Wszystko na dziś jest zrobione.")
        return DONE
    if "waiting" in out:
        print(f"Giełda jeszcze zamknięta, otwarcie {out['waiting']}. Czekam na kolejną próbę.")
        return WAITING
    print(out["report"])
    if out["problems"]:
        print("Część botów wstrzymana:", *out["problems"], sep="\n- ", file=sys.stderr)
        return PARTIAL       # wynik jest zapisany, ale automat ma podnieść alarm
    return DONE


if __name__ == "__main__":
    sys.exit(main())
