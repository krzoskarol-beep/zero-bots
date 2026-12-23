# Zero Bots

Flota botów krypto testowana **na papierze**, na prawdziwych cenach z Krakena. Kod używa tylko publicznego API bez kluczy, więc nie może złożyć prawdziwego zlecenia.

**Aktualny wynik: [STATUS.md](STATUS.md)** (powstaje po pierwszym dziennym przebiegu, potem odświeża się sam około 15:07 UTC).

## Wniosek z badań

Sygnał trendu na BTC i ETH wygląda obiecująco, ale prowizja Krakena 0,80% zjada całą przewagę. Te same reguły przy kosztach typowych dla ETF wypadają lepiej od prostego trzymania. To hipoteza do sprawdzenia na żywo, a nie dowód.

Lata 2021–2026, wykonanie dzień po sygnale:

| Wariant | Rocznie | Sharpe | Największe obsunięcie |
|---|--:|--:|--:|
| **Trend v2, koszty ETF** | +18,9% | 0,73 | −40% |
| Stałe 45% w BTC i ETH, koszty ETF | +11,2% | 0,52 | −45% |
| Kup i trzymaj BTC i ETH, koszty ETF | +10,8% | 0,49 | −78% |
| Trend v2, Kraken 0,80% | +7,1% | 0,38 | −47% |
| Bot A v1, Kraken 0,80%, 7 monet | −4,0% | 0,18 | −82% |

## Co osłabia ten wynik

- **Pierwsza próba się nie udała.** Reguły v2 wybrano na latach 2014–2020 i zamrożono w commicie, zanim policzono lata 2021–2026. Z prowizją Krakena przegrały ze stałą ekspozycją 45%. Wariant ETF powstał dopiero po tym wyniku. Parametry się nie zmieniły, zmieniły się koszty.
- **Przewaga nie jest statystycznie pewna.** Różnica Sharpe wobec stałej ekspozycji to +0,21, a 90% przedział sięga od −0,20 do +0,62.
- **Koszty ETF to model:** cena spot, 0,05% na stronę i 0,25% opłaty rocznie. ETF-y na BTC działają od 2024 roku, więc wcześniejsze lata są hipotetyczne. Podatków nie ma w żadnym wariancie, a przy około 80 transakcjach rocznie mają znaczenie.
- **Na innych monetach** sam sygnał bez dużych kosztów wypadł lepiej w 19 z 25 przypadków, z małą medianą różnicy (+0,09 Sharpe). Monety chodzą razem, więc to nie jest 25 niezależnych prób.

## Reguły Trend v2

1. BTC i ETH mają po połowie kapitału. Niewykorzystana część zostaje w gotówce.
2. Bot sprawdza, czy cena jest wyżej niż 20, 50, 100 i 200 dni temu. Każde „tak” daje ćwierć pozycji.
3. Pozycja maleje, gdy roczna zmienność z 30 dni przekracza 50%.
4. Handel następuje tylko przy odchyłce ponad 10 punktów procentowych kapitału albo gdy sygnał spada do zera.
5. Nie ma dźwigni ani krótkich pozycji.

## Zasady oceny, ustalone przed startem

- Reguł w `zero/config.py` nie zmieniamy. Nowy pomysł to nowy bot pod nową nazwą.
- Pierwsza ocena następuje po 12 miesiącach. Główny kandydat musi mieć lepszy wynik **i** mniejsze obsunięcie niż „Stałe 45%”.
- Obsunięcie kandydata poniżej −50% oznacza porażkę bez czekania na koniec roku.
- Rok to mało. W danych historycznych kandydat wygrywał z rywalem w 68% okien rocznych i w 81% dwuletnich, więc jeden dobry rok niczego nie przesądza.

## Co naprawiono po v1

- Test startował co dzień od zera, bo początek był numerem wiersza, a Kraken oddaje tylko 720 ostatnich świec. Teraz stan jest przyrostowy, a historia tylko dopisywana.
- Prowizja 0,26% została zastąpiona cennikiem Kraken Pro z grudnia 2026, zależnym od obrotu.
- Backtest i test na papierze używają jednej implementacji strategii i księgowości.
- Złe dane (stara świeca, dziura, dziwne notowanie, brak sieci) zatrzymują przebieg bez zmiany stanu.

Bot A v1 nadal biegnie ze starymi regułami, dla porównania. Jego pierwotny kod jest w historii gita (commit `3eafd5c`).

## Uruchamianie

```bash
python -m zero.paper --dry-run     # policz na żywych danych, niczego nie zapisuj
python -m zero.paper               # dzienny przebieg (drugi raz tego samego dnia nic nie robi)
python -m pytest -q tests          # wymaga: pip install pytest

python research/fetch_history.py   # długa historia cen, potem:
python research/study_dev.py       # wybór reguł, 2014-2020
python research/study_holdout.py   # sprawdzenie, 2021-2026
python research/study_costs.py     # koszty i inne monety
```

Codzienny przebieg robi GitHub Actions (`.github/workflows/zero.yml`). Harmonogram działa dopiero z gałęzi `main`. Lista świąt giełdowych w `zero/paper.py` kończy się na 2027 roku.

Dane historyczne: [Coin Metrics Community Data](https://github.com/coinmetrics/data) (CC BY-NC 4.0), pobierane skryptem, nie są częścią repo. Od 2025 roku świece Krakena z `data/`.

To projekt badawczy, nie porada inwestycyjna.
