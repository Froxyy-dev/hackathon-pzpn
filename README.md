# Kolejka · LockedIn

Solver terminarza piłkarskiego dla hackathonu PZPN 2026. Kod programu i pliki do budowy obrazu są w katalogu [LockedIn-PZPN-repo](LockedIn-PZPN-repo/).

## Uruchomienie

Z głównego katalogu repozytorium, w Pythonie 3.12 na Linuksie lub macOS

```bash
cd LockedIn-PZPN-repo
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python solver.py --input examples/base.json --output out/base.json
python check.py examples/base.json out/base.json
```

Działanie lokalne nie wymaga klucza API. Pakiety organizatora i pliki .env pozostają poza historią Git.

## Bezpieczny powrót do wcześniejszej wersji

W głównym katalogu repozytorium wyświetl wersje i otwórz wybrany tag w osobnym katalogu. Bieżące pliki pozostaną bez zmian.

```bash
git fetch origin --tags
git tag --list
git worktree add --detach ../pzpn-backup solver-v4
```

Wersję otworzysz w `../pzpn-backup/LockedIn-PZPN-repo`. Jeśli chcesz ją dalej rozwijać, w nowym katalogu wykonaj `git switch -c rozwoj-z-v4`.

## Zapisane wersje

| Tag | Zakres | Walidacja lokalna |
|---|---|---|
| `solver-v1` | Solver i przykłady przed wydzieleniem wyboru gospodarzy K23 | 45/45, 195/195 pkt |
| `solver-v2` | Wczesny zapis planu K23 po rozwiązaniu mniejszego modelu gospodarzy | 45/45, 195/195 pkt |
| `kolejka-v2` | Pełny projekt z panelem, prezentacją i kodem solver-v2 | 45/45, 195/195 pkt |
| `solver-v3` | Pełny projekt z szybszym wyszukiwaniem dla nieparzystych lig K4 | 45/45, 195/195 pkt |
| `solver-v4` | Wykrywanie sprzecznych pauz w K4 przed uruchomieniem CP-SAT | 45/45, 195/195 pkt |
| `solver-v5` | Dodatkowa próba CP-SAT z limitami przerw dla części klubów w K3 | 45/45, 195/195 pkt |
| `solver-v6` | Odtwarzanie koła z przestawionymi kolejkami w K3 | 45/45, 195/195 pkt |
| `solver-v7` | Minimalizacja przerw od pierwszego modelu przy wielu ustalonych parach K3 | 45/45, 195/195 pkt |
| `solver-v8` | Podział na dwie grupy z naprzemiennymi rolami w K3 | 45/45, 195/195 pkt |
| `solver-v9` | K23 z dolną granicą kosztu naprawy w 4–6 kolejkach | 45/45, 195/195 pkt |
| `solver-v10` | Zapasowa naprawa K23 i relaksacja liniowa dla sześciu kolejek | 45/45, 195/195 pkt |
| `solver-v11` | Bitowy przegląd terminów i porównanie kosztów gospodarzy w K23 | 45/45, 195/195 pkt |
| `solver-v12` | K4, dowody sprzeczności z liczby dostępnych gospodarzy i par | 45/45, 195/195 pkt |
| `solver-v13` | K4, wykrywanie wyczerpania par przy dodatkowych transmisjach | 45/45, 195/195 pkt |
| `solver-v14` | K23, ograniczenie liczby zmian w siedmiu kolejkach | 45/45, 195/195 pkt |
| `solver-v15` | K23, duże bloki kolejek i kontrola limitów stosu | 45/45, 195/195 pkt |
| `solver-v16` | K3, wybór gospodarzy po ustaleniu dat | 45/45, 195/195 pkt |
| `solver-v17` | K3 i K4, skojarzenia terminów z rywalami | 45/45, 195/195 pkt |
| `solver-v18` | K3 i K4, pojemność grup i konstrukcja dwugrupowa | 45/45, 195/195 pkt |
| `solver-v19` | K3, programowanie dynamiczne dla par kolejek | 45/45, 195/195 pkt |
| `solver-v20` | K3 i K4, przypisanie klubów do pozycji z transmisjami | 45/45, 195/195 pkt |
| `solver-v21` | K3 i K4, wspólny wybór ról i terminów grup | 45/45, 195/195 pkt |
| `solver-v22` | K3 i K4, rozpoznawanie niepełnych grup | 45/45, 195/195 pkt |
| `solver-v23` | K3 i K4, grupy rozpoznawane po rolach i wczesny zapis | 45/45, 195/195 pkt |
| `solver-v24` | K3, bezpośrednia minimalizacja przy gęstych transmisjach | 45/45, 195/195 pkt |
| `solver-v25` | K23, dokładny koszt i serie wymuszone przy ustalaniu terminów | 45/45, 195/195 pkt |

Tagi wskazują konkretne wersje programu. Raporty dotyczą testów jawnych, ostateczna ocena zależy też od testów ukrytych i jury.

## Panel i prezentacja

Po instalacji zależności w katalogu `LockedIn-PZPN-repo` uruchom `python server.py` i otwórz [terminarz](http://127.0.0.1:8765/) lub [panel decyzji TV](http://127.0.0.1:8765/classic). Dostępne jest też [publiczne demo bonusu](https://froxyy-dev.github.io/lockedin-terminarz/). Do prezentacji przygotowaliśmy [14 slajdów](LockedIn-PZPN-repo/prezentacja/Kolejka-pokaz.pdf), [pełny PDF](LockedIn-PZPN-repo/prezentacja/Kolejka.pdf) i [scenariusz](LockedIn-PZPN-repo/prezentacja/Scenariusz.md).

## Testy

Do kontroli z walidatorem jury rozpakuj pakiet etapu 2 tak, aby w `LockedIn-PZPN-repo/pzpn2026/` były katalogi `validator/` i `tests/`. Instrukcje znajdują się w [README projektu](LockedIn-PZPN-repo/README.md). Sam solver, panel oraz przykład `python prezentacja/przebieg.py` działają bez tego pakietu.
