# LockedIn · przekazanie projektu

**Stan na piątek, 11 grudnia 2026.** Mamy działający solver, lokalny panel i pełną punktację w treningowym API. Jeśli otwierasz projekt po raz pierwszy, przeczytaj tę stronę, uruchom [README](README.md) i obejrzyj [przykład konfliktu](examples/conflict.json). Szczegóły wejścia i oceny są w [oryginalnej karcie PZPN](<pzpn2026/Hackathon PZPN 2026 – karta zadania dla uczestników.md>).

## Co rozwiązujemy

Telewizja ustala część meczów, czasami także gospodarza. Operator ligi ma wypełnić pozostałe miejsca, zachować ograniczenia i w razie konfliktu wskazać, które decyzje go powodują. Przykład z odprawy pokazuje, że poprawność pojedynczego wyboru TV nie wystarcza. Gdy trzy mecze zajmą sześć z ośmiu drużyn w pierwszej kolejce, jedyna wolna para musi się spotkać od razu. Jeśli zaplanowano ją na kolejkę piątą, terminarz nie istnieje.

| Wariant | Kolejki | Mecze | Po co go obsługujemy |
|---|---:|---:|---|
| 8 drużyn, jedna runda | 7 | 28 | Kwalifikacje i testy wielu reguł |
| 8 drużyn, dwie rundy | 14 | 56 | K1, odwrócenie gospodarzy i serie na styku rund |
| 16 drużyn, jedna runda | 15 | 120 | L1, L4, L5 zależnie od danych |
| 16 drużyn, dwie rundy | 30 | 240 | L2 i przykład w aplikacji |
| 7 drużyn z pauzami | 7 | 21 | [Dodatkowy wariant K4](examples/odd7.json) |

Zdjęcia odprawy mówią o pięciu regułach. Karta wyróżnia dodatkowo H1 dotyczące parzystości. Stosujemy pełną kartę. K4 ma wartość katalogową 10 pkt, lecz w tej edycji jest oznaczone „bez testów”. Dlatego obsługę lig nieparzystych traktujemy jako rozszerzenie bez automatycznych punktów.

## Co jest zrobione

| Obszar | Reguły | Wynik treningowy |
|---|---|---:|
| Kwalifikacje | H1–H6 | 5/5 |
| Druga runda | K1 | 10/10 |
| Jakość | K5, K6, K7, K8 | 30/30 |
| Dostępność, odległości, miasta i limit serii | K13–K18 | 45/45 |
| Wyjaśnianie konfliktów | K19, K20 | 25/25 |
| Liga 16 | L1, L2, L4, L5 | 45/45 |
| Aplikacja dla operatora | K31 | do 20 od jury |
| Kod i dokumentacja | K32 | do 10 od jury |

Zespół **LockedIn** zarejestrował pierwszą flagę o **20:13:30** czasu warszawskiego i ostatni brakujący wynik o **20:17:55**. [Raport z API](reports/LockedIn-API.json) obejmuje 5 testów bazowych i po 4 testy dla każdego z 17 warunków. O 20:18:23 na tablicy zajmowaliśmy 1. miejsce wśród 8 drużyn. To zapis historyczny. Punktacja testów ukrytych i jury pozostaje otwarta.

## Decyzje i pomysły

