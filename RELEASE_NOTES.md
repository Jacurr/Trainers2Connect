**Polski** · English version below

Trainers2Connect wysyła treningi ze Zwifta i MyWhoosh do Garmin Connect jako nagrane wybranym urządzeniem Garmin, dzięki czemu zaliczają się wyzwania i odznaki. Moc, tętno, kadencja, prędkość i trasa pozostają bez zmian, a zawartość oryginalnych plików nie jest zmieniana.

### Nowości w 1.3

- **Nowe okno scalania.** Przy każdej jeździe widać świat Zwifta, a kwadracikami wybierasz, które połączyć, np. tylko te z Watopii. Obok są statystyki scalonego treningu (z TSS), szkic trasy i lista jazd, które stracą ślad GPS.
- **Poprawny czas scalonych jazd z MyWhoosh** i z danymi z zegarka. Scalony trening miał za krótki czas całkowity i pauzę w złym miejscu, a aplikacja nie zauważała, że jazdy się nakładają.
- **Trasy z sąsiednich światów Zwifta zostają razem po scaleniu**, np. z Watopii i Makuri Islands albo z Londynu i Paryża (do 350 km od startu najdłuższej jazdy). Wcześniej zostawała tylko jedna.
- **Nowe zegarki na liście urządzeń:** cała seria fēnix 9 (także Pro i Pro Solar), Enduro, Enduro 2 i Enduro 4 oraz Forerunner 935, 945 i 945 LTE.

### Pobieranie

| Plik | Dla kogo |
| --- | --- |
| **Trainers2Connect-Setup-1.3.exe** | instalator (zalecany), nie wymaga uprawnień administratora |
| **Trainers2Connect-1.3-portable.zip** | wersja bez instalacji: rozpakuj cały folder i uruchom `Trainers2Connect.exe` |
| SHA256SUMS.txt | sumy kontrolne obu plików |

Wymagany jest Windows 10 lub 11 (64-bit).

**Windows może pokazać ostrzeżenie „System Windows ochronił ten komputer”**, bo program nie jest podpisany cyfrowo. Kliknij *Więcej informacji → Uruchom mimo to*. Kod źródłowy jest w tym repozytorium.

### Co potrafi

- **Wysyłka do Garmin Connect** z plików zapisanych przez Zwifta na dysku albo pobranych z konta Zwift, także gdy jeździsz na telefonie lub Apple TV.
- **MyWhoosh**: po zalogowaniu nowe treningi pobierają się z konta same.
- **Wybór urządzenia**: trenażery Tacx, liczniki Edge, zegarki albo własne ID produktu.
- **TSS, IF i moc znormalizowana** liczone z FTP z Twojego profilu Zwift lub MyWhoosh.
- **Praca w tle**: nowe treningi wysyłają się same, z powiadomieniem Windows.
- **Scalanie** treningów z jednego dnia, np. rozgrzewki i wyścigu, w jedną aktywność.
- **Nazwy ze Stravy** w Garmin Connect, dla nowych aktywności lub całej historii, z możliwością cofnięcia.
- **Podmiana jazd** nagranych zegarkiem na te z plików Zwifta lub MyWhoosh, także z dołączonymi danymi z zegarka, z kopią zapasową i możliwością cofnięcia.
- Język polski i angielski, motyw jasny i ciemny.

### Zanim zaczniesz

- **Wyłącz bezpośrednie połączenie Zwift → Garmin Connect** (i innych platform, jeśli je masz), inaczej każdy trening pojawi się dwa razy.
- **Lista pokazuje na początku ostatnie 30 dni.** Starsze treningi zobaczysz po zmianie okresu nad listą i kliknięciu *Odśwież*.
- **Podmianę zacznij od jednej jazdy** i sprawdź wynik. Usunięta aktywność wraca z kopii jako nowa, bez komentarzy, polubień, zdjęć, sprzętu i notatek.
- **Nazwy ze Stravy i przenoszenie opisów** wymagają własnej aplikacji API Stravy, a od czerwca 2026 do jej używania zwykle także płatnej subskrypcji Stravy. Instrukcja jest w Pomocy (F1). Reszta programu działa bez Stravy.

### Twoje dane

Hasła nie są zapisywane. Tokeny logowania i ustawienia zostają na Twoim komputerze, w `%USERPROFILE%\.trainers2connect`. Tokeny nie są szyfrowane, więc nie udostępniaj tego folderu.

