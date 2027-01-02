# Zero Bots

Siedem portfeli po 10 000 USD ściga się **na papierze**, na żywych cenach. Kod używa tylko publicznego API bez kluczy, więc nie może złożyć prawdziwego zlecenia.

**Aktualny wynik: [STATUS.md](STATUS.md)** (powstaje po pierwszym dziennym przebiegu, potem odświeża się sam).

## Wniosek z badań

Najwięcej daje rozłożenie pieniędzy na różne rynki, a nie sprytny sygnał. Bot na trendzie zmniejsza największe spadki, ale po podatku zwykle zarabia mniej niż prosty, stały koszyk tych samych rynków.

| Lata i rynki | Portfel | Rocznie | Po podatku | Największy spadek |
|---|---|--:|--:|--:|
| 2007–2026, pięć rynków | Trend, raz w miesiącu | +13,6% | +10,5% | −25% |
| | **Stały koszyk** | +14,8% | **+12,5%** | −34% |
| 2007–2026, osiem rynków | Trend, codziennie | +10,3% | +7,8% | **−15%** |
| | Stały koszyk | +11,0% | +9,1% | −23% |
| 2021–2026, tylko BTC i ETH | Trend, codziennie | +17,3% | +12,2% | −40% |
| | Stałe 45% | +10,5% | +11,2%\* | −42% |

Wszystkie wiersze: koszt 0,05% na stronę, wykonanie na następnej sesji, odsetki od wolnej gotówki. BTC wchodzi do portfela w 2014 roku, ETH w 2016.

\* Wynik po podatku wyższy niż przed nim to przypadek: podatek przesunął terminy wyrównywania portfela. Pokazuje, że różnice rzędu 1–2 punktów rocznie są w granicach szumu.

## Czego te liczby nie obiecują

- **Krypto zawyża przeszłość.** Gdy BTC i ETH wchodzą dopiero w 2018 roku, stały koszyk pięciu rynków daje po podatku +7,1% rocznie zamiast +12,5%. Wzrosty z lat 2014–2017 raczej się nie powtórzą.
- **Główna hipoteza v3 nie przeszła.** [Protokół](research/PROTOKOL_V3.md) spisano przed liczeniem i wymagał czterech rzeczy. Trzy się udały, w tym test losowego momentu (p = 0,010). Czwarta nie: przy koszcie 0,15% przewaga trendu znika.
- **Wcześniejsza próba też nie przeszła.** Trend na BTC i ETH z prowizją Krakena 0,80% przegrał w latach 2021–2026 ze stałymi 45%.
- **Podatek to założenie:** 29% od zysków do roku i 20% od dłuższych. Nie uwzględnia sytuacji konkretnej osoby ani innych krajów.
- **Rynki wybrano dziś**, znając ich historię, więc przeszłe wyniki są raczej zawyżone.

## Kto się ściga

| Portfel | Zasada |
|---|---|
| Stały koszyk 5 rynków | po 12% w SPY, SCHF, GLD, BTC i ETH, reszta w gotówce; przegląd raz w miesiącu |
| Trend na 5 rynkach | te same rynki, udział zależny od trendu; przegląd raz w miesiącu |
| Stałe 45% w BTC i ETH | rywal dla trendu na krypto |
| Trend BTC i ETH, ETF | reguły v2 przy kosztach typowych dla ETF |
| Trend BTC i ETH, Kraken | te same reguły z prowizją Krakena |
| Kup i trzymaj BTC i ETH | punkt odniesienia |
| Stary bot A v1 | pierwotne reguły na 8 monetach |

**Sygnał trendu:** cena jest wyżej niż 20, 50, 100 i 200 dni temu. Każde „tak” daje ćwierć pozycji. Pozycja maleje, gdy roczna zmienność przekracza 50%. Nie ma dźwigni ani krótkich pozycji.

## Zasady oceny, ustalone przed startem

- Reguł w `zero/config.py` nie zmieniamy. Nowy pomysł to nowy portfel pod nową nazwą.
- Liczą się dwa pojedynki: „Trend na 5 rynkach” kontra „Stały koszyk” oraz „Trend BTC i ETH, ETF” kontra „Stałe 45%”.
- Trend wygrywa pojedynek po 12 miesiącach tylko wtedy, gdy ma lepszy wynik po podatku **i** mniejszy największy spadek. W każdym innym przypadku lepszy jest prosty rywal.
- Spadek trendu na 5 rynkach poniżej −35% albo trendu na BTC i ETH poniżej −50% oznacza jego porażkę od razu.
- Rok to mało, żeby cokolwiek udowodnić. To próg do dalszego testu, a nie do wpłacania pieniędzy.

## Jak to działa

- **Raz dziennie** GitHub Actions pobiera ceny, liczy decyzje i zapisuje wynik. W dni sesji dzieje się to po otwarciu giełdy w Nowym Jorku (8:30 rano czasu Chicago).
- **Próby co pół godziny.** GitHub potrafi spóźnić się z zadaniem o ponad 5 godzin, więc automat próbuje 28 razy na dobę. Pierwsza próba po otwarciu liczy dzień, pozostałe nic nie robią.
- **Kalendarz giełdy** ze świętami i skróconymi sesjami jest liczony z reguł. Zgadza się z oficjalnym kalendarzem NYSE na lata 2026–2028.
- **Gdy żadna próba nie trafi w godziny sesji**, dzień i tak zostaje zapisany, ale portfele ETF nie handlują. `STATUS.md` podaje wtedy powód oraz liczbę pominiętych dni.
- **Ceny:** publiczne API Krakena. SPY, SCHF i GLD to notowania tokenów śledzących te fundusze. W ostatnich miesiącach różniły się od funduszy zwykle o 0,1–0,4%.
- **Awaria jednego rynku** wstrzymuje tylko portfele, które go używają. Automat otwiera wtedy jedno zgłoszenie w zakładce Issues, próbuje dalej i sam je zamyka po udanym przebiegu.
- **Kontrola księgowa** po każdym dniu: kapitał może zmienić się w chwili handlu tylko o koszt transakcji. Niezgodność przerywa przebieg bez zapisu.
- **Backtest i test na papierze** używają tego samego kodu, a test automatyczny pilnuje, żeby dawały ten sam wynik.

Uproszczenia: ETF kosztuje 0,05% na stronę i 0,25% rocznie, gotówka w portfelach ETF zarabia stałe 4%, a dywidendy nie są doliczane osobno.

## Uruchamianie

```bash
python -m zero.paper --dry-run     # policz na żywych danych, niczego nie zapisuj
python -m zero.paper               # dzienny przebieg
python -m pytest -q tests          # wymaga: pip install pytest

python research/fetch_history.py   # długa historia krypto
python research/study_dev.py       # wybór reguł, 2014-2020
python research/study_holdout.py   # sprawdzenie, 2021-2026
python research/study_costs.py     # koszty i inne monety
```

`research/study_v3.py` wymaga dodatkowo plików `etf_*.csv` (data, cena, cena z dywidendami) i `DTB3.csv` w `research/history/`. Pochodzą z Tiingo i FRED i nie są częścią repo ze względu na licencje. Wyniki wszystkich badań leżą w `research/wyniki_*.txt`.

Dane krypto: [Coin Metrics Community Data](https://github.com/coinmetrics/data) (CC BY-NC 4.0), od 2025 roku świece Krakena z `data/`. Pierwotny kod v1 jest w historii gita (commit `3eafd5c`).

To projekt badawczy, nie porada inwestycyjna.
