# Trainers2Connect

![Główne okno aplikacji: połączone konta Garmin, Strava, Zwift i MyWhoosh, wybór urządzenia i lista treningów ze statusem wysyłki](docs/ekran-glowny.png)

Aplikacja okienkowa, która:

1. pokazuje treningi (pliki `.fit`) z **folderów Zwifta na komputerze** albo pobrane z kont Zwift i MyWhoosh,
2. zmienia w pliku **podpis urządzenia** na Garmin (domyślnie trenażer Tacx NEO 2T Smart —
   produkt `4267`, nr seryjny `1234567890`, jak we wzorcu), nie ruszając żadnych danych treningowych.
   Na liście **Urządzenie** w głównym oknie (albo w *Ustawieniach*) można wybrać inny trenażer Tacx, licznik Edge albo zegarek
   (numery modeli z oficjalnego Garmin FIT SDK) lub wpisać własne ID produktu,
3. **importuje** plik do Garmin Connect, a gdy to się nie uda — zostawia gotowy plik do ręcznego importu.

<p align="center">
  <a href="docs/kroki.png"><img src="docs/kroki.png" width="24%" alt="Trzy kroki: połącz konta, zaznacz treningi, wyślij"></a>
  <a href="docs/automat.png"><img src="docs/automat.png" width="24%" alt="Praca w tle: aplikacja sama znajduje nowe treningi i wysyła je do Garmin Connect"></a>
  <a href="docs/podmiana.png"><img src="docs/podmiana.png" width="24%" alt="Podmiana jazd z zegarka na jazdy ze Zwifta albo MyWhoosh, z kopią zapasową i opcją dołączenia danych z zegarka"></a>
  <a href="docs/nazwy.png"><img src="docs/nazwy.png" width="24%" alt="Te same nazwy aktywności w Garmin Connect co na Stravie"></a>
</p>
<p align="center"><sub>Kliknij obrazek, żeby go powiększyć. Treningi na obrazkach są przykładowe.</sub></p>

## Instalacja

