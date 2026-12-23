# Protokół badania v3 (spisany przed policzeniem wyników)

**Hipoteza.** Reguły Trend v2 bez żadnej zmiany parametrów działają lepiej, gdy obejmują kilka rynków, które nie chodzą razem.

**Rynki.** Szeroki, podręcznikowy zestaw, wybrany bez patrzenia na wyniki: SPY (akcje USA), EFA (akcje reszty świata), IEF (obligacje), GLD (złoto), DBC (surowce), VNQ (nieruchomości), BTC i ETH. Każdy dostępny rynek dostaje równy udział.

**Reguły.** Funkcja `trend` i parametry `TREND_V2` bez zmian (dni kalendarzowe). Próg handlu to 20% udziału jednego rynku, dokładnie tak jak w v2 (0,10 przy udziale 0,50).

**Dlaczego to jest próba poza okresem wyboru.** Parametry wybrano na BTC i ETH z lat 2014-2020. Żaden z sześciu tradycyjnych rynków nie był wtedy oglądany.

**Realizm.**
- sygnał z zamknięcia, wykonanie na zamknięciu następnej sesji, 0,05% na stronę;
- BTC i ETH: spot minus 0,25% rocznie, a od debiutu IBIT i ETHA prawdziwe notowania tych funduszy;
- gotówka zarabia rentowność trzymiesięcznych bonów skarbowych minus 0,25%, u wszystkich tak samo;
- sygnał z ceny bez dywidend, wynik portfela z dywidendami;
- wariant po podatku: 29% od zysków do roku, 20% od dłuższych, straty przechodzą na kolejne lata (uproszczenie).

**Rywal.** Te same rynki, stałe udziały o tej samej średniej ekspozycji, co ma bot.

**Kryteria sukcesu (muszą być spełnione wszystkie), okres 2007-2026:**
1. wyższy Sharpe niż rywal, także osobno w latach 2007-2016 i 2017-2026;
2. mniejsze największe obsunięcie niż rywal;
3. test losowego przesunięcia sygnału w czasie: p < 0,05;
4. przewaga zostaje przy koszcie 0,15% na stronę i przy opóźnieniu o kolejną sesję.

Raportujemy wynik niezależnie od tego, jaki będzie. Parametrów po policzeniu nie zmieniamy.

---

## Aneks (spisany po wyniku głównym, przed policzeniem tego wariantu)

Wynik główny spełnił kryteria 1-3, ale nie 4: przy koszcie 0,15% przewaga znika, a po podatku Sharpe jest niższy niż u rywala. Powodem jest około 395 drobnych transakcji rocznie.

**Jedna próba eksploracyjna:** te same reguły, ale decyzja tylko na pierwszej sesji miesiąca, jak w klasycznych opisach podążania za trendem. Innych częstotliwości nie sprawdzamy. To druga próba na tych samych danych, więc jej wynik jest słabszym dowodem niż główny.

**Dodatkowa kontrola dla obu wariantów:** krypto dopiero od 2014 i od 2018 roku, bo zyski BTC z lat 2010-2013 były w praktyce nieosiągalne.

## Aneks 2 (spisany przed policzeniem)

Do testu na żywo potrzebne jest darmowe, oficjalne źródło cen bez klucza. Kraken podaje je dla tokenów SPY, GLD i SCHF (akcje rozwiniętych krajów poza USA) oraz dla BTC i ETH. Dla IEF, DBC i VNQ takiego źródła nie znalazłem.

**Zestaw na żywo:** SPY, SCHF, GLD, BTC, ETH, decyzja raz w miesiącu, próg 0,04 (20% udziału). O składzie zdecydowała dostępność danych, a nie wynik. W historii SCHF zastępuje EFA, który ma dłuższe notowania. Liczymy raz i raportujemy bez względu na wynik. Rywal na żywo ma stałe 60% ekspozycji, czyli po 12% na rynek.
