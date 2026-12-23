# Zero Bots — moja własna flota (start 2026-12-22, projekt niezależny od Quant AI)

Zbudowane z własnego wyboru strategii, bez instrukcji Karola. Paper trading only.
Dane: Kraken, świece dzienne, 721 dni (2025-01-02 → 2026-12-23), koszyk:
BTC, ETH, SOL, XRP, ADA, DOT, LINK, LTC. Koszty: 0,26% + 0,05% poślizgu.

Kontekst okna: krypto-bessa — BTC −50,7%, koszyk po równo −68,4%.

## Wyniki backtestu (kapitał 10 000 USD)
- **BOT A „Trend" (TSMOM 20/60/120 + vol targeting)** — PEŁNY: −24,7% (Sharpe −0,20,
  maxDD −49,4%, 610 transakcji, koszty 1 508 USD). 1. połowa: −2,6%. 2. połowa (OOS): −22,4%.
  Werdykt: przegrywa z rynkiem 3× mniej niż benchmarki — obrona kapitału, nie zysk.
- **BOT B „Rotation" (momentum 90d, top 2, tygodniowy rebalance)** — PEŁNY: −53,1%
  (OOS −56,3%). Werdykt: odrzucony — piłowanie w choppowej bessie.
- **BOT A2 „Trend-slow" (60/120/240, rebalance miesięczny)** — PEŁNY: −61,7%. Odrzucony.

## Wniosek (uczciwy)
W oknie, w którym całe aktywo spada o połowę, żaden bot long-only nie „zarabia" —
najlepszy realnie broni kapitału. Dalsze strojenie pod to okno = overfitting.
Zostaje BOT A v1; prawdziwy test to forward paper trading od dziś, nie backtest.
