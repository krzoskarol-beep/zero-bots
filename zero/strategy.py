"""Strategie Zero Bots. Czyste funkcje: historia zamknięć -> docelowe wagi portfela.

Ten sam kod liczy backtest (research/) i codzienny test na papierze (zero/paper.py),
więc obie części nie mogą się rozjechać.

`hist` to słownik {aktywo: [zamknięcia dzienne, najstarsze pierwsze]}. Funkcja widzi
wyłącznie to, co dostanie, więc zajrzenie w przyszłość jest niemożliwe z konstrukcji.
"""
import math

YEAR = 365


def momentum_votes(closes, horizons):
    """Odsetek horyzontów (0..1), na których cena jest wyżej niż n dni temu."""
    last = closes[-1]
    return sum(last > closes[-1 - n] for n in horizons) / len(horizons)


def realized_vol(closes, n):
    """Roczna zmienność z ostatnich n dziennych zwrotów."""
    window = closes[-n - 1:]
    rets = [b / a - 1.0 for a, b in zip(window, window[1:])]
    mean = sum(rets) / len(rets)
    return math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets)) * math.sqrt(YEAR)


def trend(hist, assets, horizons, target_vol, vol_days=30):
    """Trend + stały budżet ryzyka. Każde aktywo ma równy udział 1/N; niewykorzystany
    udział zostaje w gotówce. Bez dźwigni i bez krótkich pozycji."""
    need = max(max(horizons), vol_days) + 1
    ready = [a for a in assets if len(hist.get(a, ())) >= need]
    weights = {a: 0.0 for a in assets}
    for a in ready:
        vol = realized_vol(hist[a], vol_days)
        size = min(1.0, target_vol / vol) if vol > 0 else 0.0
        weights[a] = momentum_votes(hist[a], horizons) * size / len(ready)
    return weights


def trend_v1(hist, assets):
    """Bot A v1 z pierwszej wersji repo, reguły bez zmian (20/60/120, 2% dziennie)."""
    weights = {}
    for a in assets:
        if len(hist.get(a, ())) < 121:
            weights[a] = 0.0
            continue
        vol = realized_vol(hist[a], 20) / math.sqrt(YEAR)
        size = min(1.0, 0.02 / vol) if vol > 0 else 0.0
        weights[a] = momentum_votes(hist[a], (20, 60, 120)) * size / len(assets) * 3
    total = sum(weights.values())
    return {a: w / total for a, w in weights.items()} if total > 1 else weights


def hold(hist, assets):
    """Kup i trzymaj po równo (punkt odniesienia)."""
    return {a: 1.0 / len(assets) for a in assets}


def fixed(assets, exposure):
    """Stały udział: `exposure` podzielone po równo, reszta w gotówce."""
    return {a: exposure / len(assets) for a in assets}
