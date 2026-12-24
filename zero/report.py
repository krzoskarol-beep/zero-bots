"""STATUS.md i wykres dla ludzi."""
import datetime as dt

from .config import BOTS, CAPITAL, DUELS

COLORS = {"koszyk_5": "#0b7a75", "trend_5": "#d1762b", "stale_45": "#5b7fd1", "trend_v2_etf": "#7d4fb0",
          "trend_v2_kraken": "#c9a227", "trzymaj": "#8a8f98", "trend_v1": "#b04a5a"}


def usd(x):
    return f"{x:,.0f}".replace(",", " ")


def pct(x):
    x = 0.0 if abs(x) < 0.0005 else x
    return f"{x * 100:+.1f}%".replace(".", ",").replace("-", "−")


def values(equity, name):
    return [float(r[name]) for r in equity if r.get(name)]


def drawdown(curve):
    peak, worst = CAPITAL, 0.0
    for v in curve:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def mix(weights):
    text = ", ".join(f"{a} {w * 100:.0f}%" for a, w in sorted(weights.items(), key=lambda x: -x[1]) if w > 0.0005)
    return text or "gotówka"


def missed(equity):
    """Ile dni kalendarzowych wypadło między pierwszym a ostatnim przebiegiem."""
    first, last = (dt.date.fromisoformat(equity[i]["date"]) for i in (0, -1))
    return (last - first).days + 1 - len(equity)


def after(bot):
    return bot.get("after_tax", bot["equity"])


def status(state, equity, trades):
    ran = {n: b for n, b in state["bots"].items() if n in BOTS}
    out = ["# Status testu na papierze", "",
           f"Start: **{state['start']}** · ostatni przebieg: **{state['last_day']}** · dni: **{len(equity)}** · pominięte: **{missed(equity)}**", ""]
    if state.get("problems"):
        out += ["> **Uwaga, część botów jest dziś wstrzymana:** " + "; ".join(state["problems"]), ""]
    if state.get("note"):
        out += [f"> Uwaga: {state['note']}.", ""]
    out += ["| Bot | Wynik | Po podatku* | Największy spadek | Kapitał USD | Transakcje | Teraz trzyma |",
            "|---|--:|--:|--:|--:|--:|---|"]
    for name, s in sorted(ran.items(), key=lambda x: -x[1]["equity"]):
        n = sum(t["bot"] == name for t in trades)
        out.append(f"| {BOTS[name]['opis']} | {pct(s['equity'] / CAPITAL - 1)} | {pct(after(s) / CAPITAL - 1)} "
                   f"| {pct(drawdown(values(equity, name)))} | {usd(s['equity'])} | {n} | {mix(s['weights'])} |")
    out += ["", "## Pojedynki", ""]
    for bot, rival in DUELS:
        if bot in ran and rival in ran:
            gap = (after(ran[bot]) - after(ran[rival])) / CAPITAL
            dd = [drawdown(values(equity, n)) for n in (bot, rival)]
            out.append(f"- **{BOTS[bot]['opis']}** kontra **{BOTS[rival]['opis']}**: różnica po podatku {pct(gap)}, "
                       f"największy spadek {pct(dd[0])} wobec {pct(dd[1])}.")
    out += ["", "![Kapitał w czasie](paper/wykres.svg)", "",
            "*Szacunek, gdyby dziś wszystko sprzedać: 29% od zysków do roku, 20% od dłuższych.", "",
            "To symulacja bez prawdziwych pieniędzy. Zasady oceny są w [README](README.md).", ""]
    return "\n".join(out)


def chart(equity, w=720, h=400):
    left, right, top, bottom = 60, 12, 14, 120
    data = {n: [(i, float(r[n])) for i, r in enumerate(equity) if r.get(n)] for n in BOTS}
    vals = [CAPITAL] + [v for c in data.values() for _, v in c]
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
        if not c:
            continue
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in c)
        thick = 3 if name in DUELS[0] else 1.5
        out.append(f'<polyline points="{pts}" fill="none" stroke="{COLORS[name]}" stroke-width="{thick}"/>'
                   f'<circle cx="{x(c[-1][0]):.1f}" cy="{y(c[-1][1]):.1f}" r="3.5" fill="{COLORS[name]}"/>')
    for i, name in enumerate(BOTS):
        lx, ly = left + (i % 2) * 330, h - 78 + (i // 2) * 20
        out.append(f'<rect x="{lx}" y="{ly-10}" width="12" height="12" fill="{COLORS[name]}"/>'
                   f'<text x="{lx+18}" y="{ly}" fill="#222">{BOTS[name]["opis"]}</text>')
    return "\n".join(out + ["</svg>"]) + "\n"
