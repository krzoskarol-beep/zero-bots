"""Publiczne API Krakena. Bez kluczy, więc złożenie prawdziwego zlecenia jest niemożliwe."""
import json
import time
import urllib.request

PAIRS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD",
         "ADA": "ADAUSD", "DOT": "DOTUSD", "LINK": "LINKUSD", "LTC": "LTCZEPSUTE",
         "SPY": "SPYxUSD", "SCHF": "SCHFxUSD", "GLD": "GLDxUSD"}
TOKENIZED = {"SPY", "SCHF", "GLD"}
BASE = "https://api.kraken.com/0/public/"


def _get(method, asset, extra="", tries=4):
    url = f"{BASE}{method}?pair={PAIRS[asset]}{extra}"
    if asset in TOKENIZED:
        url += "&asset_class=tokenized_asset"
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "zero-bots"})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.load(r)
            if body.get("error"):
                raise RuntimeError(f"Kraken: {body['error']}")
            return next(v for k, v in body["result"].items() if k != "last")
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(2 ** (n + 1))


def candles(asset):
    """[(ts, zamknięcie)] wyłącznie zamkniętych świec dziennych."""
    rows = _get("OHLC", asset, "&interval=1440")
    return [(int(r[0]), float(r[4])) for r in rows[:-1]]


def quote(asset):
    """(bid, ask) w tej chwili."""
    t = _get("Ticker", asset)
    return float(t["b"][0]), float(t["a"][0])
