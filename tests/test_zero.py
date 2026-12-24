import csv
import datetime as dt
import json
import os
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from zero import market, paper  # noqa: E402
from zero.config import ASSETS, BASKET, BOTS, CAPITAL, CORE, FUNDS, TREND_V2  # noqa: E402
from zero.portfolio import Portfolio  # noqa: E402
from zero.strategy import trend  # noqa: E402
from zero.taxes import Taxes, estimate  # noqa: E402

UTC = dt.timezone.utc
FIRST = dt.datetime(2026, 12, 23, 15, 7, tzinfo=UTC)
DAY = 86400


class FakeKraken:
    """Udaje Krakena razem z tym, że oddaje tylko 720 ostatnich zamkniętych świec."""

    def __init__(self, days=420, seed=3):
        rnd = random.Random(seed)
        self.rows = {}
        for a in BASKET:
            rows = [r for r in paper.read_closes(os.path.join(ROOT, "data", a + ".csv"))
                    if r[0] < 1797984000]  # do 2026-12-22 włącznie
            for _ in range(days):
                rows.append((rows[-1][0] + DAY, rows[-1][1] * (1 + rnd.gauss(0.002, 0.03))))
            self.rows[a] = rows
        for a in FUNDS:
            rows = [(1797897600 - 400 * DAY, 100.0)]
            for _ in range(400 + days):
                rows.append((rows[-1][0] + DAY, rows[-1][1] * (1 + rnd.gauss(0.0004, 0.01))))
            self.rows[a] = rows
        self.now = FIRST

    def candles(self, a):
        today = int(self.now.timestamp()) // DAY * DAY
        return [r for r in self.rows[a] if r[0] < today][-720:]

    def quote(self, a):
        c = self.candles(a)[-1][1] * 1.001
        return c * 0.9995, c * 1.0005


@pytest.fixture
def world(tmp_path):
    os.makedirs(tmp_path / "data")
    for a in BASKET:
        rows = [r for r in paper.read_closes(os.path.join(ROOT, "data", a + ".csv")) if r[0] < 1797984000]
        (tmp_path / "data" / f"{a}.csv").write_text("".join(f"{t},{c}\n" for t, c in rows))
    return str(tmp_path), FakeKraken()


def go(root, api, days, start=FIRST):
    out = None
    for i in range(days):
        api.now = start + dt.timedelta(days=i)
        out = paper.step(api.now, root, api)
    return out


def table(root, name):
    with open(os.path.join(root, "paper", name)) as f:
        return list(csv.DictReader(f))


def test_forward_test_accumulates(world):
    """Błąd z v1: test codziennie zaczynał od zera, bo start był numerem wiersza."""
    root, api = world
    go(root, api, 40)
    eq = table(root, "equity.csv")
    assert len(eq) == 40
    for bot in ("trzymaj", "stale_45"):
        assert len({r[bot] for r in eq}) > 30
    assert json.load(open(os.path.join(root, "paper", "state.json")))["start"] == "2026-12-23"


def test_past_is_never_rewritten(world):
    root, api = world
    go(root, api, 20)
    trades, eq = table(root, "trades.csv"), table(root, "equity.csv")
    go(root, api, 20, FIRST + dt.timedelta(days=20))
    assert table(root, "trades.csv")[:len(trades)] == trades
    assert table(root, "equity.csv")[:20] == eq


def test_history_survives_kraken_window(world):
    root, api = world
    go(root, api, 30)
    rows = paper.read_closes(os.path.join(root, "data", "BTC.csv"))
    assert len(rows) == 749 and rows[0][0] == 1735776000


def test_ledger_reproduces_state(world):
    """Dziennik transakcji sam wystarcza do odtworzenia gotówki i pozycji (bez opłaty ETF)."""
    root, api = world
    state = go(root, api, 400)
    for name in ("trend_v2_kraken", "trend_v1"):
        cash, units = CAPITAL, {}
        for t in table(root, "trades.csv"):
            if t["bot"] == name:
                sign = 1 if t["side"] == "buy" else -1
                cash -= sign * float(t["usd"]) + float(t["fee"])
                units[t["asset"]] = units.get(t["asset"], 0) + sign * float(t["qty"])
        assert cash == pytest.approx(state["bots"][name]["cash"], abs=2)
        for a, u in state["bots"][name]["units"].items():
            assert units[a] == pytest.approx(u, abs=1e-5)


