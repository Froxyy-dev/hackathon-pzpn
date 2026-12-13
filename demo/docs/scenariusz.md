# Założenia i źródła danych

- [Pary meczowe](https://ekstraklasa.org/aktualnosci/terminarz-pko-bank-polski-ekstraklasy-w-sezonie-2024-25/).
- [Pierwotne godziny](https://pilkanozna.pl/terminarz-12-kolejki-pko-bp-ekstraklasy-3/) oraz [zmiana w 12. kolejce](https://ekstraklasa.org/aktualnosci/terminarz-13-kolejki-2024-2025/).
- Granice województw z Natural Earth, Admin 1, domena publiczna. Font Inter z licencją w katalogu.

- [Układanie terminarza i 116 uwag w sezonie 2026/27](https://ekstraklasa.org/aktualnosci/terminarz-pko-bank-polski-ekstraklasy-w-sezonie-2026-27/)
- [Rzeczywista godzina meczu Lech – Legia w K15](https://ekstraklasa.org/aktualnosci/terminarz-15-kolejki-2024-2025/). Reszta pasm w ćwiczeniu jest symulowana.

## Interfejs
Formularz i czat działają jednocześnie. Ikona ołówka przenosi wymaganie do edycji. Kliknięcie numeru kolejki na liście sprawdzonych wymagań otwiera tę kolejkę. Licznik na dolnym pasku otwiera listę ekranów.
- Biało-czerwona paleta pochodzi z materiału organizatorów Hackathon PZPN 2026. Czerwień #DD010D pobrana z pierwszego slajdu.
- Manrope i Lucide z lokalnymi licencjami w assets/. Tryb z parserem działa offline. Tryb OpenAI wymaga połączenia z API.

## Reguły godzin
Wybierz kolejkę w wynikach sezonu, a potem „Ustaw reguły godzin”. Bez wygenerowanego sezonu widok korzysta z przykładowych par. Przykładowe reguły są generowane dla każdej kolejki. Zmiany pozostają w pamięci karty do ponownego generowania sezonu lub resetu. W airtime.js programowanie dynamiczne wybiera po jednym meczu na pasmo i maksymalizuje sumę punktów spełnionych preferencji (12, 4, 1). Warunki wymagane i wykluczenia są bezwzględne. Godzina graniczna dla światła dziennego jest założeniem demo.
Źródła edytora są w ui/rules.jsx i ui/rules.css. Po zmianie JSX uruchom w ui polecenia npm ci i npm run build. Aplikacja używa lokalnego pliku public/assets/rules.js.

## Obsady i monitoring

W appointments.js znajdują się obsady sędziów głównych z komunikatów PZPN 2024/25, w tym z komunikatów dla czterech przełożonych meczów. Odnośniki są w sources.txt. To planowane przydziały, bez weryfikacji wszystkich późniejszych zastępstw. Dystans zaokrąglamy na poziomie meczu do pełnego kilometra. Bazę z komunikatu łączymy w linii prostej z miastem klubu, także w przypadku zastępczych stadionów. Trzy nieznane trasy pomijamy w obu sumach.

Symulacja przydziela ponownie arbitrów z puli każdej kolejki. Nie zmienia czterech zaległych przydziałów ani trzech bez bazy. Każda kolejka jest liczona osobno z uwzględnieniem historii, bez gwarancji optimum sezonowego. W koszcie wyboru do kilometrów dochodzi 1000 punktów za ponowne spotkanie z klubem z poprzedniej kolejki i 45 za każdy wcześniejszy mecz z udziałem jednego z klubów, jeśli odpowiednie preferencje są włączone. Bilans kilometrów nie uwzględnia punktów karnych. Model nie sprawdza klas sędziowskich, dyspozycyjności godzinowej ani faktycznego transportu.

W results.js są historyczne wyniki do 2 grudnia 2024 r. z [Football-Data](https://www.football-data.co.uk/new/POL.csv). season.js liczy bieżące serie zwycięstw i proponuje wieczór klubom z serią co najmniej trzech zwycięstw. [Wynik Motoru potwierdza TVP Sport](https://sport.tvp.pl/83793353/pko-bp-ekstraklasa-motor-lublin-wygral-z-radomiakiem-radom). Użytkownik może podać dwie wartości widowni w „Porównaj widownię”. Nie ma zewnętrznego połączenia z nadawcą. W scenariuszu zamrażamy K1–20 i planujemy K21–34. Przy remisie punktowym pozostawiamy najwięcej godzin z poprzedniego planu. W repair.js osobny przypadek korzysta z 9 pasm historycznej K12 i wybranego pasma dla GKS–Śląsk. solveAir minimalizuje liczbę zmian, a raport i plik CSV pochodzą z porównania obu planów.

## Przerwy reprezentacyjne
Widok http://127.0.0.1:8765/?kalendarz#1 otwiera 34 weekendy i daty czterech blokad. Źródła zebrano w calendar-sources.txt. Daty włącznie z granicami są wyłączone w modelu demo. Weekendów ligowych nie należy odczytywać jako historycznych dat wszystkich meczów. Eksport sezonu pokazuje przedział od piątku do niedzieli.

## Reguły warunkowe

W planie sezonu wpisz „Jeśli Motor gra u siebie w 1. kolejce, to Lech gra na wyjeździe.” Zatwierdź dopiero po porównaniu zdania z wzorem. Warunek sam w sobie dopuszcza wyjazd Motoru. Aby wymusić aktywną przesłankę, najpierw dodaj „Motor ma rozpocząć sezon u siebie”.

Qwen otrzymuje przykłady i schemat JSON. Wagi modelu pozostają bez zmian. Formuła łączy dwie role klubów w tej samej kolejce przez ⇒ (jeśli, to), ∧ (oba wymagane) lub ∨ (co najmniej jedno). Numer 0 w JSON oznacza każdą kolejkę. Można też wybrać „Formuła logiczna” ręcznie. Serwer waliduje strukturę, dodaje obowiązkowe ograniczenia CP-SAT i sprawdza wynik. Zagnieżdżanie, różne kolejki w jednej formule i odwołania do tabeli ligowej są poza zakresem. Model może pomylić intencję. Test ścieżki po rozgrzaniu modelu uruchom przez `python3 demo/check_demo.py`.

## ESG i dojazdy

W ekranie obsad wybierz typ auta i zdecyduj, czy doliczać powrót do emisji. Kilometry pozostają w jedną stronę. Dla każdej znanej trasy liczymy odległość między miastami w linii prostej × liczbę odcinków × emisje bezpośrednie jednego auta na km. Porównanie stosuje takie same założenia do obu planów. Brak bazy wyłącza trzy trasy z szacunku. Zmiana paliwa zmienia przelicznik, a przydział wciąż zależy od dystansu i zasad obsady. CSV zawiera parametry i kg CO₂e dla każdej znanej trasy.

Źródłem współczynników jest [DESNZ, Greenhouse gas reporting conversion factors 2025](https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2025), pełny arkusz Passenger vehicles, Average car, km. To scenariusz środowiskowy z brytyjskim wskaźnikiem zastępczym. Brakuje rzeczywistych tras, danych o samochodach, pozostałych członkach obsady i emisjach związanych z produkcją paliwa.

## OpenAI w czacie sezonu

Uruchom `python3 demo/configure-openai.py` i wprowadź prywatny klucz w lokalnym oknie. Test wysyła do GPT-4.1 mini jedno przykładowe zdanie o Motorze i może naliczyć opłatę API. Po poprawnej odpowiedzi konfigurator aktualizuje wpis `OPENAI_API_KEY` w głównym pliku `.env` projektu i zachowuje pozostałe wpisy. Na Linuksie plik ma uprawnienia 600. Odśwież stronę. Serwer odczytuje konfigurację na bieżąco.

Po włączeniu OpenAI czat sezonu wysyła do API treść bieżącej prośby oraz listę klubów. W razie błędu API pojawia się komunikat. Aby wrócić do lokalnego Qwena, wyczyść wartość OPENAI_API_KEY w tym pliku i odśwież stronę. Model lokalny ładuje się przy pierwszej wiadomości.
