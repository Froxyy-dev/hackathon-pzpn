# Pierwszy terminarz K3 przy ustalonych rolach

Faza to rola gospodarza zakodowana jako 0 lub 1 z odwróceniem bitu w co drugiej kolejce. W lidze bez pauz zmiana fazy oznacza przerwę. Między dwiema znanymi fazami liczba przerw jest parzysta dla identycznych faz i nieparzysta dla różnych. Każde przekroczenie minimum w tym przedziale wymaga co najmniej dwóch dodatkowych przerw.

W v38, gdy limit klubu zostawia najwyżej jedną przerwę ponad minimum, CP-SAT wymusza dokładnie zero albo jedną przerwę między kolejnymi znanymi fazami. Zapas wolno zużyć przed pierwszą lub po ostatniej znanej fazie. Przy większym zapasie nadal obowiązuje ograniczenie sumy. Wariant dotyczy tylko parzystej ligi K3. Test jednostkowy porównuje zbiory dopuszczalnych sekwencji z pełnym przeglądem dla sześciu kolejek, pięciu układów ustalonych faz i pięciu limitów.

## Pomiar przed integracją

Plik [k3-windows.csv](k3-windows.csv) zawiera pomiar pierwszego poprawnego zapisu dla 64 lig z generatora `verify_forced_roles.forced_roles`, po jednym przebiegu obu wersji z budżetem 8 s. Wariant `window` to prototyp z tymi samymi ograniczeniami obliczający fazy przy każdej próbie. W wersji zintegrowanej są obliczane raz przed pętlą. Losowanie obejmuje 20 i 24 kluby, jedną lub dwie rundy oraz cztery poziomy liczby narzuconych ról.

Obie wersje znalazły poprawny plan w 64 przypadkach. Prototyp był szybszy w 59. Mediana czasu do pierwszego zapisu wyniosła 0,653 s wobec 0,837 s dla v37. Łącznie pierwsze terminarze miały 8782 i 8802 przerwy. Pomiar lokalny przy równoległym obciążeniu obejmował wywołanie funkcji solvera do pierwszego zapisu, bez startu interpretera i bez późniejszej optymalizacji.

## Powtórzenie po integracji

Druga seria w tym samym pliku obejmuje ziarna 149000–149047 oraz ligi 16, 20 i 24 klubów. Obie wersje uzyskały 48 poprawnych pierwszych planów. V38 była szybsza w 46 parach pomiarów. Mediana czasu spadła z 0,692 s do 0,527 s. Łączna liczba przerw zmieniła się z 5812 do 5808. Główną korzyścią jest szybszy pierwszy zapis.
