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
git tag --list 'solver-*'
git worktree add --detach ../pzpn-backup solver-v1
```

Wersję otworzysz w `../pzpn-backup/LockedIn-PZPN-repo`. Jeśli chcesz ją dalej rozwijać, w nowym katalogu wykonaj `git switch -c rozwoj-z-v1`.
