"""Badanie według PROTOKOL_V3.md. Parametry jak w v2, nic nie jest tu dobierane."""
import random
from multi import *

START, END = day("2007-01-01"), day("2026-12-22")
SIG, VAL, SES = load(END)
RATE = cash_rates(END)
BAND = 0.2 / len(ALL)
MID = day("2017-01-01")


def monthly(T):
    """Cele z ostatniego dnia przed pierwszą sesją miesiąca obowiązują do następnego miesiąca."""
    out, first = {}, {}
    for d in SES:
        first.setdefault(iso(d)[:7], d - 1)
    marks = set(first.values())
    for d in sorted(T):
        if d in marks:
            out[d] = T[d]
    return out


def study(name, assets, start=START, end=END, crypto_from=None, month=False):
    cut = lambda a, s: {d: p for d, p in s.items() if a in TRAD or not crypto_from or d >= crypto_from - 201}
    sig, val = {a: cut(a, SIG[a]) for a in assets}, {a: cut(a, VAL[a]) for a in assets}
    band = 0.2 / len(assets)
    T = targets(sig, lambda h, d: trend(h, assets, **TREND_V2), start - 10, end)
    T = monthly(T) if month else T
    print(f"\n## {name}")
    go = lambda t, s=start, e=end, b=band, **k: simulate(val, SES, t, s, e, b, rates=RATE, **k)
    bot = go(T)
    C = constant(bot, val, start, end)
    for lab, s, e in (("całość", start, end), ("2007-2016", start, MID - 1), ("2017-2026", MID, end)):
        if s >= e or (lab != "całość" and s < start) or (start > START and lab != "całość"):
            continue
        r = go(T, s, e)
        print(line(f"bot, {lab}", r)); print(line(f"rywal, {lab}", go(C, s, e)))
    for lab, k in (("koszt 0,15%", dict(slip=0.0015)), ("sesję później", dict(lag=2)), ("po podatku", dict(tax=True))):
        print(line(f"bot, {lab}", go(T, **k))); print(line(f"rywal, {lab}", go(C, **k)))
    return T, C, bot, go(C), val, band


if __name__ == "__main__":
    T, C, bot, riv, val, band = study("Osiem rynków (hipoteza główna)", ALL)
    print("\nśrednie udziały:", {a: round(x, 3) for a, x in bot["avg"].items()})
    print("\nRok po roku: bot / rywal")
    for y in range(2007, 2027):
        i = [k for k, d in enumerate(bot["days"]) if iso(d)[:4] == str(y)]
        a, b = max(i[0] - 1, 0), i[-1]
        print(y, *(f"{(r['curve'][b] / r['curve'][a] - 1)*100:+6.1f}%" for r in (bot, riv)))
    corr = lambda a, b: (sum(x * y for x, y in zip(a, b)) / len(a) - sum(a) * sum(b) / len(a) ** 2)
    print("korelacja z SPY:", round((lambda s: corr(bot["ex"], s) / math.sqrt(corr(bot["ex"], bot["ex"]) * corr(s, s)))(
        [VAL["SPY"][b] / VAL["SPY"][a] - 1 for a, b in zip(bot["days"], bot["days"][1:])]), 2))

    print("\nTest losowego przesunięcia: te same sygnały w złym momencie, 500 prób")
    rnd, keys = random.Random(11), sorted(T)
    out = []
    for _ in range(500):
        t = {}
        k = rnd.randrange(250, len(keys) - 250)
        live = {a: [x for x in keys if x in val[a]] for a in ALL}
        for a in ALL:
            ks = live[a]
            j = k % len(ks)
            for x, y in zip(ks, ks[j:] + ks[:j]):
                t.setdefault(x, {})[a] = T[y].get(a, 0.0)
        for x in t:
            s = sum(t[x].values())
            if s > 1:
                t[x] = {a: w / s for a, w in t[x].items()}
        r = simulate(val, SES, t, START, END, band, rates=RATE)
        out.append((r["sharpe"], r["dd"]))
    sh = sorted(x[0] for x in out)
    print(f"bot {bot['sharpe']:.2f}, losowe: mediana {sh[250]:.2f}, 95. centyl {sh[475]:.2f}, "
          f"p = {(1 + sum(x >= bot['sharpe'] for x in sh)) / 501:.3f}; obsunięcie płytsze niż u bota: {sum(x[1] > bot['dd'] for x in out)/5:.0f}%")

    study("Tylko sześć rynków tradycyjnych", TRAD)
    study("Osiem rynków, krypto od 2014", ALL, crypto_from=day("2014-01-01"))
    study("Osiem rynków, krypto od 2018", ALL, crypto_from=day("2018-01-01"))
    study("ANEKS: osiem rynków, decyzja raz w miesiącu", ALL, month=True)
    study("ANEKS: raz w miesiącu, krypto od 2014", ALL, crypto_from=day("2014-01-01"), month=True)
    study("ANEKS: raz w miesiącu, krypto od 2018", ALL, crypto_from=day("2018-01-01"), month=True)
    study("ANEKS: raz w miesiącu, sześć rynków tradycyjnych", TRAD, month=True)
    five = ("SPY", "EFA", "GLD", "BTC", "ETH")
    study("ANEKS 2: pięć rynków na żywo, raz w miesiącu, krypto od 2014", five, crypto_from=day("2014-01-01"), month=True)
    study("ANEKS 2: pięć rynków na żywo, raz w miesiącu, krypto od 2018", five, crypto_from=day("2018-01-01"), month=True)
    study("Tylko BTC i ETH, prawdziwe ETF-y i odsetki, 2021-2026", tuple(CRYPTO), day("2021-01-01"))
