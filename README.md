# LockedIn · Solver terminarza PZPN

## Jak czytać kod

**Zacznij od [`planning.py → solve()`](solver/kolejka/planning.py#L23).** To główna funkcja solvera. Wybiera jedną z dwóch ścieżek.

- [`schedule_season()`](solver/kolejka/planning.py#L52) układa nowy sezon. Reguły CP-SAT dodaje [`Season.add_inputs()`](solver/kolejka/model.py#L70).
- [`repair()`](solver/kolejka/repairs.py#L232) naprawia terminarz w trakcie sezonu.

**Uruchomienie z terminala** · [`solver.py`](solver/solver.py#L7) wywołuje [`cli.main()`](solver/kolejka/cli.py#L16), która czyta JSON, uruchamia `solve()` i zapisuje wynik.

**Weryfikacja** · [`check.validate()`](solver/check.py#L7) niezależnie sprawdza poprawność terminarza.

## Uruchomienie i testy

Uruchom w katalogu z tym README. Wymagany [uv](https://docs.astral.sh/uv/).

```sh
./solver/run --input solver/examples/base.json --output solver/out/base.json
./solver/run test
```

**Docker** · `docker build -t kolejka ./solver` · [Test kontenera](solver/docs/START.md#kontener-dla-jury)

**K32** · [Dockerfile](solver/Dockerfile) · [Uruchomienie i diagnostyka](solver/docs/START.md) · [Dodanie reguły](solver/docs/ALGORYTM.md#jak-dodać-regułę-na-przykładzie-k15) · [MIT](solver/LICENSE)

**K33** · [Testy](solver/tests/) · [Kryteria zaliczenia](solver/docs/TESTY.md)

**Zadania jawne** · [45 odpowiedzi](solver/results/) · [Raport 195/195](solver/report.json) · `./solver/run verify`

**K31** · [Pokaz operatora i CSV](docs/k31/README.md) · [Prezentacja PDF](demo/prezentacja/Prezentacja.pdf) · `./demo/run`
