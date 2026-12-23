"""STATUS.md i wykres dla ludzi."""
from .config import BOTS, CAPITAL

COLORS = {"trend_v2_etf": "#0b7a75", "stale_45": "#d1762b", "trzymaj": "#8a8f98",
          "trend_v2_kraken": "#5b7fd1", "trend_v1": "#b04a5a"}


def usd(x):
    return f"{x:,.0f}".replace(",", " ")


def pct(x):
    return f"{x * 100:+.1f}%".replace(".", ",").replace("-", "−")


def drawdown(values):
    peak, worst = CAPITAL, 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def mix(weights):
    text = ", ".join(f"{a} {w * 100:.0f}%" for a, w in sorted(weights.items(), key=lambda x: -x[1]) if w > 0.0005)
    return text or "gotówka"


def status(state, equity, trades):
    out = ["# Status testu na papierze", "",
           f"Start: **{state['start']}** · ostatni przebieg: **{state['last_day']}** · dni: **{len(equity)}**", "",
           "| Bot | Kapitał USD | Wynik | Największe obsunięcie | Transakcje | Koszty USD | Teraz trzyma |",
           "|---|--:|--:|--:|--:|--:|---|"]
    for name, bot in BOTS.items():
        s, own = state["bots"][name], [t for t in trades if t["bot"] == name]
        curve = [float(r[name]) for r in equity]
        out.append(f"| {bot['opis']} | {usd(s['equity'])} | {pct(s['equity'] / CAPITAL - 1)} | {pct(drawdown(curve))} "
                   f"| {len(own)} | {usd(sum(float(t['fee']) for t in own))} | {mix(s['weights'])} |")
    main = state["bots"]["trend_v2_etf"]
    out += ["", f"Sygnał głównego kandydata z zamknięcia {state['last_candle']}: **{mix(main['targets'])}**. "
            "Bot handluje dopiero, gdy odchyłka od celu przekroczy 10 punktów procentowych kapitału.", "",
            "![Kapitał w czasie](paper/wykres.svg)", "",
            "Koszty ETF są ukryte w cenie (0,05% na stronę) i opłacie funduszu, dlatego kolumna kosztów pokazuje tam zero.", "",
            "To symulacja. Zasady oceny są w [README](README.md).", ""]
    return "\n".join(out)


def chart(equity, w=720, h=360):
    left, right, top, bottom = 60, 12, 14, 84
    data = {n: [float(r[n]) for r in equity] for n in BOTS}
    vals = [CAPITAL] + [v for c in data.values() for v in c]
    lo, hi = min(vals), max(vals)
    pad = max((hi - lo) * 0.08, 100)
    lo, hi, n = lo - pad, hi + pad, len(equity)
    x = lambda i: left + (w - left - right) * (i / (n - 1) if n > 1 else 0.5)
    y = lambda v: top + (h - top - bottom) * (hi - v) / (hi - lo)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="13">',
           f'<rect width="{w}" height="{h}" fill="#ffffff"/>']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        out.append(f'<line x1="{left}" x2="{w-right}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e6e8eb"/>'
                   f'<text x="{left-8}" y="{y(v)+4:.1f}" text-anchor="end" fill="#555">{usd(v)}</text>')
    out.append(f'<text x="{left}" y="{h-bottom+20}" fill="#555">{equity[0]["date"]}</text>'
               f'<text x="{w-right}" y="{h-bottom+20}" text-anchor="end" fill="#555">{equity[-1]["date"]}</text>')
    for name in reversed(BOTS):
        c = data[name]
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(c))
        thick = 3 if name == "trend_v2_etf" else 1.6
        out.append(f'<polyline points="{pts}" fill="none" stroke="{COLORS[name]}" stroke-width="{thick}"/>'
                   f'<circle cx="{x(n-1):.1f}" cy="{y(c[-1]):.1f}" r="3.5" fill="{COLORS[name]}"/>')
    for i, name in enumerate(BOTS):
        lx, ly = left + (i % 2) * 330, h - 46 + (i // 2) * 18
        out.append(f'<rect x="{lx}" y="{ly-9}" width="12" height="10" fill="{COLORS[name]}"/>'
                   f'<text x="{lx+18}" y="{ly}" fill="#222">{BOTS[name]["opis"]}</text>')
    return "\n".join(out + ["</svg>"]) + "\n"
