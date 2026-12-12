# Generalizacja v28

Przed wygenerowaniem przypadków zamrożono solver-v28 (fbe19d2). Program dostawał tylko dane wejściowe w nowym katalogu. Generator tworzy kolejne skojarzenia w grafie pozostałych par, osobno rozwiązuje przydział gospodarzy i na tej podstawie wybiera ograniczenia. Nie używa konstrukcji kołowej solvera. Wszystkie przypadki są wykonalne.

Wyniki 40 osobnych lig są w generalization-v28.csv. Pierwsze osiem uruchomiono z limitem 20 s, pozostałe z limitem 4 s. Czas obejmuje uruchomienie interpretera i oczekiwanie na zatrzymanie procesu. Przy przerwaniu oceniano ostatni zapis. Pierwsze 32 próby sprawdzały listę meczów przy statusie FEASIBLE. W ostatnich ośmiu dodatkowo sprawdzono czas modyfikacji pliku oraz całą odpowiedź. To pomiar lokalny bez odtwarzania limitów pamięci i liczby rdzeni.

Kolumna cost podaje przerwy w K3 i K4 oraz zmiany w K23. W K4 przerwy nie wpływają na ocenę. Construction oznacza koszt wykonalnego planu generatora. Nie znamy optimum ani progów jury. Tych testów nie należy ponownie traktować jako niezależnej próby po wykorzystaniu ich do strojenia.

Polecenia dla kodu v28 z lokalnym pakietem PZPN

```bash
python verify_generalization.py
python verify_generalization.py --seed 98001 --count 3 --limit 4
python verify_generalization.py --seed 99000 --limit 4
python shuffle_tests.py pzpn2026 --seeds 1
```

Po zmianie nazw i kolejności w testach jawnych uzyskano pełną ocenę w 45 z 45 przypadków (ziarno 8917). Jest to sprawdzenie odporności na permutacje tych samych zadań.

Dodatkowe powtórzenia dwóch K3 przy limicie 20 s, kolejno ziarno, rozmiar, koszt konstrukcji oraz wynik z czasem i liczbą przerw

    98012 24 212 (18.858, 'PASS', 98)
    98015 20 314 (18.732, 'PASS', 160)
