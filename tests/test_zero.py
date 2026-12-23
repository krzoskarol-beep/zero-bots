import csv
import datetime as dt
import json
import os
import random
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from zero import paper  # noqa: E402
from zero.config import BASKET, BOTS, CAPITAL, CORE, TREND_V2  # noqa: E402
from zero.portfolio import Portfolio  # noqa: E402
from zero.strategy import trend, trend_v1  # noqa: E402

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


@pytest.mark.parametrize("fault", ["stale", "revised", "spread", "network"])
def test_bad_data_changes_nothing(world, fault):
    root, api = world
    go(root, api, 2)
    snap = {f: open(os.path.join(d, f)).read() for d, _, fs in os.walk(root) for f in fs}
    api.now += dt.timedelta(days=1)
    candles, quote = api.candles, api.quote
    if fault == "stale":
        api.candles = lambda a: candles(a)[:-1] if a == "LTC" else candles(a)
    if fault == "revised":
        api.candles = lambda a: [(t, c * 1.1) for t, c in candles(a)] if a == "LTC" else candles(a)
    if fault == "spread":
        api.quote = lambda a: (1.0, 1e6) if a == "LTC" else quote(a)
    if fault == "network":
        def api_down(a):
            raise OSError("brak sieci")
        api.quote = api_down
    with pytest.raises((paper.DataError, OSError)):
        paper.step(api.now, root, api)
    assert {f: open(os.path.join(d, f)).read() for d, _, fs in os.walk(root) for f in fs} == snap


def test_dry_run_writes_nothing(world):
    root, api = world
    assert paper.step(api.now, root, api, dry=True)["report"].startswith("# Status")
    assert not os.path.exists(os.path.join(root, "paper"))


def test_etf_trades_only_in_market_hours(world):
    root, api = world
    go(root, api, 60)
    etf = {n for n, b in BOTS.items() if b["venue"] == "etf"}
    times = [dt.datetime.fromisoformat(t["time"]) for t in table(root, "trades.csv") if t["bot"] in etf]
    assert times and all(paper.market_open(t) for t in times)
    assert not paper.market_open(dt.datetime(2026, 12, 25, 16, tzinfo=UTC))   # święto
    assert not paper.market_open(dt.datetime(2026, 12, 26, 16, tzinfo=UTC))   # sobota
    assert not paper.market_open(dt.datetime(2026, 12, 23, 2, tzinfo=UTC))    # noc


def test_weights_never_use_leverage_or_shorts():
    rnd = random.Random(5)
    for _ in range(200):
        hist = {a: [100.0] for a in BASKET}
        for a in BASKET:
            for _ in range(230):
                hist[a].append(hist[a][-1] * (1 + rnd.gauss(0, rnd.choice((0.005, 0.03, 0.08)))))
        for w in (trend(hist, CORE, **TREND_V2), trend_v1(hist, BASKET)):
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
