**Polski** · English version below

Trainers2Connect (dawniej Zwift2Garmin) wysyła treningi ze Zwifta i MyWhoosh do Garmin Connect jako nagrane wybranym urządzeniem Garmin, dzięki czemu zaliczają się wyzwania i odznaki. Moc, tętno, kadencja, prędkość i trasa pozostają bez zmian, a zawartość oryginalnych plików nie jest zmieniana.

### Nowości w 1.1

#### Poprawki

- **Bezpieczniejsza podmiana.** Zanim aplikacja usunie starą aktywność, sprawdza, czy nowa nadal jest w Garmin Connect. W wersji 1.0 jazda mogła stamtąd zniknąć, jeśli podmiana została przerwana po wysłaniu nowej aktywności, a potem ta nowa została usunięta ręcznie. Kopia na dysku zostawała.
- Jazdę, której podmianę cofnięto, można podmienić jeszcze raz.
- Zamknięcie okna zawsze chowa aplikację do zasobnika obok zegara, także przy wyłączonej pracy w tle. Kończy ją prawy klik na ikonie → *Zakończ*.

#### Dla tych, którzy nagrywają jazdy także zegarkiem

- **Dołącz dane z zegarka** (okno *Podmiana aktywności w Garmin Connect*, domyślnie wyłączone): jazda nagrana równolegle zegarkiem Garmin trafia do Garmin Connect jako jedna aktywność z trasą i dystansem z pliku jazdy oraz tętnem, mocą, staminą, oddechem i HRV z zegarka.
- **To dodatek, a nie konieczność.** Do obciążenia treningowego wystarczy zwykłe wysłanie pliku z tętnem. Minuty intensywne dolicza jednak zegarek, a nie plik jazdy: najpewniej z nagranej aktywności, a bez niej z pomiaru tętna na nadgarstku, który przy jeździe na trenażerze bywa zaniżony.
- Jedno nagranie z zegarka może objąć kilka jazd, np. rozgrzewkę i wyścig. Każda pozostaje osobną aktywnością z własnymi danymi.
- Krótkie zaniki mocy w nagraniu i brakujące sekundy uzupełnia plik jazdy, a różnicę zegarów aplikacja wyrównuje sama.
- Efekt treningowy i obciążenie liczy Garmin. Można też przenieść je z zegarka.
- Jazdy podmienione wcześniej można uzupełnić danymi z zegarka z kopii na dysku, bez cofania podmiany.

Sprawdzono w Garmin Connect z zegarkiem fēnix 7X Pro i jazdami ze Zwifta: obciążenie i minuty intensywne policzyły się raz. Przy innym zegarku albo jazdach z MyWhoosh zacznij od jednej jazdy.

### Pobieranie

| Plik | Dla kogo |
| --- | --- |
| **Trainers2Connect-Setup-1.1.exe** | instalator (zalecany), nie wymaga uprawnień administratora |
| **Trainers2Connect-1.1-portable.zip** | wersja bez instalacji: rozpakuj cały folder i uruchom `Trainers2Connect.exe` |
| SHA256SUMS.txt | sumy kontrolne obu plików |

Wymagany jest Windows 10 lub 11 (64-bit).

**Windows może pokazać ostrzeżenie „System Windows ochronił ten komputer”**, bo program nie jest podpisany cyfrowo. Kliknij *Więcej informacji → Uruchom mimo to*. Kod źródłowy jest w tym repozytorium.

### Co potrafi

- **Wysyłka do Garmin Connect** z plików zapisanych przez Zwifta na dysku albo pobranych z konta Zwift, także gdy jeździsz na telefonie lub Apple TV.
- **MyWhoosh**: po zalogowaniu nowe treningi pobierają się z konta same.
- **Wybór urządzenia**: trenażery Tacx, liczniki Edge, zegarki albo własne ID produktu.
- **Praca w tle**: nowe treningi wysyłają się same, z powiadomieniem Windows.
- **Scalanie** treningów z jednego dnia, np. rozgrzewki i wyścigu, w jedną aktywność.
- **Nazwy ze Stravy** w Garmin Connect, dla nowych aktywności lub całej historii, z możliwością cofnięcia.
- **Podmiana jazd** nagranych zegarkiem na te z plików Zwifta lub MyWhoosh, także z dołączonymi danymi z zegarka, z kopią zapasową i możliwością cofnięcia.
- Język polski i angielski, motyw jasny i ciemny.

### Zanim zaczniesz

- **Masz już Zwift2Garmin?** Zainstaluj nową wersję na starą. Ustawienia, logowania i historia zostają.
- **Wyłącz bezpośrednie połączenie Zwift → Garmin Connect** (i innych platform, jeśli je masz), inaczej każdy trening pojawi się dwa razy.
- **Lista pokazuje na początku ostatnie 30 dni.** Starsze treningi zobaczysz po zmianie okresu nad listą i kliknięciu *Odśwież*.
- **Podmianę zacznij od jednej jazdy** i sprawdź wynik. Usunięta aktywność wraca z kopii jako nowa, bez komentarzy, polubień, zdjęć, sprzętu i notatek.
- **Nazwy ze Stravy** wymagają własnej, darmowej aplikacji API Stravy. Instrukcja jest w Pomocy (F1).