### Ograniczenia

Połączenia z Garminem, Zwiftem i MyWhoosh korzystają z nieoficjalnych interfejsów i mogą przestać działać po zmianach po ich stronie. Przetworzone pliki można wtedy [zaimportować ręcznie](https://connect.garmin.com/modern/import-data).

Błędy i pomysły zgłaszaj przyciskiem **Zgłoś coś** w aplikacji.

To niezależny projekt, niezwiązany z firmami Garmin, Zwift, MyWhoosh ani Strava. Licencja: [MIT](https://github.com/Jacurr/Trainers2Connect/blob/main/LICENSE).

---

## English

Trainers2Connect uploads your Zwift and MyWhoosh workouts to Garmin Connect as if recorded by the Garmin device you choose, so challenges and badges count. Power, heart rate, cadence, speed and route stay unchanged, and the contents of the original files are not changed.

### New in 1.3

- **New merge window.** It shows the Zwift world of each ride, and the checkboxes let you choose which ones to combine, e.g. only those from Watopia. Next to them are the stats of the merged workout (with TSS), a sketch of the route and a list of the rides that will lose their GPS track.
- **Correct time of merged MyWhoosh rides** and rides with watch data. The merged workout had too short a total time and a pause in the wrong place, and the app did not notice overlapping rides.
- **Routes from neighbouring Zwift worlds stay together after merging**, e.g. Watopia and Makuri Islands or London and Paris (within 350 km of the start of the longest ride). Previously only one was kept.
- **New watches on the device list:** the whole fēnix 9 series (including Pro and Pro Solar), Enduro, Enduro 2 and Enduro 4, and Forerunner 935, 945 and 945 LTE.

### Downloads

| File | Who it is for |
| --- | --- |
| **Trainers2Connect-Setup-1.3.exe** | installer (recommended), no administrator rights needed |
| **Trainers2Connect-1.3-portable.zip** | no installation: extract the whole folder and run `Trainers2Connect.exe` |
| SHA256SUMS.txt | checksums of both files |

Requires Windows 10 or 11 (64-bit).

**Windows may show a “Windows protected your PC” warning** because the app is not digitally signed. Click *More info → Run anyway*. The source code is in this repository.

### Features

- **Upload to Garmin Connect** from files Zwift saved on disk or downloaded from your Zwift account, including rides done on a phone or Apple TV.
- **MyWhoosh**: once you log in, new workouts download from your account by themselves.
- **Choice of device**: Tacx trainers, Edge bike computers, watches or a custom product ID.
- **TSS, IF and normalized power** calculated with the FTP from your Zwift or MyWhoosh profile.
- **Background mode**: new workouts upload by themselves, with a Windows notification.
- **Merging** workouts from one day, e.g. a warm-up and a race, into a single activity.
- **Strava names** in Garmin Connect, for new activities or your whole history, with undo.
- **Replacing rides** recorded with a watch with the ones from Zwift or MyWhoosh files, optionally with watch data added, with a backup and undo.
- Polish and English interface, light and dark theme.

### Before you start

- **Turn off the direct Zwift → Garmin Connect connection** (and those of other platforms, if you use them), otherwise every workout will appear twice.
- **The list starts with the last 30 days.** To see older workouts, change the period above the list and click *Refresh*.
- **Replace a single ride first** and check the result. A deleted activity comes back from the backup as a new one, without comments, likes, photos, gear and notes.
- **Strava names and copying descriptions** need your own Strava API application and, since June 2026, usually also a paid Strava subscription to use it. Help (F1) explains how to set it up. The rest of the app works without Strava.

### Your data

Passwords are not stored. Login tokens and settings stay on your computer, in `%USERPROFILE%\.trainers2connect`. The tokens are not encrypted, so do not share that folder.

### Limitations

The Garmin, Zwift and MyWhoosh connections use unofficial interfaces and may stop working when those services change. You can then [import the processed files by hand](https://connect.garmin.com/modern/import-data).

Report bugs and ideas with the **Send feedback** button in the app.

This is an independent project, not affiliated with Garmin, Zwift, MyWhoosh or Strava. License: [MIT](https://github.com/Jacurr/Trainers2Connect/blob/main/LICENSE).