def test_second_run_same_day_does_nothing(world):
    root, api = world
    go(root, api, 3)
    before = open(os.path.join(root, "paper", "state.json")).read()
    assert paper.step(api.now + dt.timedelta(hours=3), root, api) is None
    assert open(os.path.join(root, "paper", "state.json")).read() == before


def test_missed_days_are_survivable(world):
    root, api = world
    go(root, api, 2)
    api.now = FIRST + dt.timedelta(days=9)
    paper.step(api.now, root, api)
    assert len(table(root, "equity.csv")) == 3


def snapshot(root):
    return {os.path.join(d, f): open(os.path.join(d, f)).read() for d, _, fs in os.walk(root) for f in fs}


def test_total_outage_changes_nothing(world):
    root, api = world
    go(root, api, 2)
    before = snapshot(root)
    api.now += dt.timedelta(days=1)

    def down(a):
        raise OSError("brak sieci")
    api.quote = down
    with pytest.raises(paper.DataError):
        paper.step(api.now, root, api)
    assert snapshot(root) == before


@pytest.mark.parametrize("fault", ["stale", "revised", "spread", "network"])
def test_one_bad_market_halts_only_its_bots_and_retry_catches_up(world, fault):
    root, api = world
    go(root, api, 2)
    api.now += dt.timedelta(days=1)
    good = api.candles, api.quote
    if fault == "stale":
        api.candles = lambda a: good[0](a)[:-1] if a == "LTC" else good[0](a)
    if fault == "revised":
        api.candles = lambda a: [(t, c * 1.1) for t, c in good[0](a)] if a == "LTC" else good[0](a)
    if fault == "spread":
        api.quote = lambda a: (1.0, 1e6) if a == "LTC" else good[1](a)
    if fault == "network":
        def flaky(a):
            if a == "LTC":
                raise OSError("brak sieci")
            return good[1](a)
        api.quote = flaky
    out = paper.step(api.now, root, api)
    row = table(root, "equity.csv")[-1]
    assert out["problems"] and row["trend_v1"] == "" and all(row[b] for b in BOTS if b != "trend_v1")
    assert "wstrzymana" in open(os.path.join(root, "STATUS.md")).read()
    # drugi przebieg tego samego dnia: nadrabia tylko wstrzymanego bota
    api.candles, api.quote = good
    api.now += dt.timedelta(hours=3)
    out = paper.step(api.now, root, api)
    again = table(root, "equity.csv")
    assert len(again) == 3 and again[-1]["trend_v1"] and not out["problems"]
    assert all(again[-1][b] == row[b] for b in BOTS if b != "trend_v1")


def test_dry_run_writes_nothing(world):
    root, api = world
    assert paper.step(api.now, root, api, dry=True)["report"].startswith("# Status")
    assert not os.path.exists(os.path.join(root, "paper"))


def test_etf_trades_only_in_market_hours(world):
    root, api = world
    go(root, api, 60)
    etf = {n for n, b in BOTS.items() if b["venue"] == "etf"}
    times = [dt.datetime.fromisoformat(t["time"]) for t in table(root, "trades.csv") if t["bot"] in etf]
    assert times and all(market.is_open(t) for t in times)


def test_weights_never_use_leverage_or_shorts():
    rnd = random.Random(5)
    for _ in range(200):
        hist = {a: [100.0] for a in BASKET}
        for a in BASKET:
            for _ in range(230):
                hist[a].append(hist[a][-1] * (1 + rnd.gauss(0, rnd.choice((0.005, 0.03, 0.08)))))
        hist.update({a: hist[b] for a, b in zip(FUNDS, BASKET)})
        for w in (b["fn"](hist) for b in BOTS.values()):
            assert all(x >= 0 for x in w.values()) and sum(w.values()) <= 1 + 1e-9


def test_trend_direction():
    up = [100 * 1.01 ** i for i in range(230)]
    assert trend({"BTC": up, "ETH": up[::-1]}, CORE, **TREND_V2)["BTC"] == pytest.approx(0.5)
    assert trend({"BTC": up, "ETH": up[::-1]}, CORE, **TREND_V2)["ETH"] == 0