### Twoje dane

Hasła nie są zapisywane. Tokeny logowania i ustawienia zostają na Twoim komputerze, w `%USERPROFILE%\.trainers2connect`. Tokeny nie są szyfrowane, więc nie udostępniaj tego folderu.

### Ograniczenia

Połączenia z Garminem, Zwiftem i MyWhoosh korzystają z nieoficjalnych interfejsów i mogą przestać działać po zmianach po ich stronie. Przetworzone pliki można wtedy [zaimportować ręcznie](https://connect.garmin.com/modern/import-data).

Błędy i pomysły zgłaszaj przyciskiem **Zgłoś coś** w aplikacji.

To niezależny projekt, niezwiązany z firmami Garmin, Zwift, MyWhoosh ani Strava. Licencja: [MIT](https://github.com/Jacurr/Trainers2Connect/blob/main/LICENSE).

---

## English

Trainers2Connect (formerly Zwift2Garmin) uploads your Zwift and MyWhoosh workouts to Garmin Connect as if recorded by the Garmin device you choose, so challenges and badges count. Power, heart rate, cadence, speed and route stay unchanged, and the contents of the original files are not changed.

### New in 1.1

#### Fixes

- **Safer replacement.** Before deleting the old activity, the app checks that the new one is still in Garmin Connect. In 1.0 a ride could disappear from there if the replacement was interrupted after the new activity was uploaded and that new activity was then deleted by hand. The backup on disk was kept.
- A ride whose replacement was undone can be replaced again.
- Closing the window always hides the app to the system tray, even with background mode off. To quit, right-click the icon → *Quit*.

#### If you also record rides with a watch

- **Add watch data** (the *Replace activities in Garmin Connect* window, off by default): a ride you also recorded with a Garmin watch goes to Garmin Connect as one activity, with route and distance from the ride file and heart rate, power, stamina, respiration and HRV from the watch.
- **It is an extra, not a must.** For training load, simply uploading a file with heart rate is enough. Intensity minutes, however, come from the watch, not from the ride file: most reliably from a recorded activity, otherwise from the wrist heart rate, which can read too low on an indoor trainer.
- One watch recording can cover several rides, e.g. a warm-up and a race. Each stays a separate activity with its own data.
- Short power dropouts and missing seconds in the recording are filled in from the ride file, and clock differences are corrected automatically.
- Garmin calculates the training effect and load. You can also copy them from the watch.
- Rides replaced earlier can get watch data from the backups on disk, without undoing the replacement.

Checked in Garmin Connect with a fēnix 7X Pro and Zwift rides: training load and intensity minutes were counted once. With another watch or MyWhoosh rides, start with a single ride.

### Downloads

| File | Who it is for |
| --- | --- |
| **Trainers2Connect-Setup-1.1.exe** | installer (recommended), no administrator rights needed |
| **Trainers2Connect-1.1-portable.zip** | no installation: extract the whole folder and run `Trainers2Connect.exe` |
| SHA256SUMS.txt | checksums of both files |

Requires Windows 10 or 11 (64-bit).

**Windows may show a “Windows protected your PC” warning** because the app is not digitally signed. Click *More info → Run anyway*. The source code is in this repository.

### Features

- **Upload to Garmin Connect** from files Zwift saved on disk or downloaded from your Zwift account, including rides done on a phone or Apple TV.
- **MyWhoosh**: once you log in, new workouts download from your account by themselves.
- **Choice of device**: Tacx trainers, Edge bike computers, watches or a custom product ID.
- **Background mode**: new workouts upload by themselves, with a Windows notification.
- **Merging** workouts from one day, e.g. a warm-up and a race, into a single activity.
- **Strava names** in Garmin Connect, for new activities or your whole history, with undo.
- **Replacing rides** recorded with a watch with the ones from Zwift or MyWhoosh files, optionally with watch data added, with a backup and undo.
- Polish and English interface, light and dark theme.

### Before you start

- **Already using Zwift2Garmin?** Install the new version over it. Settings, logins and history are kept.
- **Turn off the direct Zwift → Garmin Connect connection** (and those of other platforms, if you use them), otherwise every workout will appear twice.
- **The list starts with the last 30 days.** To see older workouts, change the period above the list and click *Refresh*.
- **Replace a single ride first** and check the result. A deleted activity comes back from the backup as a new one, without comments, likes, photos, gear and notes.
- **Strava names** need your own free Strava API application. Help (F1) explains how to create it.

### Your data

Passwords are not stored. Login tokens and settings stay on your computer, in `%USERPROFILE%\.trainers2connect`. The tokens are not encrypted, so do not share that folder.

### Limitations

The Garmin, Zwift and MyWhoosh connections use unofficial interfaces and may stop working when those services change. You can then [import the processed files by hand](https://connect.garmin.com/modern/import-data).

Report bugs and ideas with the **Send feedback** button in the app.

This is an independent project, not affiliated with Garmin, Zwift, MyWhoosh or Strava. License: [MIT](https://github.com/Jacurr/Trainers2Connect/blob/main/LICENSE).