- **Model grafowy.** Kolor krawędzi oznacza kolejkę. Dopiero przypisanie gospodarzy pozwala zapisać bezpieczeństwo i serie. [Model CP-SAT](docs/ALGORYTM.md) rozwiązuje oba zadania wspólnie. Wykorzystujemy tę samą implementację dla 8 i 16 klubów.
- **Specjalizacja dla ośmiu drużyn.** Istnieje tylko 7 × 5 × 3 × 1 = 105 możliwych podziałów na cztery pary w jednej kolejce. Dla szesnastu to już 2 027 025. Rozważaliśmy generowanie całych kolejek i wybór przez exact cover. Przy obecnych wynikach zostawiliśmy ten wariant jako ewentualny niezależny tester małych lig.
- **Szybkie szukanie jakości.** Dla 16 drużyn bez rewanżów zaczynamy od 14 przerw, a potem badamy 16, 18 i kolejne wartości. Te liczby wynikają z własności grafu. Szczegóły i warunki stosowania są w opisie algorytmu.
- **AT-ILS i inne heurystyki.** [Prace o ITC2021](docs/Literatura.md) podpowiadają, jak poprawiać znany terminarz. U nas liczy się też dowód sprzeczności. CP-SAT pokrywa oba zastosowania. AT-ILS pozostaje pomysłem na dalszą optymalizację dużych instancji, jeżeli pomiary pokażą taką potrzebę.
- **Co widzi operator.** Sam numer reguły utrudnia rozmowę z nadawcą. Panel pokazuje konflikt i, jeśli znajdzie potwierdzony wariant, proponuje zmianę jednego wyboru TV. Operator sam zatwierdza zmianę. To ograniczona funkcja aplikacji. Pełne K21 wymagałoby optymalizacji liczby usuwanych warunków.
- **Wiarygodność.** Wyniki jawne i ich wzorce są w osobnych katalogach. Docker zawiera zależności, pakiet solvera, program startowy i walidator. Sprawdzamy [nowe przypadki oraz pełny przegląd małych lig](docs/TESTY.md).

## Co może zdecydować o wyniku końcowym

Po zamrożeniu programu jury ponownie sprawdza pięć prywatnych kwalifikacji. Pięć poprawnych daje pełny mnożnik. Cztery poprawne, w tym oba przypadki sprzeczne, dają 50%. Pozostałe układy dają zero. Mnożnik obejmuje również punkty za pokaz i kod. Fałszywa sprzeczność w przypadku wykonalnym ma dodatkową karę −1 w ocenianych warunkach.

W razie remisu kolejno decydują punkty automatyczne, K31, K32 i wcześniejsze zdobycie flagi. Karta przewiduje zamrożenie kodu w niedzielę 13 grudnia około południa. Warto mieć gotowy pokaz wcześniej i potwierdzić godzinę na miejscu.

### Kolejność dalszych prac

1. **Sprawdzić kontener** w konfiguracji z [README](README.md). Priorytetem są dostęp do pliku wejściowego, zapis jako UID 10000, start bez sieci i limit pamięci. Kod końcowy działa w świeżym procesie, a klient API miał już zaimportowane biblioteki.
2. **Przećwiczyć [pokaz](docs/DEMO.md)** z cudzym plikiem JSON. Zmierzyć przebieg do wyeksportowania CSV. Sprawdzić reakcję na konflikt, dla którego brakuje automatycznej propozycji.
3. **Poszerzyć testy** o mieszane konflikty z ograniczeniami stadionowymi, K16 i seriami przy rewanżach. Dla losowych lig 16 mierzyć osobno czas do pierwszego rozwiązania i czas poprawy jakości.
4. **Gdy zostanie czas**, rozważyć podgląd różnic przed zaakceptowaniem zmiany, ograniczenie liczby przestawionych meczów i drugą alternatywę naprawy. Na dziś solver ma prawo zmienić także inne nieustalone spotkania.
5. **Przed oddaniem** wykonać `python verify.py --full`, sprawdzić zgodność wyników w `results/` z oddawaną wersją i przygotować repo, wyniki jawne oraz prezentację. Karta przewiduje do 10 minut. Scenariusz w paczce ma krótszy wariant pięciominutowy.

## Granice wersji

`mode=in_season` zwraca `UNKNOWN`. Poza punktowanym zakresem i K4 nie deklarujemy obsługi całego katalogu. Maksimum z listy 37 pozycji nie jest maksimum tej edycji. Nie ma gwarancji osiągnięcia optimum w czasie dla każdej kombinacji ograniczeń. Zapisane 155/155 dotyczy oddzielnie zbioru jawnego i puli treningowej.

Zdjęcia z odprawy są w archiwum w `materialy-lokalne/slajdy/`. Git pomija je domyślnie, bo na zdjęciach widać osoby z sali. Repo można odtworzyć i przetestować bez tych zdjęć. Oryginalny pakiet organizatora w `pzpn2026/` pozostaje rozpakowany i niezmieniony.
