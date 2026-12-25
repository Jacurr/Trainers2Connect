"""Treść okna „Pomoc”: lista (nagłówek, akapity). Akapit zaczynający się od „• ” to punkt listy,
a od tabulatora — wcięty wiersz pod punktem."""

HELP: list[tuple[str, list[str]]] = [
    ("Do czego służy aplikacja", [
        "• Zbiera automatycznie po treningu na jednej liście aktywności (pliki .fit) z trzech platform "
        "i przetwarza je wg ustawień.",
        "\tZWIFT — zapisane na dysku lub pobrane z konta (można pobrać całą historię)",
        "\tMYWHOOSH — pobrane z konta (można pobrać całą historię)",
        "• Zmienia w nich podpis na wybrane urządzenie Garmin i wysyła je do Garmin Connect — po kliknięciu lub "
        "automatycznie. Zawartość oryginalnych plików nie jest zmieniana. Dane treningu (moc, tętno, kadencja, "
        "prędkość, trasa) pozostają bez zmian — zmienia się tylko informacja, jakim urządzeniem nagrano trening. "
        "Dzięki temu zaliczają się wyzwania i odznaki w Garmin Connect (w przeciwieństwie do bezpośredniego "
        "połączenia). Kopie z nowym podpisem trafiają do folderu przetworzonych plików (przycisk "
        "„Przetworzone pliki” otwiera go).",
        "• Może zmieniać nazwy treningów w Garmin Connect na zgodne ze Stravą dla nowych aktywności "
        "lub dla całej historii.",
        "• Nagrywałeś treningi ze Zwifta/MyWhoosh równolegle urządzeniem Garmin i usuwałeś kopię z aplikacji? "
        "Możesz podmienić te treningi pojedynczo lub masowo na oryginalne Zwift/MyWhoosh wraz z mapką, wszystkimi "
        "danymi, nazwą oraz ze zmienionym podpisem na wybrane urządzenie Garmin.",
    ]),
    ("Układ okna", [
        "• U góry na środku cztery kafelki połączeń: Garmin, Strava, Zwift i MyWhoosh. Kliknij „Połącz z …”, żeby się "
        "zalogować; po połączeniu kafelek jest zielony, np. „✓ Garmin połączony”, a kliknięcie pozwala się wylogować.",
        "• U góry po prawej: przyciski „Ustawienia”, "
        "„Pomoc” (Pomoc otwiera też klawisz F1) i „Zgłoś coś”. Obok nich narzędzia dla historii w Garmin "
        "Connect: „Podmiana aktywności w Garmin Connect” i „Nazwy ze Stravy w Garmin Connect” — otwierają się "
        "w oknach należących do głównego (jedna ikona na pasku zadań; chowają się razem z nim).",
        "• U góry po lewej: nazwa aplikacji i odnośnik do wsparcia autora.",
        "• Pasek nad listą: przyciski zaznaczania, „Dodaj plik…”, „Odśwież”, okres listy („Okres od … do …”), "
        "lista „Urządzenie” (wybór urządzenia Garmin) oraz dwa przełączniki pracy w tle: „Automatycznie przetwarzaj nowe treningi do GC” i pod nim „Automatycznie zmieniaj nazwy nowych treningów w GC” (nazwy ze Stravy).",
        "• „Pokaż treningi” (na pasku nad listą): odznacz Zwift albo MyWhoosh, żeby ukryć na liście "
        "treningi z tego źródła. Filtr dotyczy tylko listy — nie zmienia pobierania ani automatycznej wysyłki.",
        "• Pasek pod listą: „Przetwórz zaznaczone” (przy kilku zaznaczonych z jednego dnia także „Scal i przetwórz”), przełącznik „Wyślij do Garmin Connect”, „Przetworzone "
        "pliki”, a po prawej liczniki, przełącznik „Pokaż krótkie / puste”, „Wyczyść krótkie” i „Log”.",
    ]),
    ("Połączenie z Garmin Connect", [
        "Kliknij „Połącz z Garmin” i podaj e-mail oraz hasło do connect.garmin.com (oraz kod weryfikacyjny, "
        "jeśli masz włączoną weryfikację dwuetapową). Po zalogowaniu kafelek pokazuje „✓ Garmin połączony”.",
        "Hasło nie jest zapisywane — aplikacja zapamiętuje tylko token logowania, więc przy kolejnym "
        "uruchomieniu nie trzeba logować się ponownie. Kliknięcie tego kafelka pozwala się wylogować "
        "(token zostaje usunięty).",
        "Jeśli logujesz się do Garmina przez Apple lub Google, najpierw ustaw hasło do konta Garmin.",
    ]),
    ("Połączenie ze Zwift (nazwy z feedu)", [
        "Plik .fit nie zawiera nazwy aktywności — nazwa z feedu Zwifta jest tylko na serwerze Zwifta. "
        "Po zalogowaniu do Zwifta aplikacja pobiera listę Twoich aktywności i przypisuje nazwy do plików "
        "po godzinie startu, np. „Zwift - Race: Stage 2 - …”.",
        "Cały feed (dla wszystkich plików z folderu) aplikacja pobiera raz — po zalogowaniu albo po zmianie "
        "folderu z treningami. Potem, przy starcie i przy sprawdzaniu nowych treningów, odświeża tylko "
        "ostatnie 30 dni — pobrane nazwy zostają zapamiętane.",
        "Logowanie jest opcjonalne. Bez niego aplikacja nadaje nazwę sama: świat (z pierwszego punktu GPS) "
        "i rodzaj jazdy, np. „Watopia – trening” (trening strukturalny) albo „Makuri Islands – jazda”.",
        "Hasło do Zwifta również nie jest zapisywane — tylko token.",
    ]),
    ("Treningi z MyWhoosh", [
        "MyWhoosh: po zalogowaniu (kafelek „Połącz z MyWhoosh”) aplikacja pobiera z konta pliki .fit razem z nazwami "
        "i pokazuje je na liście obok treningów Zwift. Wylogowanie wyłącza pobieranie i ukrywa te treningi; pobrane "
        "pliki zostają w folderze.",
        "• Logujesz się na stronie MyWhoosh, która otwiera się w osobnym oknie. Aplikacja nie widzi hasła — zapamiętuje "
        "tylko token logowania. Gdy logowanie wygaśnie, trzeba je powtórzyć.",
        "• W Ustawieniach wybierasz folder na te pliki i z ilu ostatnich dni je pobierać (domyślnie 30).",
        "• Automatyczne wysyłanie obejmuje tylko jazdy zakończone po zalogowaniu. W tle aplikacja sprawdza konto "
        "najwyżej co 15 minut.",
        "• MyWhoosh czasem udostępnia trening tylko jako GPX. Takiej jazdy aplikacja nie pobierze — informacja "
        "o tym jest w logu.",
    ]),
    ("Nazwy ze Stravy w Garmin Connect", [
        "Przycisk „Nazwy ze Stravy w Garmin Connect” otwiera okno, w którym aktywności w Garmin Connect dostają takie "
        "same nazwy jak na Stravie (także domyślne nazwy Stravy, np. „Popołudniowa jazda”).",
        "• Wybierz okres (po otwarciu okna: ostatnie 30 dni) i kliknij „Sprawdź”. Aplikacja pobiera listę aktywności z Garmin Connect i ze Stravy "
        "(przez oficjalne API Stravy) i paruje je po godzinie startu. Sprawdzanie niczego nie zmienia.",
        "• Treningi ze Zwifta (pokrywające się z plikiem z folderu, wysłane przez aplikację albo przesłane "
        "przez Zwifta) też dostają nazwę ze Stravy. Gdy na Stravie nie ma takiej aktywności, dostają nazwę "
        "z listy Trainers2Connect — z feedu Zwifta albo zmienioną ręcznie; trening bez znanej nazwy zostaje "
        "bez zmian. W Ustawieniach (sekcja „Nazwy ze Stravy w Garmin Connect”) możesz to wyłączyć — wtedy treningi "
        "Zwift zostają z nazwą, z którą je wysłano, a nazwy ze Stravy dostają tylko pozostałe aktywności.",
        "• Zaznacz wiersze i kliknij „Zmień nazwy zaznaczonych”. Zmienia się tylko nazwa; stara zostaje "
        "zapisana w renames.json, a kopia tego pliku w podfolderze „Kopie nazw” (folder z Ustawień). "
        "Między zmianami jest 2 s przerwy, "
        "„Zatrzymaj” kończy po bieżącej aktywności. Dwuklik otwiera aktywność w Garmin Connect.",
        "• „Cofnij zmiany…” pokazuje wszystkie zmiany nazw (z wyszukiwaniem). Zaznaczone aktywności wracają "
        "do nazwy sprzed zmiany — ale tylko wtedy, gdy w Garminie nadal jest nazwa nadana przez aplikację; "
        "nazwy zmienionej później ręcznie aplikacja nie rusza. Cofniętych aktywności automatyczne nazwy już "
        "nie zmieniają, a w oknie nazw są niezaznaczone (możesz je zaznaczyć i zmienić świadomie).",
        "Połączenie ze Stravą (jednorazowo): Strava wymaga własnej aplikacji API, a od czerwca 2026 do jej używania zwykle "
        "także płatnej subskrypcji Stravy. Bez połączenia ze Stravą reszta programu działa normalnie. Kliknij „Połącz "
        "ze Stravą”, otwórz strava.com/settings/api i utwórz aplikację (Authorization Callback Domain: "
        "localhost), wklej „Client ID” i „Client Secret”, kliknij „Połącz” i na stronie Stravy „Autoryzuj”. "
        "Hasło do Stravy wpisujesz tylko na stronie Stravy; aplikacja zapamiętuje token i tylko czyta "
        "aktywności (wyjątek: nazwa i opis scalonego treningu, za osobną zgodą). Jeśli strona Stravy pokazuje błąd zamiast przycisku „Autoryzuj”, sprawdź Client ID "
        "i Callback Domain.",
        "Automatycznie dla nowych aktywności (osobny przełącznik w tym oknie, „Automatycznie zmieniaj nazwy nowych treningów w GC” na pasku głównego okna albo Ustawienia → Praca w tle): "
        "co 30 minut aplikacja sprawdza aktywności z ostatnich 3 dni (do zmiany w Ustawieniach) i sama "
        "zmienia nazwy według tych samych zasad, bez pytania. Działa niezależnie od automatycznego "
        "wysyłania, także po zamknięciu okna. Nowa aktywność trafia "
        "na Stravę kilka minut po Garminie, więc nazwa zmieni się przy następnym sprawdzeniu. Gdy potem "
        "zmienisz nazwę na Stravie, kolejne sprawdzenie przeniesie ją do Garmina (w obrębie tych dni). "
        "Uwaga: nazwa zmieniona ręcznie w Garmin Connect zostanie nadpisana nazwą ze Stravy.",
        "Limit API Stravy: 100 zapytań na 15 minut i 1000 na dzień — jedno sprawdzenie zużywa jedno zapytanie "
        "na każde 200 aktywności.",
    ]),
    ("Podmiana aktywności w Garmin Connect", [
        "Przycisk „Podmiana aktywności w Garmin Connect” otwiera okno, które "
        "zamienia w Garmin Connect jazdy nagrane zegarkiem (albo wysłane bezpośrednio "
        "przez platformę) na te same jazdy z plików Zwifta albo MyWhoosh z podpisem wybranego urządzenia Garmin.",
        "• Wpisz okres (po otwarciu okna: ostatnie 30 dni) i kliknij „Analizuj” — aplikacja czyta pliki Zwifta (foldery z Ustawień i oba "
        "foldery Zwifta: AppData i Dokumenty), listę aktywności z Garmin Connect i nazwy z feedu Zwifta. "
        "Niczego nie zmienia. Parowanie: aktywność w Garminie i jazda z pliku muszą się pokrywać "
        "w czasie (co najmniej połowa krótszej z nich albo 10 minut).",
        "• Jazdy z MyWhoosh: analiza bierze pliki, które są już w folderze z Ustawień. Starsze jazdy "
        "pobierzesz, zwiększając w Ustawieniach liczbę dni i klikając „Odśwież”.",
        "• Dla każdej zaznaczonej jazdy: 1) kopia zapasowa oryginału z Garmina (ZIP z plikiem FIT) do "
        "folderu kopii — jeśli się nie uda, nic nie jest usuwane; 2) wysyłka każdego pliku jazdy jako "
        "osobnej aktywności z nazwą z listy; 3) usunięcie starej aktywności — dopiero gdy Garmin "
        "potwierdził nowe.",
        "• Usuwane są tylko aktywności kolarskie. Bieg, siłownia czy narty w tym samym czasie oznaczają "
        "„pominięto” — nic nie jest ruszane („Pokaż pominięte” je pokazuje).",
        "• Statusy: do wymiany (zaznaczone domyślnie), do dokończenia (nowa już jest, zostało usunięcie "
        "starej), bez pary w Garminie (tylko wysyłka, domyślnie niezaznaczone), Podmieniono. Uwagi "
        "ostrzegają np., gdy plik jazdy nie ma tętna, a zegarek je zmierzył, albo gdy zegarek nagrał o ponad "
        "30 minut więcej niż trwa jazda (może tam być inny trening) — takich jazd aplikacja nie zaznacza.",
        "• „Dołącz dane z zegarka”: zamiast samego pliku jazdy do Garmin Connect trafia jazda połączona z nagraniem "
        "zegarka. Trasa, wysokość, prędkość, dystans, czas i okrążenia są z pliku jazdy, a tętno, moc, kadencja, stamina, "
        "oddech, Body Battery, temperatura i HRV z zegarka. Sekundy, których zegarek nie nagrał, i krótkie zaniki mocy "
        "uzupełnia plik jazdy, a różnicę zegarów (do 2 minut) aplikacja wyrównuje według tętna albo mocy. Nagranie "
        "obejmujące kilka jazd, np. rozgrzewkę i wyścig, daje osobną połączoną aktywność dla każdej z nich.",
        "• Jazda wysłana wcześniej bez danych z zegarka (np. automatycznie w tle) jest przy tej opcji wysyłana jeszcze raz, "
        "już połączona; poprzednia wersja i nagranie zegarka są usuwane po zapisaniu kopii. Jazda bez nagrania z "
        "zegarka jest podmieniana zwykle. Gdy plików nie da się połączyć, stare aktywności zostają nietknięte. "
        "Scalonej aktywności („Scal i przetwórz”) aplikacja nie rozdziela.",
        "• Jazdy podmienione wcześniej bez danych z zegarka też można uzupełnić, bez cofania podmiany: nagranie zegarka "
        "jest w kopii na dysku. Przy włączonej opcji mają status „do uzupełnienia” i są niezaznaczone. "
        "Zaznaczona jazda jest wysyłana już połączona i zachowuje nazwę, a obecna wersja jest usuwana po zapisaniu kopii "
        "(razem z komentarzami, polubieniami i zdjęciami dodanymi do niej w Garminie). „Cofnij podmiany…” nadal przywraca nagranie "
        "z zegarka. Potrzebna jest kopia i plik jazdy na dysku.",
        "• Połączona aktywność ma podpis urządzenia wybranego w aplikacji, tak jak każda inna jazda. Efekt treningowy i obciążenie domyślnie "
        "liczy Garmin po wysłaniu; wybór „z zegarka” przenosi je z nagrania, o ile obejmuje ono tylko tę jedną jazdę. "
        "Kalorie i utrata wody są szacowane: nagranie dzieli się między jazdy według pracy i czasu. Na początek połącz "
        "jedną jazdę i sprawdź wynik — zegarki różnych modeli zapisują dane trochę inaczej.",
        "• Jeśli zegarek nagrywał przez północ, a tylko jedna z jazd jest w wybranym okresie, aplikacja wysyła też tę "
        "drugą — inaczej zniknęłaby razem z nagraniem zegarka.",
        "• Każdy krok zapisuje się w dzienniku (journal.json). Po przerwie (błąd, limit zapytań Garmina, "
        "zamknięcie) kolejna analiza pokaże jazdę jako „do dokończenia”. "
        "Aktywności wysłane przez Trainers2Connect nie są usuwane.",
        "• Usunięcia w Garmin Connect nie da się cofnąć — można tylko zaimportować kopię. Wskaźniki "
        "Garmina z przeszłości (obciążenie, efekt treningowy, VO2max) mogą się nie przeliczyć. Sprzęt, "
        "opis i zdjęcia starej aktywności nie są przenoszone. Najpierw wymień jedną jazdę i sprawdź wynik "
        "(dwuklik na wierszu otwiera aktywność).",
        "• Między jazdami jest przerwa (domyślnie 8 s, do zmiany w oknie). „Zatrzymaj” kończy po bieżącej "
        "jeździe. „Kopie aktywności” otwiera folder kopii; jego miejsce wybiera się w Ustawieniach.",
        "• „Cofnij podmiany…” odwraca wybrane podmiany: usunięta aktywność z zegarka wraca z kopii do Garmin "
        "Connect i dostaje dawną nazwę, a dopiero potem "
        "podmienione aktywności są usuwane. Przywrócona aktywność jest w Garmin Connect nowa: dane z zegarka "
        "wracają w całości, ale komentarze, polubienia, zdjęcia, sprzęt i notatki dodane w Garminie — nie. "
        "Cofniętych jazd analiza sama nie zaznacza, a automat ich nie wysyła. Żeby podmienić taką jazdę jeszcze raz, "
        "włącz „Pokaż pominięte” i ją zaznacz.",
    ]),
    ("Folder z treningami", [
        "Na górze Ustawień wybierasz, skąd aplikacja bierze pliki .fit Zwift: „z folderu” (zapisane "
        "przez Zwifta na tym komputerze) albo „z feedu” (pobierane z konta Zwift).",
        "Z folderu: zaznacz jeden albo oba adresy. Zwift od kwietnia 2026 zapisuje treningi w "
        "AppData\\Local\\Zwift\\Activities (nowy adres); starsze są w Dokumenty\\Zwift\\Activities (stary "
        "adres). Każdy adres możesz zmienić przyciskiem „Wybierz…”. Plik, który jest w obu folderach, "
        "pojawia się na liście raz.",
        "Z feedu: aplikacja pobiera pliki .fit razem z nazwami do osobnego folderu (domyślnie "
        "Dokumenty\\Trainers2Connect\\Feed Zwifta). Obok wpisujesz, z ilu ostatnich dni (domyślnie 30, "
        "najwyżej 9999). Tryb feedu wymaga zalogowania do Zwift i przydaje się, gdy jeździsz na innym "
        "urządzeniu (telefon, Apple TV, inny komputer). Pliku usuniętego z tego folderu aplikacja nie "
        "pobiera ponownie.",
        "Przycisk „Odśwież” w głównym oknie wczytuje treningi ponownie (i pobiera nowe pliki albo "
        "nazwy ze Zwifta).",
    ]),
    ("Lista treningów", [
        "• Kwadracik w pierwszej kolumnie zaznacza trening; kwadracik w nagłówku zaznacza lub odznacza "
        "wszystkie. Spacja przełącza zaznaczenie podświetlonych wierszy.",
        "• „Okres od … do …” obok „Odśwież” określa, z jakich dni treningi są na liście (na początku: "
        "ostatnie 30 dni). Wybierz dzień z kalendarzyka albo wpisz datę (2026-11-20 lub 20.11.2026) i kliknij „Odśwież” albo naciśnij Enter. "
        "Aplikacja zapamiętuje ustawiony okres; jeśli kończy się dzisiaj, kolejnego dnia sięgnie do nowej daty. Przy plikach z feedu "
        "starsze treningi zobaczysz, jeśli w Ustawieniach pobierasz je z odpowiednio wielu dni. Pliki dodane "
        "przyciskiem „Dodaj plik…” są na liście zawsze.",
        "• „Zaznacz niewysłane” zaznacza wszystkie treningi z listy, których jeszcze nie wysłano.",
        "• „Odznacz wszystko” czyści zaznaczenie.",
        "• Dwuklik na nazwie pozwala ją zmienić (Enter zapisuje, Esc anuluje, pusta nazwa przywraca "
        "nazwę z feedu lub automatyczną). Ta nazwa trafi do Garmin Connect.",
        "• Dwuklik na statusie „wysłano” otwiera aktywność w Garmin Connect.",
        "• „Pokaż krótkie / puste” pokazuje pliki krótsze niż 2 minuty (np. przerwane starty) — domyślnie "
        "są ukryte, a w nawiasie jest ich liczba.",
        "• „Dodaj plik…” dodaje pojedynczy plik .fit spoza folderu.",
        "• „Wyczyść krótkie (n)” w prawym dolnym rogu przenosi do Kosza Windows pliki krótsze niż 2 minuty "
        "z folderu treningów i wybranego okresu (po potwierdzeniu; można je przywrócić z Kosza). Pliki, których nie da się "
        "odczytać, i zapisane w ostatnich 5 minutach zostają na miejscu.",
        "• Przycisk „Log” w prawym dolnym rogu rozwija i zwija dziennik — szczegóły tego, co aplikacja "
        "robi (wczytywanie, wysyłka, błędy).",
        "Kolumny: nazwa, dystans, czas, przewyższenie, średnia moc, średnie tętno, data i status. Kliknięcie "
        "nagłówka sortuje listę po tej kolumnie, drugie odwraca kolejność (tak samo we wszystkich oknach). Zielony "
        "wiersz oznacza trening już wysłany. Gdy lista jest ułożona według daty, grubsza kreska oddziela kolejne dni.",
    ]),
    ("Wysyłanie", [
        "Zaznacz treningi i kliknij „Przetwórz zaznaczone”. Gdy włączony jest przełącznik „Wyślij do "
        "Garmin Connect”, pliki zostaną wysłane; bez niego tylko zapisane w folderze przetworzonych plików (do ręcznego "
        "importu na stronie Garmina).",
        "Po wysyłce aplikacja odnajduje aktywność w Garmin Connect, nadaje jej nazwę z listy i zapamiętuje "
        "link. Przed ponowną wysyłką tego samego treningu pyta o zgodę; duplikat rozpoznany przez Garmina "
        "jest oznaczany jako już wysłany.",
    ]),
    ("Scalanie treningów z jednego dnia", [
        "„Scal i przetwórz” łączy zaznaczone treningi z tego samego dnia (np. rozgrzewkę i wyścig) w jeden "
        "— do Garmin Connect trafia wtedy jedna aktywność. Przycisk pojawia się obok „Przetwórz zaznaczone” "
        "dopiero wtedy, gdy zaznaczysz co najmniej dwa treningi i wszystkie są z jednego dnia. Przed scaleniem aplikacja pyta o nazwę (domyślnie "
        "nazwa najdłuższej jazdy).",
        "• Okno scalania pokazuje, w jakim świecie Zwifta była każda jazda. Odznacz te, których nie chcesz łączyć, np. żeby scalić "
        "tylko jazdy z Watopii. Obok listy widać statystyki scalonego treningu (z TSS, jeśli "
        "aplikacja zna FTP), szkic trasy i jazdy, które ją stracą. Zielona kropka to start, czerwona to koniec, a linia przerywana łączy kolejne jazdy. Odznaczone zostają bez zmian i nadal są zaznaczone na liście. Jeśli scalony "
        "trening z innym zestawem tych jazd jest już w Garmin Connect, najpierw go tam usuń.",
        "• Dane wszystkich jazd trafiają na jedną oś czasu; przerwa między nimi jest zapisana jako pauza "
        "(jak stop/start na liczniku). Czas jazdy nie obejmuje przerwy, czas całkowity — obejmuje.",
        "• Dystans, czas jazdy, kalorie i przewyższenie się sumują; średnia moc, tętno i kadencja są "
        "ważone czasem jazdy; maksima są najwyższe z obu jazd. Okrążenia z każdej jazdy zostają.",
        "• Trasa GPS zostaje w jazdach, które zaczęły się najwyżej 350 km od startu najdłuższej. Razem zostają więc trasy "
        "z Watopii, Makuri Islands i Crit City, a także z Londynu i Paryża, z Londynu i Yorkshire oraz zwykle z Yorkshire "
        "i Szkocji. Mapa może połączyć je prostą kreską. Jazdy z dalszych światów Zwifta tracą trasę — inaczej kreska "
        "biegłaby przez pół globu. Ich moc, tętno, kadencja i dystans zostają.",
        "• Jeśli te treningi są już w Garmin Connect, zostaw zaznaczone „Usuń pojedyncze jazdy z Garmin Connect” — inaczej "
        "policzą się podwójnie. Aplikacja usuwa je dopiero wtedy, gdy scalony trening jest już w Garminie, a wcześniej zapisuje "
        "kopie w folderze „Kopie aktywności”. Jazdy z danymi z zegarka i nagrania z zegarka zostają.",
        "• Garmin Connect przekaże scalony trening na Stravę, jeśli masz połączone konta. Pojedynczych jazd, które już są na "
        "Stravie, aplikacja nie może usunąć, więc zrób to tam ręcznie.",
        "• „Przenieś na Stravę nazwę i opisy pojedynczych jazd” — aplikacja od razu odczytuje ze Stravy opisy scalanych jazd (Zwift wpisuje "
        "w nich nazwę trasy), a gdy scalony trening tam dotrze, wpisuje je razem z nazwą. Za pierwszym razem Strava poprosi w "
        "przeglądarce o zgodę na zmianę aktywności. Treningu, który ma już opis, aplikacja nie zmienia. Zdjęć nie da się przenieść. "
        "Pojedyncze jazdy usuń na Stravie dopiero po komunikacie, że opisy są już wpisane.",
        "• Opisy możesz uzupełnić też później: scal te same jazdy jeszcze raz. Trening, który jest już w Garmin Connect, nie "
        "wyśle się drugi raz.",
        "• Scalony plik trafia do folderu przetworzonych plików jako …_scalone_garmin.fit, a każdy "
        "z oryginalnych treningów dostaje status „scalono i wysłano”.",
    ]),
    ("Automatyczne wysyłanie w tle", [
        "Przełącznik „Automatycznie przetwarzaj nowe treningi do GC” po prawej stronie paska nad listą (albo "
        "Ustawienia → Praca w tle) włącza tryb, w którym aplikacja co kilka minut sprawdza folder "
        "i sama wysyła nowe treningi do Garmina, z powiadomieniem w Windows.",
        "• Wysyłane są tylko treningi zapisane po włączeniu opcji — starsze niewysłane wyślij ręcznie.",
        "• Gdy jesteś zalogowany do Zwifta, aplikacja czeka do 15 minut na nazwę z feedu.",
        "• Gdy wysyłka się nie uda (np. brak internetu), aplikacja próbuje ponownie co ok. 20 minut, najwyżej 6 razy. "
        "Potem — albo od razu, gdy Garmin odrzuci plik — pokazuje powiadomienie i zostawia trening do ręcznej wysyłki.",
        "• Zamknięcie okna zawsze chowa aplikację do zasobnika obok zegara, także przy wyłączonych automatach. Prawy "
        "klik na ikonie: „Pokaż okno”, „Sprawdź nowe treningi teraz”, „Zakończ” (dopiero to zamyka aplikację).",
        "• „Uruchamiaj razem z Windows” startuje aplikację od razu w zasobniku — także wersję przenośną "
        "(bez instalacji). Z Windows uruchamia się jedna kopia: jeśli masz zainstalowaną i przenośną, "
        "Ustawienia pokażą, która startuje, i pozwolą przełączyć na tę, którą masz otwartą. Po "
        "przeniesieniu folderu wersji przenośnej autostart sam się poprawi przy jej uruchomieniu. Jeśli "
        "wyłączysz aplikację w Windows (Ustawienia → Aplikacje → Uruchamianie), Ustawienia o tym powiedzą.",
        "• Po starcie z Windows aplikacja czeka ok. 1,5 minuty, zanim wczyta treningi i zacznie sprawdzać "
        "(system i sieć zdążą się uruchomić). Otwarcie okna wcześniej wczytuje listę od razu.",
        "• Wersję przenośną trzymaj na dysku lokalnym (albo w OneDrive z opcją „Zawsze zachowuj na tym "
        "urządzeniu”), żeby startowała razem z Windows bez czekania na pobranie plików.",
        "Aplikacja działa tylko w jednej kopii — ponowne uruchomienie pokazuje okno już działającej.",
    ]),
    ("Ustawienia", [
        "• Skąd brać pliki .fit Zwift: foldery albo feed i liczba dni.",
        "• Folder na przetworzone pliki i kopie zapasowe. Aplikacja tworzy w nim podfoldery: „Przetworzone pliki” "
        "(pliki .fit z podpisem Garmina), „Kopie aktywności” (usunięte z Garmin Connect przy podmianie) i „Kopie "
        "nazw” (dawne nazwy aktywności). Po zmianie folderu wcześniejsze pliki zostają na swoim miejscu. Jeśli "
        "przeniesiesz kopie aktywności do nowego podfolderu „Kopie aktywności”, cofanie podmian je znajdzie.",
        "• Podpis urządzenia: wybór modelu Garmin z listy (trenażery Tacx, liczniki Edge, zegarki) "
        "lub własne ID produktu, oraz numer seryjny. Domyślnie Tacx NEO 2T Smart — jak w pliku wzorcowym. "
        "Urządzenie można też zmienić od razu w głównym oknie — lista „Urządzenie” na pasku nad "
        "listą treningów (pozycja „Inne — własne ID produktu” otwiera Ustawienia).",
        "• Sposób wysyłki: „Import” (zalecany) albo „Zwykły upload” (jak przez stronę). Jeśli masz połączenie "
        "Garmin → Strava, Garmin może przekazać jazdę dalej, ale Strava odrzuca ją jako duplikat, gdy ma już tę samą jazdę ze Zwifta.",
        "• Moc progowa (FTP): Zwift i MyWhoosh nie zapisują FTP w pliku jazdy, więc bez niego w Garmin Connect brakuje TSS "
        "i IF. Aplikacja liczy z mocy TSS, IF i moc znormalizowaną i dopisuje je do każdej wysyłanej jazdy — także "
        "automatycznie, przy scalaniu i podmianie. FTP pobiera z Twojego profilu: dla jazd ze Zwifta ze Zwifta, dla jazd "
        "z MyWhoosh z MyWhoosh (gdy jedno konto nie jest połączone — z drugiego). Sprawdza je po uruchomieniu, po "
        "„Odśwież” i przed wysyłką. Możesz też wpisać własne; puste pole „Własne” wyłącza TSS. Liczy się FTP z chwili "
        "wysyłki, a jazdy wysłane wcześniej się nie zmieniają. To samo FTP dostają jazdy z danymi z zegarka, bo "
        "wartość w zegarku bywa nieaktualna albo zaniżona (w jego nagraniach zdarzają się zaniki mocy). FTP z zegarka "
        "jest używane tylko wtedy, gdy innego nie ma.",
        "• Praca w tle: automatyczne wysyłanie i częstotliwość sprawdzania oraz osobno automatyczne nazwy "
        "ze Stravy (co ile minut i z ilu ostatnich dni).",
        "• Nazwy ze Stravy w Garmin Connect: czy treningi Zwift też dostają nazwy ze Stravy (domyślnie tak).",
        "• Na dole okna: „Uruchamiaj razem z Windows”, motyw („Jak w Windows” — według ustawienia Windows "
        "„tryb aplikacji”, „Ciemny” albo „Jasny”) i język („Jak w Windows”, polski albo angielski). Nowy "
        "motyw i język wymagają ponownego uruchomienia — po ich zmianie przycisk „Zapisz” zmienia się na "
        "„Zapisz i uruchom ponownie” i aplikacja sama się zamyka i otwiera.",
    ]),
    ("Zgłoś coś", [
        "Przycisk „Zgłoś coś” (pod „Pomoc”) otwiera okno, w którym opiszesz błąd, pomysł albo uwagę. "
        "„Wyślij” od razu przesyła zgłoszenie autorowi — z wersją aplikacji i Windows, a jeśli "
        "zaznaczysz, także z ostatnimi wpisami logu. Jeśli chcesz odpowiedzi, wpisz swój e-mail "
        "(nieobowiązkowe). Gdy wysłanie się nie uda (np. brak internetu), możesz spróbować ponownie "
        "albo skopiować treść przyciskiem „Kopiuj treść” i wysłać ją później.",
    ]),
    ("Twoje dane", [
        "Wszystko jest zapisywane lokalnie w folderze %USERPROFILE%\\.trainers2connect: ustawienia, historia "
        "wysyłek, nazwy, tokeny logowania do Garmina, Zwifta, MyWhoosh i Stravy (oraz Client ID/Secret aplikacji API "
        "Stravy), stare nazwy zmienione w Garmin Connect (renames.json), dziennik podmian (journal.json) "
        "i dziennik błędów (app.log). Kopie aktywności usuniętych przy podmianie są "
        "w podfolderze „Kopie aktywności”, a kopia dawnych nazw w „Kopie nazw” (folder wybrany w Ustawieniach).",
        "Hasła nie są nigdzie zapisywane. Tokeny nie są szyfrowane — kto ma dostęp do Twojego konta "
        "Windows, mógłby ich użyć. „Wyloguj” usuwa token. Po odinstalowaniu aplikacji folder zostaje "
        "(ponowna instalacja nie wymaga logowania); możesz go usunąć ręcznie.",
    ]),
    ("Ograniczenia", [
        "Połączenia z Garminem, Zwiftem i MyWhoosh korzystają z nieoficjalnych interfejsów (tych samych co "
        "ich aplikacje i strony). Jeśli serwis je zmieni, logowanie albo wysyłka mogą przestać działać — "
        "przetworzone pliki zawsze można zaimportować ręcznie (connect.garmin.com/modern/import-data).",
        "Jeśli Zwift lub MyWhoosh jest też bezpośrednio połączony z Garmin Connect, ten sam trening pojawi się dwa razy.",
    ]),
]
