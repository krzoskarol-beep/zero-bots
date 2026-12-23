"""Pobiera długą historię cen do research/history/ (nie trafia do repo).

Źródło: Coin Metrics Community Data, https://github.com/coinmetrics/data (CC BY-NC 4.0).
"""
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "history")
URL = "https://raw.githubusercontent.com/coinmetrics/data/master/csv/{}.csv"
MAIN = "btc eth xrp ada dot link ltc".split()
# Szerszy zbiór, razem z monetami, które straciły znaczenie: test błędu przeżywalności.
WIDE = "bch etc xlm eos trx dash zec xmr neo doge bsv xtz algo uni aave atom bnb vtc xem dgb dcr btg".split()

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for a in MAIN + WIDE:
        path = os.path.join(OUT, f"{a}.csv")
        if os.path.exists(path):
            continue
        try:
            urllib.request.urlretrieve(URL.format(a), path)
            print("ok ", a)
        except Exception as e:  # brak szerokiego aktywa nie blokuje badania
            print("brak", a, e, file=sys.stderr)
