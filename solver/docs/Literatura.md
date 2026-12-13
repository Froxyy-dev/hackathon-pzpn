# Jak powstaje terminarz PZPN

## Pary, kolejki i gospodarze

**D. de Werra (1985)**, [On the multiplication of divisions: The use of graphs for sports scheduling](https://doi.org/10.1002/net.3230150110), *Networks* 15, 125–136.

W grafie drużyny są wierzchołkami, a mecze krawędziami. Kolor krawędzi oznacza kolejkę, kierunek wskazuje gospodarza. Mecze jednej drużyny muszą mieć różne kolory. Klasa `Season` oddziela termin meczu (`meet`) od wyboru gospodarza (`home`), więc telewizja może wskazać samą parę i kolejkę.

## Dolne granice liczby przerw

**R. V. Rasmussen i M. A. Trick (2008)**, [Round robin scheduling – a survey](https://doi.org/10.1016/j.ejor.2007.05.046), *European Journal of Operational Research* 188, 617–636. [Wersja autorska, s. 7–8](https://mat.tepper.cmu.edu/trick/survey.pdf#page=7).

Przerwę w naprzemienności liczymy, gdy drużyna gra w dwóch kolejnych kolejkach u siebie albo dwukrotnie na wyjeździe. Dla parzystej liczby drużyn *n* bez pauz dolna granica wynosi **n − 2** w jednej rundzie i **3(n − 2)** przy rewanżach w tej samej kolejności ze zmianą gospodarzy. Dla 16 drużyn to odpowiednio 14 i 42. `Quality` zaczyna od tych granic. Dodatkowe wymagania ligi mogą podnieść minimum.

## Co można porównać z ITC2021

**D. Van Bulck i D. Goossens (2023)**, [The international timetabling competition on sports timetabling (ITC2021)](https://doi.org/10.1016/j.ejor.2022.11.046), *European Journal of Operational Research* 308, 1249–1267.

[Reguły ITC2021](https://robinxval.ugent.be/ITC2021/images/OrganizationITC2021_V7.pdf) rozdzielają obowiązkowe warunki i kary za niespełnione preferencje. Konkurs obejmował ligi z parzystą liczbą drużyn i rewanżami. Kolejka obsługuje też jedną rundę oraz ligi z pauzami. Oba zadania mają odrębne zasady punktacji.

**A. Muklason i I. G. A. Premananda (2026)**, [Adaptive threshold iterated local search: An adaptive self-parameterizing algorithm for solving sports timetabling problems of the international timetabling competition 2021](https://doi.org/10.1016/j.ejor.2026.10.033), *European Journal of Operational Research*, w druku.

W testach na 45 zadaniach ITC2021 autorzy zaczynali od poprawnych terminarzy. AT-ILS na bieżąco zmienia próg akceptacji nowych rozwiązań. Kolejka korzysta z CP-SAT zarówno do ułożenia pierwszego terminarza, jak i do sprawdzania limitów przerw. Projekt nie implementuje AT-ILS.

## Kiedy można zgłosić konflikt

**Google OR-Tools**, [statusy CP-SAT](https://developers.google.com/optimization/cp/cp_solver) i [założenia modelu](https://github.com/google/or-tools/blob/stable/ortools/sat/cp_model.proto).

`hard_search` przypisuje regułom identyfikatory. Po dowodzie sprzeczności próbuje usuwać reguły po jednej. Usuwa regułę z raportu tylko wtedy, gdy CP-SAT ponownie dowiedzie sprzeczności. Status `UNKNOWN` oznacza brak rozstrzygnięcia.