def test_zero_target_closes_small_position():
    """W v1 resztki poniżej progu 5% zostawały na zawsze."""
    pf = Portfolio(9_800, {"LTC": 2.0})
    pf.rebalance({"LTC": 0.0}, {"LTC": 100.0}, band=0.05, fee=0.008)
    assert pf.units["LTC"] == 0 and pf.cash == pytest.approx(9_800 + 200 * 0.992)


def test_cash_never_negative():
    rnd = random.Random(9)
    pf, price = Portfolio(10_000), {a: 100.0 for a in CORE}
    for _ in range(2000):
        price = {a: p * (1 + rnd.gauss(0, 0.05)) for a, p in price.items()}
        x = rnd.random()
        before = pf.equity(price)
        tr = pf.rebalance({"BTC": x, "ETH": 1 - x}, price, 0.02, 0.008)
        assert pf.cash >= -1e-6
        assert pf.equity(price) == pytest.approx(before - sum(t["fee"] for t in tr))


def test_monthly_bots_trade_once_a_month(world):
    root, api = world
    go(root, api, 120)
    days = {}
    for t in table(root, "trades.csv"):
        if BOTS[t["bot"]].get("monthly"):
            days.setdefault((t["bot"], t["time"][:7]), set()).add(t["time"][:10])
    assert days and all(len(d) == 1 for d in days.values())


def test_new_bot_can_join_running_test(world, monkeypatch):
    root, api = world
    late = {"trend_5": BOTS["trend_5"]}
    monkeypatch.setattr(paper, "BOTS", {n: b for n, b in BOTS.items() if n not in late})
    go(root, api, 5)
    monkeypatch.setattr(paper, "BOTS", BOTS)
    out = go(root, api, 5, FIRST + dt.timedelta(days=5))
    assert out["bots"]["trend_5"]["start"] == "2026-12-28"
    eq = table(root, "equity.csv")
    assert eq[4]["trend_5"] == "" and eq[5]["trend_5"]