**Instalator (Windows 10/11, 64-bit):** pobierz `Trainers2Connect-Setup-<wersja>.exe` z zakładki
[Releases](https://github.com/Jacurr/Trainers2Connect/releases/latest) i uruchom go. Instaluje się
dla bieżącego użytkownika (bez uprawnień administratora) do `%LOCALAPPDATA%\Programs\Trainers2Connect`,
dodaje skrót w menu Start (opcjonalnie na pulpicie) i pozycję do odinstalowania w *Ustawieniach
Windows → Aplikacje*. Python nie jest potrzebny. Plik nie jest podpisany cyfrowo, więc Windows
SmartScreen może pokazać ostrzeżenie — *Więcej informacji → Uruchom mimo to*.
Ustawienia, logowania i historia (`%USERPROFILE%\.trainers2connect`) zostają po odinstalowaniu.

**Budowanie instalatora:** `packaging\build.ps1` (PyInstaller + Inno Setup 6; wersja z `__version__`
w `app.py`).

**Uruchamianie ze źródeł:**

```powershell
python -m pip install --user -r requirements.txt
```

## Uruchomienie

Dwuklik na `Trainers2Connect.pyw` albo:

```powershell
python app.py
```

## Skąd aplikacja bierze treningi

Na górze **Ustawień** wybiera się źródło plików `.fit`:

- **z folderu** — zaznacz jeden albo oba foldery: nowy (`%LOCALAPPDATA%\Zwift\Activities`, od kwietnia
  2026) i stary (`Dokumenty\Zwift\Activities`). Ścieżki można zmienić przyciskiem **Wybierz…**; plik
  obecny w obu folderach liczy się raz.
- **z feedu** — aplikacja pobiera pliki z konta Zwift (wymaga zalogowania) z podanej liczby ostatnich dni
  (domyślnie 30) do osobnego folderu.

**MyWhoosh** — z konta. Po zalogowaniu (kafelek **Połącz z MyWhoosh** u góry okna) pliki `.fit` trafiają do
`Dokumenty\Trainers2Connect\Feed MyWhoosh` i są na liście obok treningów Zwift. Folder i liczbę dni zmienia się
w Ustawieniach.

- Logujesz się na stronie MyWhoosh w osobnym oknie (`mywhoosh_login.py`, wymaga WebView2 — jest w Windows 11).
  Logowanie jak w grze (tylko gdy okno nie działa) MyWhoosh odrzuca, jeśli konto jest otwarte na innym urządzeniu.
- MyWhoosh oddaje czasem tylko GPX — takiej jazdy aplikacja nie pobierze. Tokenu nie da się odświeżyć,
  więc po jego wygaśnięciu trzeba zalogować się ponownie.

Pola **Pokaż treningi: Zwift, MyWhoosh** nad listą ukrywają treningi z danego źródła (tylko na liście —
automatyczna wysyłka działa dalej). Pliki dodane ręcznie widać zawsze.

**Odśwież** w głównym oknie wczytuje treningi ponownie i pokazuje te z okresu wpisanego obok
(**Okres od … do …**; na początku ostatnie 30 dni, potem ostatnio ustawiony okres). Kliknięcie nagłówka kolumny sortuje listę.

Plik `inProgressActivity.fit` (trwająca lub przerwana jazda) jest pomijany, a krótkie przejazdy
(< 2 min, np. puste pliki po przerwanym starcie) są ukryte — pokaże je przełącznik
**Pokaż krótkie / puste** (wtedy są wyszarzone, a *Zaznacz niewysłane* i tak je pomija). Pojedynczy plik spoza folderu dodasz przyciskiem **Dodaj plik…**.
**Wyczyść krótkie** (prawy dolny róg) przenosi takie pliki z folderu i wybranego okresu do Kosza Windows, po potwierdzeniu.
Pliki nieczytelne i zapisane w ostatnich 5 minutach zostają.

## Nazwa aktywności

Plik FIT (także pobrany z feedu — jest identyczny z plikiem na dysku) nie zawiera nazwy aktywności.
Nazwa z feedu jest tylko na serwerze Zwifta.

**Połącz ze Zwift** (e-mail i hasło do zwift.com) — aplikacja pobiera listę Twoich
aktywności z konta Zwift i przypisuje ich nazwy do plików po godzinie startu (±15 min, każda
aktywność do jednego pliku). Dzieje się to przy starcie i przy każdym *Odśwież*. Hasło nie jest
zapisywane — tylko token w `%USERPROFILE%\.trainers2connect\zwift_tokens.json`. To nieoficjalne API
(to samo co aplikacja Zwift Companion) — jeśli przestanie działać, zostają nazwy automatyczne.

Bez logowania do Zwifta (albo dla plików bez dopasowania) aplikacja układa nazwę sama:

- **świat** — z pierwszego punktu GPS (Watopia, Makuri Islands, Francja, Nowy Jork, Londyn,
  Richmond, Paryż, Innsbruck, Yorkshire, Szkocja, Crit City; nierozpoznany → „Zwift”),
- **trening / jazda** — „trening”, gdy w większości punktów jest moc docelowa (trening strukturalny).

**Dwuklik na nazwie** pozwala ją zmienić (Enter zapisuje, Esc anuluje, pusta = automatyczna).
Po wysyłce aplikacja odszukuje aktywność w Garmin Connect po godzinie startu, nadaje jej tę nazwę
i zapisuje link — dwuklik na statusie „wysłano” otwiera aktywność w przeglądarce.

## Użycie

1. **Połącz z Garmin** — e-mail i hasło (oraz kod MFA, jeśli masz włączony).
   Hasło nie jest zapisywane; biblioteka zapisuje tylko token w
   `%USERPROFILE%\.trainers2connect\garmin_tokens.json`, więc kolejne uruchomienia nie pytają o hasło.
   Kafelek pokazuje wtedy **✓ Garmin połączony**; kliknięcie go pozwala się wylogować.
2. Zaznacz treningi kwadracikami w pierwszej kolumnie albo kliknij **Zaznacz niewysłane**.
   Kwadracik w nagłówku zaznacza/odznacza wszystko, spacja przełącza zaznaczone wiersze.
3. **Przetwórz zaznaczone.**

**Scal i przetwórz** łączy zaznaczone treningi z jednego dnia (np. rozgrzewkę i wyścig) w jeden plik
`*_scalone_garmin.fit`. Do Garmin Connect trafia wtedy jedna aktywność:
- przerwa między jazdami jest zapisana jako pauza;
- dystans, czas jazdy, kalorie i przewyższenie się sumują;
- średnie są ważone czasem jazdy;
- okrążenia z każdej jazdy zostają.

Jeśli te jazdy są już w Garmin Connect, aplikacja może je stamtąd usunąć, gdy scalony trening już tam jest (`merge_send.py`).
Na Stravie może wpisać scalonemu treningowi nazwę i opisy pojedynczych jazd, np. nazwy tras (`strava_merge.py`).

Pliki z nowym podpisem (`*_garmin.fit`) trafiają do podfolderu `Przetworzone pliki` w folderze z Ustawień
(domyślnie `Dokumenty\Trainers2Connect`). Obok są kopie zapasowe: `Kopie aktywności` (usunięte z Garmin Connect
przy podmianie) i `Kopie nazw` (dawne nazwy aktywności). Oryginały w folderze
Zwifta nie są zmieniane. Aplikacja pamięta, co już wysłała (kolumna *Status*), i pyta przed
ponowną wysyłką.

**Podmiana aktywności w Garmin Connect** zamienia jazdy nagrane równolegle zegarkiem na te same jazdy z plików
Zwifta albo MyWhoosh: kopia starej aktywności → wysyłka pliku → usunięcie starej (można cofnąć). Z opcją **Dołącz dane z
zegarka** jazda zachowuje trasę i dystans z pliku, a tętno, moc, staminę, oddech i HRV dostaje z nagrania zegarka
(`watch_merge.py`); jedno nagranie może objąć kilka jazd. Efekt treningowy i obciążenie liczy Garmin. Jazdy podmienione
wcześniej można uzupełnić z kopii nagrań, bez cofania podmiany.

Przycisk **Pomoc** (albo F1) otwiera opis wszystkich funkcji.

## TSS, IF i moc znormalizowana

Zwift i MyWhoosh nie zapisują w pliku jazdy FTP, więc Garmin Connect nie pokazuje przy niej TSS ani IF. Aplikacja liczy
z mocy TSS, IF i moc znormalizowaną i dopisuje je do każdej wysyłanej jazdy (`power_stats.py`) — także automatycznie,
przy scalaniu i podmianie.

FTP pobiera z profilu platformy, z której jest jazda (gdy nie jest połączona — z drugiej): po uruchomieniu, po
**Odśwież** i przed wysyłką. W **Ustawieniach → Moc progowa (FTP)** można wpisać własne; puste pole **Własne** wyłącza TSS.
To samo FTP dostają jazdy z danymi z zegarka, bo wartość w zegarku bywa nieaktualna albo zaniżona (zaniki mocy w
nagraniach); z zegarka jest brana tylko wtedy, gdy innej nie ma. Plik Zwifta lub MyWhoosh, który ma już własny TSS, zostaje bez zmian.

## Automatyczne wysyłanie w tle

Przełącznik **Automatycznie przetwarzaj nowe treningi do GC** po prawej stronie paska nad listą (albo *Ustawienia → Praca w tle*), co kilka minut
(1–30, domyślnie 5) sprawdza folder i sam wysyła nowe treningi do Garmina, z powiadomieniem Windows.

- Wysyłane są tylko treningi zapisane **po włączeniu** opcji, pełne (nie krótkie) i odczekane 90 s
  od ostatniego zapisu. Starsze niewysłane wyślij ręcznie.
- Gdy jesteś zalogowany do Zwifta, aplikacja czeka do 15 min na nazwę z feedu.
- Nieudana wysyłka (np. brak internetu) jest ponawiana co ok. 20 min, najwyżej 6 razy; potem — albo od razu, gdy Garmin
  odrzuci plik — powiadomienie, a trening czeka na ręczną wysyłkę. Brak logowania do Garmina oznacza jedno
  powiadomienie zamiast okna logowania.
- Zamknięcie okna zawsze chowa aplikację do zasobnika obok zegara, także przy wyłączonym automacie (menu: Pokaż okno,
  Sprawdź nowe treningi teraz, Zakończ).
- **Uruchamiaj razem z Windows** dodaje wpis w `HKCU\...\Run` (start z `--tray`, od razu w zasobniku).
  Odinstalowanie usuwa ten wpis.
- Działa tylko jedna kopia aplikacji: ponowne uruchomienie pokazuje okno już działającej.

## Tryby wysyłki do Garmina

- **Import (domyślny)** — endpoint importu Garmin Connect Mobile.
- **Zwykły upload** — jak import przez stronę www.

Jeśli masz połączenie Garmin → Strava, Garmin może przekazać jazdę dalej, także w trybie importu. Gdy Strava ma już
tę samą jazdę ze Zwifta, odrzuca ją jako duplikat. Dlatego jazda z danymi z zegarka zachowuje datę utworzenia pliku jazdy.

## Ważne ograniczenia

- Biblioteka `garminconnect` jest nieoficjalna. Garmin zmieniał już logowanie (marzec 2026)
  i może to zrobić ponownie — wtedy zaktualizuj ją
  (`python -m pip install --user -U garminconnect`) albo importuj pliki ręcznie na
  <https://connect.garmin.com/modern/import-data>.
- Jeśli Zwift jest też bezpośrednio połączony z Garmin Connect, ten sam trening pojawi się
  dwa razy — wyłącz to połączenie albo usuń wersję ze Zwifta.

## Pliki aplikacji

| Plik | Zawartość |
|---|---|
| `%USERPROFILE%\.trainers2connect\config.json` | ustawienia (folder, podpis, tryb, FTP) |
| `%USERPROFILE%\.trainers2connect\history.json` | historia wysłanych treningów |
| `%USERPROFILE%\.trainers2connect\summary_cache.json` | podsumowania plików (szybsze wczytywanie listy) |
| `%USERPROFILE%\.trainers2connect\names.json` | nazwy aktywności zmienione ręcznie |
| `%USERPROFILE%\.trainers2connect\zwift_names.json` | nazwy pobrane z feedu Zwifta |
| `%USERPROFILE%\.trainers2connect\zwift_tokens.json` | token logowania do Zwifta |
| `%USERPROFILE%\.trainers2connect\mywhoosh_tokens.json` | token logowania do MyWhoosh |
| `%USERPROFILE%\.trainers2connect\mywhoosh_device.txt` | losowy identyfikator tej instalacji dla MyWhoosh |
| `%USERPROFILE%\.trainers2connect\garmin_tokens.json` | token logowania do Garmina |
| `%USERPROFILE%\.trainers2connect\strava_tokens.json` | token logowania do Stravy i Client ID/Secret Twojej aplikacji API |
| `%USERPROFILE%\.trainers2connect\renames.json` | dawne nazwy zmienione w Garmin Connect (do cofania) |
| `%USERPROFILE%\.trainers2connect\journal.json` | dziennik podmian (wznawianie i cofanie) |
| `%USERPROFILE%\.trainers2connect\app.log` | dziennik błędów (tylko wersja .exe) |

Kolejność nazw: zmieniona ręcznie → z feedu Zwifta → automatyczna.

## Narzędzie wiersza poleceń

Sama zmiana podpisu, bez Garmina:

```powershell
python fit_signature.py wejscie.fit wyjscie.fit --product 4267 --serial 1234567890
```

## Testy

```powershell
python -m unittest discover -s tests
```

Część testów wymaga prawdziwej jazdy ze Zwifta, której nie ma w repozytorium, i bez niej jest pomijana. Plik wskazuje
zmienna `ZWIFT_FIT` (testy sprawdzają wartości z jednej konkretnej jazdy — treningu „Cadence in Control”).
Test porównania ze wzorcem uruchamia się, gdy zmienna `SAMPLE_FIT` wskazuje plik-wzorzec.

## Licencja

Kod aplikacji: [MIT](LICENSE). Instalator i wersja przenośna zawierają też biblioteki innych autorów na ich własnych
licencjach (m.in. `pystray` — LGPLv3); teksty licencji są w podfolderach `_internal\*.dist-info`.

To niezależny projekt, niezwiązany z firmami Garmin, Zwift, MyWhoosh ani Strava.