def test_paper_equals_backtest(world, monkeypatch):
    """Test na papierze i backtest muszą dać ten sam kapitał na tych samych danych."""
    sys.path.insert(0, os.path.join(ROOT, "research"))
    import lab
    root, api = world
    monkeypatch.setattr(paper, "KRAKEN_TIERS", ((0, lab.FEE),))
    # Notowanie w chwili przebiegu = zamknięcie bieżącego dnia, spread jak w backteście.
    close = {a: dict(api.rows[a]) for a in ASSETS}
    def quote(a):
        c = close[a][int(api.now.timestamp()) // DAY * DAY]
        return c * (1 - lab.SLIP), c * (1 + lab.SLIP)
    api.quote = quote
    go(root, api, 300)
    series = {a: {t // DAY: c for t, c in api.rows[a]} for a in CORE}
    s = int(FIRST.timestamp()) // DAY
    tgt = lab.targets(series, lambda h, d: trend(h, CORE, **TREND_V2), s, s + 299)
    curve = lab.run(series, tgt, s, s + 299, 0.10)["curve"]
    # backtest zapisuje kapitał przed transakcją, dziennik po niej: porównujemy po odjęciu kosztu
    cost = {}
    for t in table(root, "trades.csv"):
        if t["bot"] == "trend_v2_kraken":
            mid = close[t["asset"]][int(dt.datetime.fromisoformat(t["time"]).timestamp()) // DAY * DAY]
            slip = abs(float(t["price"]) - mid) * float(t["qty"])
            cost[t["time"][:10]] = cost.get(t["time"][:10], 0) + float(t["fee"]) + slip
    rows = table(root, "equity.csv")
    assert cost
    for r, c in zip(rows, curve):
        assert float(r["trend_v2_kraken"]) + cost.get(r["date"], 0) == pytest.approx(c * CAPITAL, rel=1e-5)


def test_audit_catches_bad_bookkeeping():
    pf = Portfolio(100.0)
    with pytest.raises(AssertionError):
        paper.audit("x", 100.0, 101.0, pf, [], {})


def test_taxes():
    t = Taxes(0.30, 0.20)
    t.buy("A", 10, 100, 0)
    t.sell("A", 5, 100, 100)          # zysk 50, krótki
    assert t.settle() == pytest.approx(15)
    t.sell("A", 5, 20, 500)           # strata 30, przechodzi na kolejny rok
    assert t.settle() == 0
    t.buy("A", 1, 10, 600)
    t.sell("A", 1, 50, 700)           # zysk 40 minus strata 30
    assert t.settle() == pytest.approx(3)
    buy = [{"time": "2027-01-05T15:07:00", "asset": "A", "side": "buy", "qty": "1", "usd": "100", "fee": "0"}]
    assert estimate(buy, {"A": 1.0}, {"A": 200.0}, dt.date(2027, 6, 1)) == pytest.approx(29)
    assert estimate(buy, {"A": 1.0}, {"A": 200.0}, dt.date(2028, 6, 1)) == pytest.approx(20)


def test_waits_for_the_open_then_runs_once(world):
    """Spóźnione zadanie z nocy nie może zużyć dnia, zanim giełda się otworzy."""
    root, api = world
    before = snapshot(root)
    for hour, minute in ((3, 47), (9, 17), (14, 29)):
        api.now = dt.datetime(2026, 12, 23, hour, minute, tzinfo=UTC)
        assert paper.step(api.now, root, api) == {"waiting": "2026-12-23T14:30+00:00"}
    assert snapshot(root) == before
    api.now = dt.datetime(2026, 12, 23, 14, 30, tzinfo=UTC)
    out = paper.step(api.now, root, api)
    assert out["bots"]["koszyk_5"]["units"] and not out["note"]
    after = snapshot(root)
    for hour in range(15, 24):
        assert paper.step(api.now.replace(hour=hour), root, api) is None
    assert snapshot(root) == after


def test_run_after_early_close_is_recorded_without_fund_trades(world):
    root, api = world
    api.now = dt.datetime(2026, 12, 24, 18, 5, tzinfo=UTC)      # Wigilia: sesja tylko do 18:00 UTC
    out = paper.step(api.now, root, api)
    assert not out["bots"]["koszyk_5"]["units"] and out["note"] and not out["problems"]
    assert out["bots"]["koszyk_5"]["month"] is None             # zakup zostaje na następną sesję
    api.now = dt.datetime(2026, 12, 28, 15, 0, tzinfo=UTC)
    out = paper.step(api.now, root, api)
    assert out["bots"]["koszyk_5"]["units"] and not out["note"]
    assert "pominięte: **3**" in out["report"]


def test_weekend_needs_no_open_market(world):
    root, api = world
    api.now = dt.datetime(2026, 12, 26, 9, 17, tzinfo=UTC)
    out = paper.step(api.now, root, api)
    assert out["last_day"] == "2026-12-26" and not out["note"]


def test_persistent_fault_does_not_rewrite_files(world):
    """Częste próby przy trwałej awarii nie mogą zasypać repo commitami."""
    root, api = world
    good = api.quote
    api.quote = lambda a: (1.0, 1e6) if a == "LTC" else good(a)
    paper.step(api.now, root, api)
    before = snapshot(root)
    for k in range(1, 4):
        with pytest.raises(paper.DataError):
            paper.step(api.now + dt.timedelta(minutes=30 * k), root, api)
    assert snapshot(root) == before


@pytest.mark.parametrize("result, code", [(None, 0), ({"waiting": "x"}, 3), ({"report": "", "problems": []}, 0),
                                          ({"report": "", "problems": ["LTC"]}, 2)])
def test_exit_codes(monkeypatch, result, code):
    monkeypatch.setattr(paper, "step", lambda *a, **k: result)
    monkeypatch.setattr(sys, "argv", ["paper"])
    assert paper.main() == code


def test_state_from_previous_version_is_accepted(world):
    """v2 nie zapisywała per bot daty, miesiąca ani wyniku po podatku."""
    root, api = world
    go(root, api, 3)
    path = os.path.join(root, "paper", "state.json")
    with open(path) as f:
        state = json.load(f)
    for b in state["bots"].values():
        for k in ("last_day", "month", "after_tax", "start"):
            del b[k]
    with open(path, "w") as f:
        json.dump(state, f)
    good = api.quote
    api.quote = lambda a: (1.0, 1e6) if a == "LTC" else good(a)
    api.now += dt.timedelta(days=1)
    out = paper.step(api.now, root, api)
    assert len(table(root, "equity.csv")) == 4 and out["bots"]["koszyk_5"]["last_day"] == "2026-12-26"
