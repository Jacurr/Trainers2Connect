"""Tłumaczenie interfejsu na angielski: tekst polski (jak w kodzie, w tr()) → angielski.

Generowane z listy tekstów w kodzie; nowy tekst w tr() bez wpisu tutaj pokazuje się po polsku
(test tests/test_i18n.py to wykrywa)."""

EN: dict[str, str] = {
    # app.py
    "Automatycznie zmieniaj nazwy nowych treningów w GC":
        "Automatically rename new workouts in GC",
    "Zwift: zalogowano. Pobieram nazwy aktywności z całego feedu…":
        "Zwift: logged in. Fetching activity names from the whole feed…",
    "Strava: otwieram stronę zgody w przeglądarce — kliknij tam „Autoryzuj” (czekam do 3 min; przycisk „Przerwij” kończy czekanie).":
        "Strava: opening the consent page in your browser — click “Authorize” there (waiting up to 3 min; the “Abort” button stops waiting).",
    "Garmin: zalogowano. Logowanie zapisane — następnym razem nie trzeba podawać hasła.":
        "Garmin: logged in. Login saved — no need to enter the password next time.",
    "Zakończono.":
        "Done.",
    "Scal i przetwórz":
        "Merge and process",
    " Strava nie jest połączona — są tylko nazwy ze Zwifta.":
        " Strava is not connected — only Zwift names are available.",
    "Garmin: pobieram listę aktywności…":
        "Garmin: fetching the activity list…",
    "Zaloguj":
        "Log in",
    "Połącz":
        "Connect",
    "Przydało się? Postaw mi kawę! ☕":
        "Found it useful? Buy me a coffee! ☕",
    "Zaznacz niewysłane":
        "Select unsent",
    "Dodaj plik…":
        "Add file…",
    "Odśwież":
        "Refresh",
    "Nazwa":
        "Name",
    "Dystans":
        "Distance",
    "Czas":
        "Time",
    "Wznios":
        "Elevation",
    "Śr. moc":
        "Avg power",
    "Śr. tętno":
        "Avg HR",
    "Data":
        "Date",
    "Status":
        "Status",
    "Przetwórz zaznaczone":
        "Process selected",
    "Wyczyść krótkie (888)":
        "Clean up short (888)",
    "Zwift: loguję…":
        "Zwift: logging in…",
    "Automatyczne wysyłanie wyłączone.":
        "Automatic upload turned off.",
    "Automatyczne nazwy ze Stravy wyłączone.":
        "Automatic Strava names turned off.",
    "Auto: trwa inne zadanie — spróbuj za chwilę.":
        "Auto: another task is running — try again in a moment.",
    "Auto: automatyczne wysyłanie jest wyłączone — włącz je przełącznikiem.":
        "Auto: automatic upload is off — turn it on with the switch.",
    "plik ma już podpis Garmina":
        "file already has a Garmin signature",
    "krótki / pusty":
        "short / empty",
    "Wyczyść krótkie / puste":
        "Clean up short / empty",
    "Wszystkie treningi są już wysłane.":
        "All workouts have already been sent.",
    "Wybierz pliki FIT":
        "Choose FIT files",
    "Garmin: loguję…":
        "Garmin: logging in…",
    "Nic nie zaznaczono":
        "Nothing selected",
    "Zaznacz treningi kwadracikiem w pierwszej kolumnie (albo kliknij „Zaznacz niewysłane”).":
        "Select workouts with the checkbox in the first column (or click “Select unsent”).",
    "Zaznacz co najmniej dwa treningi z tego samego dnia.":
        "Select at least two workouts from the same day.",
    "scalanie…":
        "merging…",
    "wysyłanie do Garmina…":
        "sending to Garmin…",
    " Nic jeszcze nie zmieniono.":
        " Nothing has been changed yet.",
    "Do zmiany: {n} — {x} ze Stravy, {n_z} z listy Trainers2Connect.":
        "To rename: {n} — {x} from Strava, {n_z} from the Trainers2Connect list.",
    "Zatrzymuję po bieżącej pozycji…":
        "Stopping after the current item…",
    "Log  ▴":
        "Log  ▴",
    "Log  ▾":
        "Log  ▾",
    "Sprawdzam…":
        "Checking…",
    "Garmin: wylogowano.":
        "Garmin: logged out.",
    "Zwift: wylogowano.":
        "Zwift: logged out.",
    "Zwift: logowanie anulowane.":
        "Zwift: login cancelled.",
    "Strava: rozłączono.":
        "Strava: disconnected.",
    " jako {athlete}":
        " as {athlete}",
    "Strava: połączono{who}. Okno „Nazwy ze Stravy w Garmin Connect” pobierze nazwy aktywności.":
        "Strava: connected{who}. The “Strava names in Garmin Connect” window will fetch activity names.",
    "Zakończyć?":
        "Quit?",
    "Trwa przetwarzanie lub wysyłka. Zakończyć mimo to?":
        "Processing or upload in progress. Quit anyway?",
    "Uwaga: zaloguj się do Garmin Connect, inaczej automatyczna wysyłka nie zadziała.":
        "Note: log in to Garmin Connect, otherwise automatic upload will not work.",
    "Uwaga: połącz się ze Stravą, inaczej automatyczne nazwy nie zadziałają.":
        "Note: connect to Strava, otherwise automatic names will not work.",
    "Uwaga: zaloguj się do Garmin Connect, inaczej automatyczne nazwy nie zadziałają.":
        "Note: log in to Garmin Connect, otherwise automatic names will not work.",
    "Auto-nazwy: brak połączenia z Garmin Connect albo ze Stravą — pomijam.":
        "Auto names: no connection to Garmin Connect or Strava — skipping.",
    "Auto-nazwy: {n} aktywności z ostatnich {auto_names_days} dni do zmiany.":
        "Auto names: {n} activities from the last {auto_names_days} days to rename.",
    "Auto: brak nowych treningów.":
        "Auto: no new workouts.",
    "Auto: nowe treningi do wysłania: {n}.":
        "Auto: new workouts to send: {n}.",
    "Garmin: połączono zapisanym logowaniem.":
        "Garmin: connected with the saved login.",
    "Wczytuję treningi z: {folder}":
        "Loading workouts from: {folder}",
    "Znaleziono {n} plików. Niewysłanych treningów: {n_new}.":
        "Found {n} files. Unsent workouts: {n_new}.",
    "Wyczyść krótkie":
        "Clean up short",
    "Przeniesiono do Kosza: {moved} krótkich plików.":
        "Moved to the Recycle Bin: {moved} short files.",
    "Zaznaczono: {n}  ·  Niewysłanych: {n_new}  ·  Na liście: {n_all}":
        "Selected: {n}  ·  Unsent: {n_new}  ·  Listed: {n_all}",
    "Garmin: logowanie anulowane.":
        "Garmin: login cancelled.",
    "Już wysłane":
        "Already sent",
    "przetwarzanie…":
        "processing…",
    "Treningi z {start:%d.%m.%Y} do scalenia w jeden:":
        "Workouts from {start:%d.%m.%Y} to merge into one:",
    "Wybrano: {n} z {n_all}":
        "Selected: {n} of {n_all}",
    "Wybierz co najmniej dwie jazdy.":
        "Select at least two rides.",
    "Po scaleniu":
        "After merging",
    "Czas jazdy":
        "Moving time",
    "Z przerwami":
        "With breaks",
    "Moc norm.":
        "Norm. power",
    "Wczytuję trasę…":
        "Loading the route…",
    "Brak trasy na mapie":
        "No route on the map",
    "nie udało się odczytać pliku jazdy":
        "could not read the ride file",
    "Trasa na mapie: {places}":
        "Route on the map: {places}",
    ". Mapa może połączyć te światy prostą kreską.":
        ". The map may join these worlds with a straight line.",
    "Bez trasy na mapie: {rides}. Te jazdy zaczęły się ponad {km} km od najdłuższej ({longest}), więc ich ślad GPS nie trafi do scalonego treningu. Dystans, czas, moc i tętno zostają.":
        "No route on the map: {rides}. These rides started more than {km} km from the longest one ({longest}), so their GPS track will not be in the merged workout. Distance, time, power and heart rate are kept.",
    "bez trasy GPS":
        "no GPS route",
    "nieznany świat":
        "unknown world",
    "Nazwa scalonego treningu":
        "Name of the merged workout",
    "Usuń pojedyncze jazdy z Garmin Connect (jest ich tam: {n})":
        "Delete the individual rides from Garmin Connect (there now: {n})",
    "Dopiero wtedy, gdy scalony trening będzie już w Garmin Connect. Wcześniej aplikacja zapisze ich kopie. Jeśli zostaną, dystans, TSS i obciążenie policzą się podwójnie.":
        "Only once the merged workout is in Garmin Connect. The app saves copies of them first. If they stay, distance, TSS and training load count twice.",
    "Scal i wyślij":
        "Merge and send",
    "Scal i zapisz":
        "Merge and save",
    "nie wysłano: jest już inny scalony trening":
        "not sent: another merged workout is already there",
    "W Garmin Connect jest już trening „{name}” ({start:%H:%M}), scalony z innego zestawu tych jazd. Usuń go tam (a także na Stravie, jeśli się na niej pojawił) i scal jazdy jeszcze raz.":
        "Garmin Connect already has the workout “{name}” ({start:%H:%M}), merged from a different set of these rides. Delete it there (and on Strava, if it got there) and merge the rides again.",
    "Garmin odrzucił scalony plik":
        "Garmin rejected the merged file",
    "{ex}\n\nPojedyncze jazdy zostają w Garmin Connect bez zmian.":
        "{ex}\n\nThe individual rides stay in Garmin Connect unchanged.",
    "Garmin uznał scalony trening za duplikat i go nie przyjął. Może tam być inny scalony trening, który zaczyna się tą samą jazdą — usuń go i spróbuj ponownie.":
        "Garmin took the merged workout for a duplicate and did not accept it. There may be another merged workout there that starts with the same ride — delete it and try again.",
    "{name}: scalony trening już jest w Garmin Connect, nie wysłano go drugi raz — {info}":
        "{name}: the merged workout is already in Garmin Connect, so it was not sent again — {info}",
    "{name}: usunięto z Garmin Connect pojedyncze jazdy: {n}. Kopie są w folderze {folder}":
        "{name}: individual rides deleted from Garmin Connect: {n}. Copies are in the folder {folder}",
    "Scalony trening został wysłany, ale:\n\n{text}":
        "The merged workout was sent, but:\n\n{text}",
    "Garmin jeszcze go nie pokazuje. Sprawdź za kilka minut w Garmin Connect, czy się pojawił.":
        "Garmin does not show it yet. Check in Garmin Connect in a few minutes whether it has appeared.",
    "Pojedyncze jazdy zostały w Garmin Connect. Usuń je ręcznie, gdy scalony trening już tam będzie.":
        "The individual rides are still in Garmin Connect. Delete them manually once the merged workout is there.",
    "Jazda „{name}” ({start:%H:%M}) została w Garmin Connect, bo ma dane z zegarka, których nie ma w scalonym treningu.":
        "The ride “{name}” ({start:%H:%M}) stayed in Garmin Connect because it has watch data that the merged workout doesn’t.",
    "  nie znaleziono w Garmin Connect pojedynczych jazd: {n} z {total} (nie było ich tam albo są już usunięte)":
        "  individual rides not found in Garmin Connect: {n} of {total} (never there or already deleted)",
    "Nie usunięto wszystkich pojedynczych jazd ({e}). Usuń pozostałe ręcznie w Garmin Connect.":
        "Not all individual rides were deleted ({e}). Delete the rest manually in Garmin Connect.",
    "czekam, aż Garmin pokaże scalony trening…":
        "waiting for Garmin to show the merged workout…",
    "usuwanie pojedynczych jazd ({n}/{total})…":
        "deleting the individual rides ({n}/{total})…",
    "Przenieś na Stravę nazwę i opisy pojedynczych jazd":
        "Copy the name and the individual rides’ descriptions to Strava",
    "Opisy to na przykład nazwy tras ze Zwifta. Pojedyncze jazdy usuń potem na Stravie ręcznie, bo aplikacja nie może tego zrobić.":
        "The descriptions are, for example, Zwift route names. Then delete the individual rides on Strava manually, because the app can’t do it.",
    " Najpierw połącz aplikację ze Stravą (przycisk u góry okna).":
        " Connect the app to Strava first (button at the top of the window).",
    " Za pierwszym razem Strava poprosi w przeglądarce o zgodę na zmianę aktywności.":
        " The first time, Strava asks in the browser for permission to change activities.",
    "scalony trening nie pojawił się tam w ciągu doby":
        "the merged workout did not appear there within a day",
    "brak zgody na zmianę aktywności":
        "no permission to change activities",
    "brak połączenia ze Stravą":
        "not connected to Strava",
    "Strava: „{name}” ma już opis, więc nic tam nie zmieniono — {link}":
        "Strava: “{name}” already has a description, so nothing was changed there — {link}",
    "Strava: „{name}” ma już nazwę i opisy pojedynczych jazd. Pojedyncze jazdy możesz tam usunąć.":
        "Strava: “{name}” now has its name and the individual rides’ descriptions. You can delete the individual rides there.",
    "Strava: nie udało się wpisać nazwy i opisów dla „{name}” ({why}).":
        "Strava: could not set the name and descriptions for “{name}” ({why}).",
    " Opisy do wklejenia:\n{text}":
        " Descriptions to paste:\n{text}",
    " Szczegóły w logu.":
        " See the log for details.",
    "Nie odczytano opisów pojedynczych jazd ze Stravy ({e}). Nie usuwaj ich tam jeszcze — scal te same jazdy jeszcze raz, a aplikacja tylko uzupełni opis.":
        "Could not read the individual rides’ descriptions from Strava ({e}). Don’t delete them there yet — merge the same rides again and the app will only fill in the description.",
    "Strava: odczytano opisy z {n} pojedynczych jazd. Wpiszę je razem z nazwą, gdy scalony trening tam dotrze.":
        "Strava: read the descriptions of {n} individual rides. I will add them with the name once the merged workout gets there.",
    "czekam na zgodę Stravy…":
        "waiting for Strava permission…",
    "Nazwa i opisy nie zostaną przeniesione na Stravę, bo aplikacja nie ma na to zgody. Żeby to zrobić, scal te same jazdy jeszcze raz — drugi raz się nie wyślą.":
        "The name and descriptions will not be copied to Strava because the app has no permission for it. To do it, merge the same rides again — they will not be sent a second time.",
    "zapisano scalony plik (bez wysyłki)":
        "merged file saved (not sent)",
    "błąd":
        "error",
    "Nazwy: sprawdzam okres {d1:%d.%m.%Y}–{d2:%d.%m.%Y}…":
        "Names: checking {d1:%d.%m.%Y}–{d2:%d.%m.%Y}…",
    "Nie udało się sprawdzić — szczegóły w logu.":
        "Check failed — details in the log.",
    "Nazwy: ":
        "Names: ",
    "Nie połączono z Garmin Connect — zaloguj się i spróbuj ponownie.":
        "Not connected to Garmin Connect — log in and try again.",
    "Garmin: {n} aktywności w tym okresie.":
        "Garmin: {n} activities in this period.",
    " Treningi Zwift pominięte (Ustawienia): {zwift_skipped}.":
        " Zwift workouts skipped (Settings): {zwift_skipped}.",
    " Bez odpowiednika na Stravie: {no_strava} (zostają bez zmian).":
        " No match on Strava: {no_strava} (left unchanged).",
    " Treningi Zwift bez znanej nazwy: {zwift_unknown}.":
        " Zwift workouts without a known name: {zwift_unknown}.",
    "Zmiana nazw: {n} aktywności (stare nazwy zapisuję w renames.json).":
        "Renaming: {n} activities (old names are saved to renames.json).",
    "Koniec zmiany nazw: zmieniono {ok}, błędy {failed}.":
        "Renaming finished: renamed {ok}, errors {failed}.",
    "Podmiana: do wymiany {x} (usunięcie {n_del} aktywności w Garminie), do dokończenia {x2}, podmienione {x3}, bez pary {x4}, pominięte {x5}. Nic jeszcze nie zmieniono.":
        "Replace: to replace {x} (deleting {n_del} activities in Garmin), to finish {x2}, replaced {x3}, no match {x4}, skipped {x5}. Nothing has been changed yet.",
    "Zatrzymano.":
        "Stopped.",
    "wymiana…":
        "replacing…",
    "Koniec podmiany: wymieniono {ok}, błędy {failed}. Kopie aktywności: {folder}":
        "Replace finished: replaced {ok}, errors {failed}. Activity backups: {folder}",
    "Ustawienia":
        "Settings",
    "Pomoc":
        "Help",
    "Zgłoś coś":
        "Send feedback",
    "Nazwy ze Stravy w Garmin Connect":
        "Strava names in Garmin Connect",
    "Odznacz wszystko":
        "Deselect all",
    "Pokaż krótkie / puste":
        "Show short / empty",
    "Urządzenie:":
        "Device:",
    "Wyślij do Garmin Connect":
        "Send to Garmin Connect",
    "Przetworzone pliki":
        "Processed files",
    " jako {garmin_email}":
        " as {garmin_email}",
    "Jesteś połączony z Garmin Connect{who}.\n\nWylogować? Zapisany token zostanie usunięty.":
        "You are connected to Garmin Connect{who}.\n\nLog out? The saved token will be deleted.",
    " jako {zwift_email}":
        " as {zwift_email}",
    "Jesteś połączony ze Zwift{who}.\n\nWylogować? Zapisany token zostanie usunięty (pobrane nazwy zostaną).":
        "You are connected to Zwift{who}.\n\nLog out? The saved token will be deleted (fetched names are kept).",
    "Jesteś połączony ze Stravą{who}.\n\nRozłączyć? Zapisany token zostanie usunięty, a zgoda dla aplikacji cofnięta na Stravie.":
        "You are connected to Strava{who}.\n\nDisconnect? The saved token will be deleted and the app's access revoked on Strava.",
    "Inne — ID produktu {pid}":
        "Other — product ID {pid}",
    "Podpis urządzenia: Garmin {name_of} (ID {pid}).":
        "Device signature: Garmin {name_of} (ID {pid}).",
    "Automatyczne wysyłanie włączone: treningi zapisane od teraz będą wysyłane do Garmina (sprawdzanie co {auto_interval_min} min), także po zamknięciu okna. Wcześniejsze niewysłane treningi wyślij ręcznie.":
        "Automatic upload on: workouts saved from now on will be sent to Garmin (checking every {auto_interval_min} min), also after you close the window. Send earlier unsent workouts manually.",
    "Automatyczne nazwy ze Stravy włączone: co {auto_names_interval_min} min aktywności z ostatnich {auto_names_days} dni w Garmin Connect dostają nazwę ze Stravy, także po zamknięciu okna.":
        "Automatic Strava names on: every {auto_names_interval_min} min, activities from the last {auto_names_days} days in Garmin Connect get their Strava name, also after you close the window.",
    "Wysłano do Garmin Connect: ":
        "Sent to Garmin Connect: ",
    "Nie udało się wysłać nowego treningu — zaloguj się do Garmin Connect.":
        "Could not send a new workout — log in to Garmin Connect.",
    "błąd odczytu: {error}":
        "read error: {error}",
    "Przenieść do Kosza {n} plików krótszych niż 2 minuty z folderu:\n{folder}\n\nTo przerwane starty bez treningu. Można je przywrócić z Kosza.\nPliki, których nie da się odczytać, zostaną na miejscu.":
        "Move {n} files shorter than 2 minutes from this folder to the Recycle Bin?\n{folder}\n\nThese are aborted starts without a workout. You can restore them from the Recycle Bin.\nFiles that cannot be read stay where they are.",
    "  nie udało się przenieść: {name}":
        "  could not move: {name}",
    "Zaznaczono {n} niewysłanych treningów.":
        "Selected {n} unsent workouts.",
    "Pliki FIT":
        "FIT files",
    "Garmin – weryfikacja dwuetapowa":
        "Garmin – two-step verification",
    "Podaj kod weryfikacyjny od Garmina (e-mail/SMS/aplikacja):":
        "Enter the verification code from Garmin (e-mail/SMS/app):",
    "zapisano plik (bez wysyłki)":
        "file saved (not sent)",
    "{name}: scalono {parts} pliki — {x:.2f} km, czas jazdy {fmt_duration}, łącznie z przerwami {fmt_duration2} (przerwy: {gaps}).":
        "{name}: merged {parts} files — {x:.2f} km, moving time {fmt_duration}, total with breaks {fmt_duration2} (breaks: {gaps}).",
    "{name}: podpis {after}":
        "{name}: signature {after}",
    "nadawanie nazwy w Garmin…":
        "setting the name in Garmin…",
    "błąd wysyłki — scalony plik zapisany":
        "upload error — merged file saved",
    " Automatyczne nazwy ze Stravy: ":
        " Automatic Strava names: ",
    "wyłączone.":
        "off.",
    "Zwift: pobrano {n} aktywności z feedu, dopasowano {n2} plików":
        "Zwift: fetched {n} activities from the feed, matched {n2} files",
    "Zwift: {e}":
        "Zwift: {e}",
    "Zwift: nie udało się pobrać nazw ({e}).":
        "Zwift: could not fetch names ({e}).",
    "Strava: {e}":
        "Strava: {e}",
    "Aplikacja jest w zasobniku obok zegara. Żeby ją zamknąć, kliknij ikonę prawym przyciskiem i wybierz „Zakończ”.":
        "The app is in the tray next to the clock. To close it, right-click the icon and choose “Quit”.",
    "Aplikacja działa w tle i {what}. Ikona jest w zasobniku obok zegara (prawy klik → Zakończ).":
        "The app keeps running in the background and {what}. The icon is in the tray next to the clock (right-click → Quit).",
    "Nazwy ze Stravy w Garmin Connect: {names}":
        "Strava names in Garmin Connect: {names}",
    "Auto: {e}":
        "Auto: {e}",
    "Zwift: pobieram nazwy z całego feedu (jednorazowo, potem tylko ostatnie {FEED_RECENT_DAYS} dni)…":
        "Zwift: fetching names from the whole feed (once; afterwards only the last {FEED_RECENT_DAYS} days)…",
    "Wyczyść krótkie ({n})":
        "Clean up short ({n})",
    "Przetwórz zaznaczone ({n})":
        "Process selected ({n})",
    "nie można odczytać pliku":
        "cannot read the file",
    "{n} z zaznaczonych treningów było już wysłanych do Garmina. Wysłać je ponownie?":
        "{n} of the selected workouts have already been sent to Garmin. Send them again?",
    "błąd wysyłki — plik zapisany":
        "upload error — file saved",
    "{name}: jazda z {when} była w innym świecie Zwifta — bez trasy GPS, żeby mapa nie skakała (moc, tętno i dystans zostają).":
        "{name}: the ride from {when} was in a different Zwift world — no GPS track, so the map does not jump (power, heart rate and distance are kept).",
    "{name}: uwaga — {w}":
        "{name}: note — {w}",
    "{name}: plik do ręcznego importu: {out_path}":
        "{name}: file for manual import: {out_path}",
    "{name}: wysłano do Garmin Connect — {info}":
        "{name}: sent to Garmin Connect — {info}",
    "błąd scalania: {ex}":
        "merge error: {ex}",
    "Scalanie: {ex}":
        "Merging: {ex}",
    "Scalanie: nieoczekiwany błąd: {ex}":
        "Merging: unexpected error: {ex}",
    "Garmin: {e}":
        "Garmin: {e}",
    "Podmiana: {n} plików w {folder}":
        "Replace: {n} files in {folder}",
    "limit zapytań — przerwano":
        "rate limit — stopped",
    "błąd — patrz log":
        "error — see the log",
    "{MAX_ERRORS_IN_ROW} błędy z rzędu — przerywam, żeby nie pogarszać sytuacji.":
        "{MAX_ERRORS_IN_ROW} errors in a row — stopping so as not to make things worse.",
    "Motyw: {theme} — zmieni się po ponownym uruchomieniu aplikacji (zamknij okno, a potem prawy klik na ikonie w zasobniku → Zakończ).":
        "Theme: {theme} — it will change after restarting the app (close the window, then right-click the tray icon → Quit).",
    "Język: {lang} — zmieni się po ponownym uruchomieniu aplikacji (zamknij okno, a potem prawy klik na ikonie w zasobniku → Zakończ).":
        "Language: {lang} — it will change after restarting the app (close the window, then right-click the tray icon → Quit).",
    " (nowe nazwy: {changed}).":
        " (new names: {changed}).",
    "Błąd: {e}":
        "Error: {e}",
    "Garmin: nie udało się sprawdzić połączenia ({e}).":
        "Garmin: could not check the connection ({e}).",
    "{label}: uwaga — {w}":
        "{label}: note — {w}",
    "{label}: plik do ręcznego importu: {out_path}":
        "{label}: file for manual import: {out_path}",
    "{label}: wysłano do Garmin Connect — {info}":
        "{label}: sent to Garmin Connect — {info}",
    "błąd: {ex}":
        "error: {ex}",
    "{label}: nieoczekiwany błąd: {ex}":
        "{label}: unexpected error: {ex}",
    "{name}: wysyłka nieudana ({ex}). Zaimportuj ręcznie: {out_path}":
        "{name}: upload failed ({ex}). Import it manually: {out_path}",
    "Strava: {e} — nazwy ze Stravy pominięte.":
        "Strava: {e} — Strava names skipped.",
    "  gotowe: {format}":
        "  done: {format}",
    "  błąd: {e}":
        "  error: {e}",
    "  nieoczekiwany błąd: {e}":
        "  unexpected error: {e}",
    "włączone, co {auto_names_interval_min} min (ostatnie {auto_names_days} dni).":
        "on, every {auto_names_interval_min} min (last {auto_names_days} days).",
    "wysyła nowe treningi":
        "sends new workouts",
    "nadaje nazwy ze Stravy":
        "applies Strava names",
    "Auto: {start:%d.%m %H:%M} — czekam na nazwę z feedu Zwifta (do 15 min).":
        "Auto: {start:%d.%m %H:%M} — waiting for the name from the Zwift feed (up to 15 min).",
    "  odczytano {i} nowych plików…":
        "  read {i} new files…",
    "{label}: wysyłka nieudana ({ex}). Zaimportuj ręcznie: {out_path}":
        "{label}: upload failed ({ex}). Import it manually: {out_path}",
    "Strava: {n} aktywności w tym okresie (API":
        "Strava: {n} activities in this period (API",
    "  błąd ({id}): {e}":
        "  error ({id}): {e}",
    "Zapisano ustawienia. Podpis urządzenia: Garmin {name_of} (ID {product}). Automatyczne wysyłanie: ":
        "Settings saved. Device signature: Garmin {name_of} (ID {product}). Automatic upload: ",
    ", wykorzystanie limitu: {last_usage}":
        ", rate limit usage: {last_usage}",
    "{MAX_ERRORS_IN_ROW} błędy z rzędu — przerywam.":
        "{MAX_ERRORS_IN_ROW} errors in a row — stopping.",
    "włączone, co {auto_interval_min} min.":
        "on, every {auto_interval_min} min.",
    # background.py
    "Pokaż okno":
        "Show window",
    "Sprawdź nowe treningi teraz":
        "Check for new workouts now",
    "Zakończ":
        "Quit",
    # devices.py
    "produkt {pid}":
        "product {pid}",
    # dialogs.py
    "Strava wymaga własnej „aplikacji API”, a od czerwca 2026 do jej używania zwykle także płatnej subskrypcji Stravy. Bez połączenia ze Stravą reszta programu działa normalnie.\n\nJednorazowo:\n1. Otwórz strava.com/settings/api (przycisk niżej) i utwórz aplikację: nazwa dowolna, np. „Trainers2Connect”, kategoria dowolna, Website np. http://localhost, Authorization Callback Domain: localhost.\n2. Skopiuj tutaj „Client ID” i „Client Secret”.\n3. Kliknij „Połącz” — w przeglądarce otworzy się strona Stravy; kliknij tam „Autoryzuj”.\n\nAplikacja tylko czyta listę Twoich aktywności. Zmienić może wyłącznie nazwę i opis scalonego treningu — jeśli włączysz to przy scalaniu, Strava poprosi o osobną zgodę. Hasło do Stravy wpisujesz wyłącznie na stronie Stravy.":
        "Strava requires your own “API application” and, since June 2026, usually also a paid Strava subscription to use it. Without a Strava connection the rest of the app works normally.\n\nOne-time setup:\n1. Open strava.com/settings/api (button below) and create an application: any name, e.g. “Trainers2Connect”, any category, Website e.g. http://localhost, Authorization Callback Domain: localhost.\n2. Copy the “Client ID” and “Client Secret” here.\n3. Click “Connect” — the Strava page opens in your browser; click “Authorize” there.\n\nThe app only reads the list of your activities. The only thing it can change is the name and description of a merged workout — if you turn that on when merging, Strava asks for a separate permission. You enter your Strava password only on the Strava website.",
    "Pomoc — Trainers2Connect":
        "Help — Trainers2Connect",
    "Połączenie ze Stravą":
        "Strava connection",
    "Moc progowa (FTP)":
        "Threshold power (FTP)",
    "Z profilu Zwift / MyWhoosh ({values})":
        "From the Zwift / MyWhoosh profile ({values})",
    "jeszcze nie pobrano":
        "not fetched yet",
    "Własne:":
        "Custom:",
    "W (puste — bez TSS)":
        "W (empty — no TSS)",
    "Z FTP aplikacja liczy TSS, IF i moc znormalizowaną i dopisuje je do wysyłanych jazd, także tych z danymi z zegarka.":
        "From your FTP the app calculates TSS, IF and normalized power and adds them to the rides it uploads, including those with watch data.",
    "{service}: nie udało się pobrać FTP ({e}).":
        "{service}: couldn’t fetch your FTP ({e}).",
    "{service}: FTP z profilu: {ftp} W.":
        "{service}: FTP from your profile: {ftp} W.",
    "FTP: od {min} do {max} W albo puste pole.":
        "FTP: from {min} to {max} W, or an empty field.",
    "Folder na przetworzone pliki i kopie zapasowe":
        "Folder for processed files and backups",
    "Podfoldery:\n• {processed} — pliki .fit z podpisem Garmina\n• {activities} — aktywności usunięte z Garmin Connect przy podmianie\n• {names} — dawne nazwy aktywności zmienionych w Garmin Connect":
        "Subfolders:\n• {processed} — .fit files with the Garmin signature\n• {activities} — activities deleted from Garmin Connect during replacement\n• {names} — old names of activities renamed in Garmin Connect",
    "Nie można utworzyć folderu na przetworzone pliki i kopie:\n{folder}\n({e})":
        "Can’t create the folder for processed files and backups:\n{folder}\n({e})",
    "Podpis urządzenia w pliku FIT":
        "Device signature in the FIT file",
    "Sposób wysyłki do Garmin Connect":
        "Upload method",
    "Praca w tle":
        "Background",
    "Trainers2Connect {VERSION} — {get}":
        "Trainers2Connect {VERSION} — {get}",
    "Trainers2Connect {VERSION}, {platform}, {current}":
        "Trainers2Connect {VERSION}, {platform}, {current}",
    "Połączenie ze Zwift":
        "Zwift connection",
    "Przełącz na tę kopię":
        "Switch to this copy",
    "Wyłączone w Windows: Ustawienia → Aplikacje → Uruchamianie":
        "Disabled in Windows: Settings → Apps → Startup",
    "Client ID to liczba (np. 123456).":
        "Client ID is a number (e.g. 123456).",
    "Wklej cały Client Secret (40 znaków; na stronie Stravy kliknij „Pokaż”).":
        "Paste the whole Client Secret (40 characters; click “Show” on the Strava page).",
    "Wpisz treść zgłoszenia.":
        "Type your message.",
    "ID produktu: 1–65534, numer seryjny: 1–4294967294.":
        "Product ID: 1–65534, serial number: 1–4294967294.",
    "Zamknij":
        "Close",
    "Połącz ze Stravą":
        "Connect to Strava",
    "Otwórz strava.com/settings/api":
        "Open strava.com/settings/api",
    "Anuluj":
        "Cancel",
    "Dołącz ostatnie wpisy z logu (pomaga znaleźć przyczynę błędu)":
        "Attach the latest log entries (helps find the cause of a bug)",
    "Połączenie z {service}":
        "{service} connection",
    "E-mail":
        "E-mail",
    "Hasło":
        "Password",
    "Wybierz…":
        "Browse…",
    "Urządzenie Garmin":
        "Garmin device",
    "ID produktu":
        "Product ID",
    "Numer seryjny":
        "Serial number",
    "Producent w pliku zawsze: garmin (1). Numery modeli z oficjalnego Garmin FIT SDK.":
        "Manufacturer in the file is always: garmin (1). Model numbers from the official Garmin FIT SDK.",
    "Import (zalecane)":
        "Import (recommended)",
    "Zwykły upload — jak przez stronę Garmin Connect":
        "Regular upload — like the Garmin Connect website",
    "Automatycznie wysyłaj nowe treningi (także po zamknięciu okna)":
        "Automatically send new workouts (also after you close the window)",
    "Sprawdzaj folder co":
        "Check the folder every",
    "min":
        "min",
    "Wysyłane są tylko treningi zapisane po włączeniu tej opcji. Gdy jesteś zalogowany do Zwifta, aplikacja czeka do 15 min na nazwę z feedu.":
        "Only workouts saved after turning this on are sent. When you are logged in to Zwift, the app waits up to 15 min for the feed name.",
    "Automatycznie nadawaj nazwy ze Stravy nowym aktywnościom w Garmin Connect":
        "Automatically apply Strava names to new activities in Garmin Connect",
    "Sprawdzaj co":
        "Check every",
    "min aktywności z ostatnich":
        "min, activities from the last",
    "dni":
        "days",
    "Działa niezależnie od automatycznego wysyłania. Wymaga połączenia ze Stravą i Garmin Connect.":
        "Works independently of automatic upload. Requires a connection to Strava and Garmin Connect.",
    "Zmieniaj też nazwy treningów Zwift na nazwy ze Stravy":
        "Also rename Zwift workouts with Strava names",
    "Wyłączone: treningi Zwift zostają z nazwą, z którą je wysłano (z feedu Zwifta), a nazwy ze Stravy dostają tylko pozostałe aktywności. Treningi Zwift, których nie ma na Stravie, dostają nazwę z listy Trainers2Connect.":
        "Off: Zwift workouts keep the name they were sent with (from the Zwift feed), and only other activities get Strava names. Zwift workouts that are not on Strava get the name from the Trainers2Connect list.",
    "Uruchamiaj razem z Windows (od razu w zasobniku)":
        "Start with Windows (straight to the tray)",
    "Motyw:":
        "Theme:",
    "Język:":
        "Language:",
    "Zapisz":
        "Save",
    "Zapisz i uruchom ponownie":
        "Save and restart",
    "Uruchomić ponownie?":
        "Restart?",
    "Trwa przetwarzanie lub wysyłka. Uruchomić ponownie mimo to?":
        "Processing or upload in progress. Restart anyway?",
    "Startuje inna kopia: {target}":
        "Another copy starts: {target}",
    "Autostart wskazuje nieistniejący plik: {target}":
        "Autostart points to a missing file: {target}",
    "Folder z treningami nie istnieje:\n{src}":
        "The workouts folder does not exist:\n{src}",
    "Hasło nie jest zapisywane — aplikacja zapamiętuje tylko token logowania.":
        "Your password is not saved — the app keeps only a login token.",
    "Nie udało się zmienić autostartu: {e}":
        "Could not change autostart: {e}",
    "Trainers2Connect {VERSION}":
        "Trainers2Connect {VERSION}",
    "Zaloguj się do {service}":
        "Log in to {service}",
    " Konto Zwift służy tylko do pobrania nazw i plików .fit aktywności oraz Twojego FTP.":
        " The Zwift account is only used to download activity names and .fit files, and your FTP.",
    # fit_merge.py
    "to nie jest plik FIT":
        "this is not a FIT file",
    "plik jest ucięty":
        "the file is truncated",
    "ostatnia wiadomość wychodzi poza obszar danych — plik uszkodzony":
        "the last message goes past the data area — the file is damaged",
    "do scalenia potrzebne są co najmniej dwa pliki":
        "at least two files are needed to merge",
    "treningi mają różne dyscypliny sportu — nie da się ich scalić":
        "the workouts have different sports — they cannot be merged",
    "pliki nie miały wiadomości activity — scalony plik też jej nie ma":
        "the files had no activity message — the merged file has none either",
    "plik używa skróconych znaczników czasu — scalanie takich plików nie jest obsługiwane":
        "the file uses compressed timestamps — merging such files is not supported",
    "treningi nakładają się w czasie — nie da się ich scalić":
        "the workouts overlap in time — they cannot be merged",
    "nieobsługiwany rozmiar nagłówka: {hsize}":
        "unsupported header size: {hsize}",
    "brak definicji dla lokalnego typu {x} (bajt {pos})":
        "no definition for local type {x} (byte {pos})",
    "plik nr {i} ma {n} sesji — scalać można tylko pojedyncze treningi":
        "file no. {i} has {n} sessions — only single workouts can be merged",
    "plik nr {i} nie ma czasu startu lub końca":
        "file no. {i} has no start or end time",
    # power_stats.py
    "TSS {tss:.0f}, IF {intensity:.2f}, moc znormalizowana {np:.0f} W (FTP {ftp} W)":
        "TSS {tss:.0f}, IF {intensity:.2f}, normalized power {np:.0f} W (FTP {ftp} W)",
    "nie policzono TSS ({e})":
        "TSS not calculated ({e})",
    # fit_signature.py
    "brak":
        "none",
    "to nie jest plik FIT (brak sygnatury .FIT)":
        "this is not a FIT file (no .FIT signature)",
    "plik jest ucięty (rozmiar danych w nagłówku większy niż plik)":
        "the file is truncated (data size in the header is larger than the file)",
    "suma CRC oryginalnego pliku się nie zgadzała — przeliczono nową":
        "the CRC of the original file did not match — a new one was calculated",
    "plik zawierał dodatkowe dane za pierwszym plikiem FIT — pominięto je":
        "the file contained extra data after the first FIT file — it was skipped",
    "w pliku nie ma wiadomości file_id":
        "the file has no file_id message",
    "brak device_info dla urządzenia 'creator' — zmieniono tylko file_id":
        "no device_info for the 'creator' device — only file_id was changed",
    "trening":
        "workout",
    "jazda":
        "ride",
    "producent {manufacturer}, produkt {product}, nr seryjny {serial}":
        "manufacturer {manufacturer}, product {product}, serial no. {serial}",
    "wartość {value} nie mieści się w polu o rozmiarze {size} B":
        "value {value} does not fit a field of {size} B",
    "uszkodzony plik":
        "damaged file",
    "brak definicji dla lokalnego typu {local} (bajt {pos})":
        "no definition for local type {local} (byte {pos})",
    # garmin_upload.py
    "wysłano (Garmin przetwarza plik)":
        "sent (Garmin is processing the file)",
    "Brak zapisanego logowania do Garmin Connect.":
        "No saved Garmin Connect login.",
    "Nie zalogowano do Garmin Connect.":
        "Not logged in to Garmin Connect.",
    "wysłano":
        "sent",
    "odrzucono plik":
        "file rejected",
    "Garmin chwilowo blokuje logowanie (za dużo prób). Odczekaj co najmniej kilkanaście minut.":
        "Garmin is temporarily blocking logins (too many attempts). Wait at least 15 minutes.",
    "Garmin ogranicza liczbę zapytań (HTTP 429). Odczekaj co najmniej kilkanaście minut i wznów — zrobione wymiany są zapamiętane.":
        "Garmin is limiting requests (HTTP 429). Wait at least 15 minutes and resume — completed replacements are remembered.",
    "Nie ma takiej aktywności w Garmin Connect.":
        "No such activity in Garmin Connect.",
    "Garmin ogranicza liczbę zapytań (HTTP 429). Odczekaj co najmniej kilkanaście minut i wznów.":
        "Garmin is limiting requests (HTTP 429). Wait at least 15 minutes and resume.",
    "Ta aktywność już jest w Garmin Connect.":
        "This activity is already in Garmin Connect.",
    "Garmin odrzucił e-mail lub hasło. Sprawdź, czy logujesz się tymi samymi danymi co na connect.garmin.com. Jeśli wchodzisz tam przez Apple lub Google, najpierw ustaw hasło Garmin („Nie pamiętasz hasła?” na stronie logowania).":
        "Garmin rejected the e-mail or password. Check that you use the same details as on connect.garmin.com. If you sign in there with Apple or Google, set a Garmin password first (“Forgot password?” on the sign-in page).",
    "Garmin odrzucił plik: {text}":
        "Garmin rejected the file: {text}",
    "Zapisane logowanie wygasło: {e}":
        "The saved login has expired: {e}",
    "Błąd połączenia z Garmin Connect: {e}":
        "Garmin Connect connection error: {e}",
    "Logowanie nieudane: {e}":
        "Login failed: {e}",
    "Garmin odrzucił logowanie: {e}":
        "Garmin rejected the login: {e}",
    # library.py
    "Plik FIT":
        "FIT file",
    "Folder nie istnieje: {folder}":
        "Folder does not exist: {folder}",
    "✔ wysłano {when}":
        "✔ sent {when}",
    "✔ już był w Garmin ({when})":
        "✔ already in Garmin ({when})",
    "zapisano plik {when}":
        "file saved {when}",
    "✔ scalono i wysłano {when}":
        "✔ merged and sent {when}",
    "zapisano scalony plik {when}":
        "merged file saved {when}",
    "błąd wysyłki {when}":
        "upload error {when}",
    # names_window.py
    "Treningi ze Zwifta też — a te, których nie ma na Stravie, dostają nazwę z listy Trainers2Connect.":
        "Zwift workouts too — those not on Strava get the name from the Trainers2Connect list.",
    "Treningi ze Zwifta zostają bez zmian (wyłączone w Ustawieniach).":
        "Zwift workouts stay unchanged (turned off in Settings).",
    "Wybierz okres i kliknij „Sprawdź”.":
        "Choose a period and click “Check”.",
    "  Wszystko jest już nazwane.":
        "  Everything is already named.",
    "Sprawdź":
        "Check",
    "Zmień nazwy zaznaczonych":
        "Rename selected",
    "Zatrzymaj":
        "Stop",
    "Typ":
        "Type",
    "Obecna nazwa w Garminie":
        "Current name in Garmin",
    "Nowa nazwa":
        "New name",
    "Źródło":
        "Source",
    "Nazwy":
        "Names",
    "Poczekaj, aż skończy się bieżące zadanie.":
        "Wait until the current task finishes.",
    "Okres":
        "Period",
    "Podaj daty w formacie RRRR-MM-DD (np. 2026-11-20), „od” nie później niż „do”.":
        "Enter dates as YYYY-MM-DD (e.g. 2026-11-20), “from” not later than “to”.",
    "Sprawdzam… (szczegóły w logu głównego okna)":
        "Checking… (details in the main window log)",
    "Zmiana nazw":
        "Renaming",
    "Okres od":
        "Period from",
    "do":
        "to",
    "RRRR-MM-DD. Sprawdzanie tylko czyta dane z Garmina i Stravy.":
        "YYYY-MM-DD. Checking only reads data from Garmin and Strava.",
    "Zaznacz wszystkie":
        "Select all",
    "Odznacz wszystkie":
        "Deselect all",
    "błąd — log":
        "error — log",
    "Zmienić nazwy {n} aktywności w Garmin Connect?\n\n• ze Stravy: {n_s}\n• z listy Trainers2Connect: {x}\n\nZmieniana jest tylko nazwa — dane aktywności zostają. Stare nazwy zapisuję w renames.json. Szacowany czas ok. {max} min.":
        "Rename {n} activities in Garmin Connect?\n\n• from Strava: {n_s}\n• from the Trainers2Connect list: {x}\n\nOnly the name changes — the activity data stays. Old names are saved to renames.json. Estimated time about {max} min.",
    "Zmień nazwy zaznaczonych ({n})":
        "Rename selected ({n})",
    "Aktywności w Garmin Connect dostają nazwę tej samej aktywności na Stravie (pobraną przez API Stravy).\n{zwift}\nZmienia się tylko nazwa — stara zostaje zapisana w renames.json.":
        "Activities in Garmin Connect get the name of the same activity on Strava (fetched through the Strava API).\n{zwift}\nOnly the name changes — the old one is saved to renames.json.",
    "Automatycznie dla nowych aktywności — w tle co {auto_names_interval_min} min, ostatnie {auto_names_days} dni (zmiana w Ustawieniach)":
        "Automatically for new activities — in the background every {auto_names_interval_min} min, last {auto_names_days} days (change in Settings)",
    # strava_api.py
    "nie udzielono zgody na stronie Stravy":
        "consent was not granted on the Strava page",
    "Strava ogranicza liczbę zapytań — spróbuj za 15 minut":
        "Strava is limiting requests — try again in 15 minutes",
    "podaj Client ID i Client Secret swojej aplikacji API Stravy":
        "enter the Client ID and Client Secret of your Strava API application",
    "nie zaznaczono zgody na odczyt aktywności — połącz się ponownie i zostaw zaznaczone „Wyświetl dane o swoich aktywnościach”":
        "read access to activities was not granted — connect again and leave “View data about your activities” checked",
    "brak zapisanego logowania do Stravy":
        "no saved Strava login",
    "nie połączono ze Stravą":
        "not connected to Strava",
    "Strava odrzuciła token — połącz się ponownie":
        "Strava rejected the token — connect again",
    "Strava ogranicza liczbę zapytań (100 na 15 min, 1000 na dzień) — spróbuj za 15 minut":
        "Strava is limiting requests (100 per 15 min, 1000 per day) — try again in 15 minutes",
    "Nieprawidłowe żądanie":
        "Invalid request",
    "Zacznij logowanie jeszcze raz z aplikacji.":
        "Start the login again from the app.",
    "logowanie przerwane":
        "login aborted",
    "Strava odrzuciła Client ID lub Client Secret — sprawdź je na strava.com/settings/api":
        "Strava rejected the Client ID or Client Secret — check them at strava.com/settings/api",
    "logowanie do Stravy wygasło — połącz się ponownie":
        "the Strava login has expired — connect again",
    "Strava: nieoczekiwana odpowiedź listy aktywności":
        "Strava: unexpected activity list response",
    "Nie połączono":
        "Not connected",
    "Nie udzielono zgody. Możesz zamknąć tę kartę.":
        "Consent was not granted. You can close this tab.",
    "Połączono ze Stravą":
        "Connected to Strava",
    "Możesz zamknąć tę kartę i wrócić do Trainers2Connect.":
        "You can close this tab and go back to Trainers2Connect.",
    "Strava odrzuciła logowanie (HTTP {status_code})":
        "Strava rejected the login (HTTP {status_code})",
    "Strava: błąd logowania HTTP {status_code}":
        "Strava: login error HTTP {status_code}",
    "Strava: HTTP {status_code} dla {path}":
        "Strava: HTTP {status_code} for {path}",
    "brak połączenia ze Stravą ({__name__})":
        "no connection to Strava ({__name__})",
    "Strava: nieoczekiwana odpowiedź dla {path}":
        "Strava: unexpected response for {path}",
    # switch_window.py
    "Podmiana aktywności":
        "Replace activities",
    "\n\nTo pierwsza wymiana. Zalecamy najpierw wymienić jedną jazdę i sprawdzić wynik w Garmin Connect (dwuklik na wierszu otwiera aktywność).":
        "\n\nThis is your first replacement. We recommend replacing one ride first and checking the result in Garmin Connect (double-click a row to open the activity).",
    "Analizuj":
        "Analyze",
    "Zaznacz gotowe":
        "Select ready",
    "Wymień zaznaczone":
        "Replace selected",
    "Czas · dystans · moc · tętno":
        "Time · distance · power · heart rate",
    "Do usunięcia w Garmin Connect":
        "To delete in Garmin Connect",
    "Uwagi":
        "Notes",
    "Podmiana":
        "Replace",
    "Podaj daty w formacie RRRR-MM-DD (np. 2024-12-19), „od” nie później niż „do”.":
        "Enter dates as YYYY-MM-DD (e.g. 2024-12-19), “from” not later than “to”.",
    "Analizuję… (szczegóły w logu głównego okna)":
        "Analyzing… (details in the main window log)",
    "Kliknij „Analizuj”, a potem zaznacz jazdy kwadracikiem (albo „Zaznacz gotowe”).":
        "Click “Analyze”, then select rides with the checkbox (or “Select ready”).",
    "Wymiana jazd":
        "Replacing rides",
    ".\n• Z Garmin Connect zostanie usuniętych {n_del} aktywności — najpierw każda zostanie zapisana jako kopia w:\n  {folder}\n\nUsunięcia w Garmin Connect nie da się cofnąć — można jedynie zaimportować kopię. Wskaźniki Garmina z przeszłości (obciążenie, efekt treningowy, VO2max) mogą się nie przeliczyć.\n\nPrzerwa między jazdami: {switch_pause_s} s — szacowany czas ok. {max} min.":
        ".\n• {n_del} activities will be deleted from Garmin Connect — each one is first saved as a backup in:\n  {folder}\n\nA deletion in Garmin Connect cannot be undone — you can only import the backup. Past Garmin metrics (training load, training effect, VO2max) may not be recalculated.\n\nPause between rides: {switch_pause_s} s — estimated time about {max} min.",
    "{zname}  (+{x} osobno)":
        "{zname}  (+{x} separately)",
    "Pokaż pominięte":
        "Show skipped",
    "Przerwa między jazdami":
        "Pause between rides",
    "Kopie aktywności":
        "Activity backups",
    "{x} ({source}, {minutes} min)":
        "{x} ({source}, {minutes} min)",
    " ({n_multi} sesji składa się z kilku plików)":
        " ({n_multi} sessions consist of several files)",
    "bez tętna":
        "no heart rate",
    "Zaznaczono: {n} (usunięcie {n_del} w Garminie)  ·  Do wymiany: {n_ready}  ·  Podmienione: {n_done}":
        "Selected: {n} (deleting {n_del} in Garmin)  ·  To replace: {n_ready}  ·  Replaced: {n_done}",
    "Wymień zaznaczone ({n})":
        "Replace selected ({n})",
    # switcher.py
    "kopia zapasowa…":
        "backup…",
    "nie wszystkie jazdy mają nową aktywność — nie usuwam starych":
        "not all rides have a new activity — not deleting the old ones",
    "usuwanie starej aktywności…":
        "deleting the old activity…",
    "w tym czasie jest inna aktywność: ":
        "another activity at this time: ",
    "brak aktywności w Garminie w tym czasie — tylko wysyłka (domyślnie pominięte)":
        "no activity in Garmin at this time — upload only (skipped by default)",
    "do usunięcia {n} aktywności":
        "to delete: {n} activities",
    "kopia aktywności {id} nie jest poprawnym plikiem — nic nie usunięto":
        "the backup of activity {id} is not a valid file — nothing was deleted",
    "wysyłanie{part}…":
        "sending{part}…",
    "  wysłano {name}: aktywność {new_id}":
        "  sent {name}: activity {new_id}",
    "  kopia: {name}":
        "  backup: {name}",
    "  {name}: uwaga — {w}":
        "  {name}: note — {w}",
    "szukam nowej aktywności{part}…":
        "looking for the new activity{part}…",
    "Garmin nie potwierdził aktywności z pliku {name} — stare zostają nietknięte. Plik: {out}":
        "Garmin did not confirm the activity from file {name} — the old ones are left untouched. File: {out}",
    "nadawanie nazwy{part}…":
        "setting the name{part}…",
    "  usunięto: {x} ({id}, {source}, {minutes} min)":
        "  deleted: {x} ({id}, {source}, {minutes} min)",
    "  {name}: Garmin — ten plik już był wysłany, szukam go":
        "  {name}: Garmin — this file was already sent, looking for it",
    "  aktywności {id} już nie ma w Garminie":
        "  activity {id} is no longer in Garmin",
    "  nie udało się nadać nazwy ({ex})":
        "  could not set the name ({ex})",
    # zwift_api.py
    "Zwift: za dużo prób logowania — spróbuj za kilka minut":
        "Zwift: too many login attempts — try again in a few minutes",
    "brak zapisanego logowania do Zwift":
        "no saved Zwift login",
    "logowanie do Zwift wygasło — zaloguj się ponownie":
        "the Zwift login has expired — log in again",
    "Zwift odrzucił e-mail lub hasło. Użyj danych, którymi logujesz się na zwift.com (przy logowaniu przez Apple/Google ustaw najpierw hasło do konta Zwift).":
        "Zwift rejected the e-mail or password. Use the details you sign in with on zwift.com (if you sign in with Apple/Google, set a Zwift account password first).",
    "nie zalogowano do Zwift":
        "not logged in to Zwift",
    "logowanie do Zwift wygasło ({x}) — zaloguj się ponownie":
        "the Zwift login has expired ({x}) — log in again",
    "Zwift: błąd logowania HTTP {status_code}":
        "Zwift: login error HTTP {status_code}",
    "Zwift: HTTP {status_code} dla {path}":
        "Zwift: HTTP {status_code} for {path}",
    "brak połączenia z Zwift ({__name__})":
        "no connection to Zwift ({__name__})",
    "Zwift: nieoczekiwana odpowiedź dla {path}":
        "Zwift: unexpected response for {path}",
    # stała
    "Błąd":
        "Bug",
    "Pomysł":
        "Idea",
    "Inne":
        "Other",
    "Jak w Windows":
        "Same as Windows",
    "Ciemny":
        "Dark",
    "Jasny":
        "Light",
    "do wymiany":
        "to replace",
    "do dokończenia (usunięcie)":
        "to finish (deletion)",
    "bez pary w Garminie":
        "no match in Garmin",
    "Podmieniono":
        "Replaced",
    "pominięto — inna aktywność":
        "skipped — other activity",
    "Inne — własne ID produktu":
        "Other — custom product ID",
    "Aplikacja":
        "App",
    "Licznik":
        "Bike computer",
    "Trenażer":
        "Trainer",
    "Zegarek":
        "Watch",
    "Watopia":
        "Watopia",
    "Makuri Islands":
        "Makuri Islands",
    "Crit City":
        "Crit City",
    "Francja":
        "France",
    "Nowy Jork":
        "New York",
    "Londyn":
        "London",
    "Richmond":
        "Richmond",
    "Paryż":
        "Paris",
    "Innsbruck":
        "Innsbruck",
    "Yorkshire":
        "Yorkshire",
    "Szkocja":
        "Scotland",
    "Włączone":
        "On",
    "Wyłączone":
        "Off",
    # dialogs.py — wysyłka zgłoszeń
    "Znalazłeś błąd, masz pomysł albo uwagę? Napisz — zgłoszenie trafi prosto do autora aplikacji.":
        "Found a bug, have an idea or a remark? Write — your message goes straight to the app's author.",
    "Twój e-mail (jeśli chcesz odpowiedzi):":
        "Your e-mail (if you want a reply):",
    "Do zgłoszenia dołączana jest wersja aplikacji i Windows.":
        "The app and Windows versions are added to the message.",
    "Wyślij":
        "Send",
    "Sprawdź adres e-mail (albo zostaw pole puste).":
        "Check the e-mail address (or leave the field empty).",
    "Wysyłanie…":
        "Sending…",
    "Wysłano — dziękuję za zgłoszenie!":
        "Sent — thank you for your feedback!",
    "Wyślij ponownie":
        "Send again",
    "błąd serwera":
        "server error",
    "brak połączenia z internetem":
        "no internet connection",
    # undo.py / undo_window.py — cofanie zmian
    "przywrócono":
        "restored",
    "zmieniona ręcznie — pominięto":
        "renamed manually — skipped",
    "już ma dawną nazwę":
        "already has the old name",
    "nie ma w Garminie":
        "not in Garmin",
    " Wcześniej cofnięte: {n} (niezaznaczone).":
        " Undone earlier: {n} (not selected).",
    "Cofanie nazw: {n} aktywności.":
        "Undoing names: {n} activities.",
    "Koniec cofania nazw: przywrócono {ok}, pominięto (zmienione ręcznie) {changed}, już miały dawną nazwę {already}, brak w Garminie {missing}, błędy {failed}.":
        "Undoing names finished: restored {ok}, skipped (renamed manually) {changed}, already had the old name {already}, not in Garmin {missing}, errors {failed}.",
    "Nazwy zmieniły się po cofnięciu — kliknij „Sprawdź”, żeby odświeżyć listę.":
        "Names changed after the undo — click “Check” to refresh the list.",
    "cofanie…":
        "undoing…",
    "Koniec cofania podmian: cofnięto {ok}, błędy {failed}.":
        "Undoing replacements finished: undone {ok}, errors {failed}.",
    "[{i}/{n}] Cofanie podmiany: {when}":
        "[{i}/{n}] Undoing replacement: {when}",
    "Cofnięto":
        "Undone",
    "Cofnij zmiany…":
        "Undo changes…",
    "cofnięte wcześniej":
        "undone earlier",
    "Cofnij podmiany…":
        "Undo replacements…",
    "podmianę cofnięto — zaznacz jazdę, jeśli chcesz podmienić ją jeszcze raz":
        "replacement undone — select the ride if you want to replace it again",
    "w kopii nie ma pliku FIT":
        "there is no FIT file in the backup",
    "brak kopii na dysku: {path} — nic nie zmieniono":
        "backup missing on disk: {path} — nothing was changed",
    "przywracanie{part}…":
        "restoring{part}…",
    "  przywrócono {name}: aktywność {new_id}":
        "  restored {name}: activity {new_id}",
    "szukam przywróconej aktywności{part}…":
        "looking for the restored activity{part}…",
    "  {name}: Garmin — ta aktywność już jest, szukam jej":
        "  {name}: Garmin — this activity is already there, looking for it",
    "Cofnij zmiany nazw":
        "Undo name changes",
    "Aktywności w Garmin Connect wracają do nazwy sprzed zmiany (z renames.json). Nazwa wraca tylko wtedy, gdy w Garminie nadal jest ta nadana przez aplikację — nazw zmienionych później ręcznie nie ruszam.\nCofnięte aktywności automatyczne nazwy pomijają; w oknie nazw są niezaznaczone. Dwuklik otwiera aktywność.":
        "Activities in Garmin Connect get back the name they had before the change (from renames.json). A name is restored only if Garmin still shows the name given by the app — names you changed manually later are left alone.\nAutomatic names skip undone activities; in the names window they are not selected. Double-click opens the activity.",
    "Cofnij podmiany":
        "Undo replacements",
    "1 aktywność":
        "1 activity",
    "brak kopii na dysku":
        "backup missing on disk",
    "Cofnij zaznaczone":
        "Undo selected",
    "Zmieniono":
        "Changed",
    "Obecna nazwa (nadana)":
        "Current name (given)",
    "Wróci nazwa":
        "Name to restore",
    "Przywrócić dawne nazwy {n} aktywności w Garmin Connect?\n\nNazwa wraca tylko tam, gdzie w Garminie nadal jest nazwa nadana przez aplikację. Szacowany czas ok. {minutes} min.":
        "Restore old names of {n} activities in Garmin Connect?\n\nA name is restored only where Garmin still shows the name given by the app. Estimated time about {minutes} min.",
    "Jazda":
        "Ride",
    "Wróci z kopii":
        "Restored from backup",
    "{n} aktywności":
        "{n} activities",
    "Szukaj:":
        "Search:",
    "Zaznacz wszystkie widoczne":
        "Select all visible",
    "Do cofnięcia: {n_all}  ·  na liście: {n_vis}  ·  zaznaczono: {n}":
        "To undo: {n_all}  ·  listed: {n_vis}  ·  selected: {n}",
    "Cofnij zaznaczone ({n})":
        "Undo selected ({n})",
    "cofnięta podmiana":
        "replacement undone",
    # pliki .fit z feedu Zwifta
    'Pliki .fit Zwift':
        'Zwift .fit files',
    'Pobieranie plików .fit Zwift z folderu':
        'Get Zwift .fit files from a folder',
    'Pobieranie plików .fit Zwift z feedu':
        'Get Zwift .fit files from the feed',
    'Folder na pliki .fit pobrane z feedu Zwifta':
        'Folder for .fit files downloaded from the Zwift feed',
    'Nie można utworzyć folderu na pliki z feedu:\n{src}\n({e})':
        'Can’t create the folder for feed files:\n{src}\n({e})',
    'Zwift: aktywność {id} nie ma pliku .fit':
        'Zwift: activity {id} has no .fit file',
    'Zwift: HTTP {status_code} przy pobieraniu pliku .fit':
        'Zwift: HTTP {status_code} while downloading the .fit file',
    'Zwift: pobrany plik nie jest plikiem .fit':
        'Zwift: the downloaded file is not a .fit file',
    'Zwift: zalogowano.':
        'Zwift: logged in.',
    '  pobrano {n} plików…':
        '  downloaded {n} files…',
    "Pobierz aktywności z folderów":
        "Get activities from folders",
    "Nowy adres:":
        "New location:",
    "Stary adres:":
        "Old location:",
    "Zaznacz co najmniej jeden folder z treningami.":
        "Tick at least one workouts folder.",
    "z ostatnich":
        "from the last",
    "Liczba dni feedu: od 1 do {max}.":
        "Number of feed days: from 1 to {max}.",
    "Kopiuj treść":
        "Copy text",
    "Skopiowano treść zgłoszenia.":
        "Message text copied.",
    "Nie udało się wysłać ({err}). Spróbuj ponownie za chwilę albo skopiuj treść i wyślij później.":
        "Couldn’t send ({err}). Try again in a moment, or copy the text and send it later.",
    # date_picker.py
    "Styczeń":
        "January",
    "Luty":
        "February",
    "Marzec":
        "March",
    "Kwiecień":
        "April",
    "Maj":
        "May",
    "Czerwiec":
        "June",
    "Lipiec":
        "July",
    "Sierpień":
        "August",
    "Wrzesień":
        "September",
    "Październik":
        "October",
    "Listopad":
        "November",
    "Grudzień":
        "December",
    "Pn":
        "Mo",
    "Wt":
        "Tu",
    "Śr":
        "We",
    "Cz":
        "Th",
    "Pt":
        "Fr",
    "So":
        "Sa",
    "Nd":
        "Su",
    "Dzisiaj":
        "Today",
    # MyWhoosh
    "Automatycznie przetwarzaj nowe treningi do GC":
        "Automatically process new workouts to GC",
    "Feed Zwifta":
        "Zwift feed",
    "Jesteś połączony z {service}{who}.\n\nWylogować? Zapisany token zostanie usunięty, a treningi {service} znikną z listy. Pobrane pliki zostaną w folderze.":
        "You are connected to {service}{who}.\n\nLog out? The saved token will be deleted and {service} workouts will disappear from the list. Downloaded files stay in their folder.",
    "{service}: zalogowano.":
        "{service}: logged in.",
    "Automatycznie przenieś treningi ze Zwifta i MyWhoosh do Garmin Connect\nz możliwością wyboru urządzenia Garmin.":
        "Automatically move your Zwift and MyWhoosh workouts to Garmin Connect,\nwith a choice of Garmin device.",
    "{service}: wylogowano.":
        "{service}: logged out.",
    "{service}: loguję…":
        "{service}: logging in…",
    "{feed}: sprawdzam aktywności z ostatnich {days} dni…":
        "{feed}: checking activities from the last {days} days…",
    "{feed}: aktywności {n}, pobrano nowych plików: {n2}.":
        "{feed}: {n} activities, new files downloaded: {n2}.",
    "{service}: logowanie anulowane.":
        "{service}: login cancelled.",
    "{feed}: nie udało się pobrać plików ({e}).":
        "{feed}: could not download files ({e}).",
    "{feed}: nie można zapisać pliku w {folder} ({e}).":
        "{feed}: cannot save a file in {folder} ({e}).",
    " Konto {service} służy tylko do pobrania nazw i plików .fit aktywności oraz Twojego FTP.":
        " The {service} account is only used to download activity names and .fit files, and your FTP.",
    "{service}: pobrany plik nie jest plikiem .fit":
        "{service}: the downloaded file is not a .fit file",
    "{service} udostępnia ten trening tylko jako GPX, bez pliku .fit":
        "{service} offers this workout only as GPX, without a .fit file",
    "logowanie do {service} wygasło — zaloguj się ponownie":
        "{service} login has expired — log in again",
    "{service}: nieoczekiwana odpowiedź — serwis mógł zmienić swój interfejs":
        "{service}: unexpected response — the service may have changed its interface",
    "brak zapisanego logowania do {service}":
        "no saved {service} login",
    "{service}: za dużo zapytań — spróbuj za kilkanaście minut":
        "{service}: too many requests — try again in about 15 minutes",
    "{service} odrzuca połączenia aplikacji (ochrona przed botami). Pobierz plik .fit ręcznie na stronie {service} i dodaj go przyciskiem „Dodaj plik…”":
        "{service} rejects the app’s connections (bot protection). Download the .fit file manually from the {service} website and add it with “Add file…”",
    "{service}: błąd serwera HTTP {status_code}":
        "{service}: server error HTTP {status_code}",
    "{service}: HTTP {status_code} przy pobieraniu pliku .fit":
        "{service}: HTTP {status_code} while downloading the .fit file",
    "brak połączenia z {service} ({name})":
        "no connection to {service} ({name})",
    "MyWhoosh odrzucił logowanie: „{message}”. Użyj e-maila i hasła konta MyWhoosh (przy logowaniu przez Apple/Google ustaw najpierw hasło).":
        "MyWhoosh rejected the login: “{message}”. Use the e-mail and password of your MyWhoosh account (if you sign in with Apple/Google, set a password first).",
    "Twoje konto MyWhoosh jest teraz używane na innym urządzeniu, a MyWhoosh pozwala tylko na jedno naraz. Zamknij MyWhoosh wszędzie (komputer, telefon, tablet, telewizor), odczekaj kilka minut i zaloguj się tu ponownie.\n\nOdpowiedź MyWhoosh: {message}":
        "Your MyWhoosh account is in use on another device, and MyWhoosh allows only one at a time. Close MyWhoosh everywhere (computer, phone, tablet, TV), wait a few minutes and log in here again.\n\nMyWhoosh reply: {message}",
    "Logowanie do MyWhoosh — {host}":
        "MyWhoosh login — {host}",
    "MyWhoosh: zaloguj się na stronie, która otworzy się w osobnym oknie…":
        "MyWhoosh: log in on the page that opens in a separate window…",
    "Okno ze stroną MyWhoosh nie działa na tym komputerze (brak składnika Microsoft Edge WebView2). Zaloguj się tutaj — MyWhoosh musi być wtedy zamknięty na innych urządzeniach.":
        "The MyWhoosh page window does not work on this computer (Microsoft Edge WebView2 is missing). Log in here — MyWhoosh must then be closed on other devices.",
    "MyWhoosh prosi o potwierdzenie nowego urządzenia. Otwórz wiadomość od MyWhoosh (sprawdź też spam), potwierdź urządzenie i zaloguj się tu ponownie.\n\nOdpowiedź MyWhoosh: {message}":
        "MyWhoosh asks you to confirm a new device. Open the message from MyWhoosh (check spam too), confirm the device and log in here again.\n\nMyWhoosh reply: {message}",
    "nie zalogowano do {service}":
        "not logged in to {service}",
    "{service}: HTTP {status_code} dla {path}":
        "{service}: HTTP {status_code} for {path}",
    "{service} nie ma pliku .fit tej aktywności":
        "{service} has no .fit file for this activity",
    "{service} nie podał adresu pliku .fit":
        "{service} did not provide a .fit file address",
    "Treningi z MyWhoosh":
        "Workouts from MyWhoosh",
    "Pliki .fit pobierają się same po zalogowaniu w głównym oknie.":
        ".fit files download by themselves after you log in in the main window.",
    "Liczba dni dla MyWhoosh: od 1 do {max}.":
        "Number of days for MyWhoosh: 1 to {max}.",
    "Wybierz osobne foldery na pliki ze Zwifta i MyWhoosh.":
        "Choose separate folders for Zwift and MyWhoosh files.",
    # kafelki połączeń i filtr źródeł
    "Połącz z Garmin":
        "Connect Garmin",
    "Garmin połączony":
        "Garmin connected",
    "Połącz ze Stravą":
        "Connect Strava",
    "Strava połączona":
        "Strava connected",
    "Przerwij łączenie":
        "Stop connecting",
    "Połącz ze Zwift":
        "Connect Zwift",
    "Zwift połączony":
        "Zwift connected",
    "Połącz z MyWhoosh":
        "Connect MyWhoosh",
    "MyWhoosh połączony":
        "MyWhoosh connected",
    "Pokaż treningi:":
        "Show workouts:",
    "Garmin: zapisane logowanie wygasło — kliknij „Połącz z Garmin”.":
        "Garmin: the saved login has expired — click “Connect Garmin”.",
    "Strava: nie połączono — kliknij „Połącz ze Stravą”, żeby nadać nazwy ze Stravy.":
        "Strava: not connected — click “Connect Strava” to apply Strava names.",
    "{feed}: zaloguj się do {service} (kafelek u góry okna), żeby pobrać pliki .fit.":
        "{feed}: log in to {service} (tile at the top of the window) to download .fit files.",
    "Aplikacja pobiera z konta Zwift pliki .fit razem z nazwami. Przy dużej liczbie dni pierwsze pobieranie może potrwać kilka minut. Wymaga połączenia ze Zwift — „Połącz ze Zwift” w głównym oknie.":
        "The app downloads .fit files together with their names from your Zwift account. With a large number of days the first download may take a few minutes. Requires a Zwift connection — “Connect Zwift” in the main window.",
    " i ":
        " and ",
    "Wszystkie":
        "All files",
    "zmieniono":
        "renamed",
    "nie dokończono logowania w przeglądarce w ciągu {n} min":
        "logging in in the browser was not completed within {n} min",
    "Strava połączona, ale bez zgody na prywatne aktywności („tylko ja”) — aplikacja nie zobaczy ich nazw. Aby to zmienić, rozłącz Stravę i połącz ponownie, zostawiając zaznaczone wszystkie zgody.":
        "Strava is connected, but without permission to see private activities (“Only You”) — the app will not see their names. To change this, disconnect Strava and connect again, leaving all permissions ticked.",
    # automat, cofnięte podmiany, praca w tle
    "cofnięto podmianę {when}":
        "replacement undone {when}",
    "! zegarek nagrał o {round} min dłużej niż trwa jazda z pliku — sprawdź, czy nie ma tam innego treningu (domyślnie niezaznaczone)":
        "! the watch recorded {round} min more than the ride in the file — check whether it contains another workout (unticked by default)",
    "błąd wysyłki — spróbuję ponownie":
        "upload error — will retry",
    "{label}: wysyłka nieudana ({ex}) — spróbuję ponownie później.":
        "{label}: upload failed ({ex}) — will retry later.",
    "Nie udało się wysłać: {names}. Wyślij ręcznie — szczegóły w logu.":
        "Could not upload: {names}. Upload manually — see the log for details.",
    "Kończę sprawdzanie w tle — zaraz zacznę.":
        "Finishing a background check — starting in a moment.",
    # przejście ze starej nazwy aplikacji
    # podmiana: Zwift i MyWhoosh
    "Podmiana aktywności w Garmin Connect":
        "Replace activities in Garmin Connect",
    "Podmiana: {n} pełnych jazd w okresie {d1:%d.%m.%Y}–{d2:%d.%m.%Y}.":
        "Replace: {n} full rides between {d1:%d.%m.%Y} and {d2:%d.%m.%Y}.",
    "Uwaga: {warn} jazd z ostrzeżeniem (np. brak tętna w pliku jazdy) nie zaznaczono — sprawdź kolumnę Uwagi.":
        "Note: {warn} rides with a warning (e.g. no heart rate in the ride file) were not selected — check the Notes column.",
    "Jazda z pliku":
        "Ride from file",
    "Zamienia w Garmin Connect jazdy nagrane zegarkiem (albo wysłane bezpośrednio przez platformę) na te same jazdy z plików Zwifta albo MyWhoosh z podpisem wybranego urządzenia Garmin.\nKażda usuwana aktywność jest najpierw zapisywana jako kopia, a usuwana dopiero wtedy, gdy Garmin potwierdzi nową.":
        "Replaces rides in Garmin Connect recorded by a watch (or sent directly by the platform) with the same rides from Zwift or MyWhoosh files, signed with the selected Garmin device.\nEach activity to be deleted is first saved as a backup and deleted only after Garmin confirms the new one.",
    "Wymienić {n} jazd?\n\n• Do Garmin Connect zostanie wysłanych {n_up} plików — każdy jako osobna aktywność":
        "Replace {n} rides?\n\n• {n_up} files will be sent to Garmin Connect — each as a separate activity",
    "{name} bezpośrednio":
        "{name} directly",
    "zegarek nagrał o {round} min dłużej niż trwa jazda z pliku":
        "the watch recorded {round} min longer than the ride in the file",
    "! plik jazdy bez tętna, a zegarek je zmierzył — tętno zostałoby utracone (domyślnie niezaznaczone)":
        "! ride file without heart rate, but the watch recorded it — heart rate would be lost (not selected by default)",
    "pliki jazd: {n} → osobne aktywności: {n}":
        "ride files: {n} → separate activities: {n}",
    "Usunięta aktywność z zegarka wraca do Garmin Connect z kopii (jako import — nie trafi drugi raz do Stravy) i dostaje dawną nazwę. Dopiero gdy wróci, podmienione aktywności są usuwane.\nPrzywrócona aktywność jest nowa w Garmin Connect: dane z zegarka wracają w całości, ale komentarze, polubienia, zdjęcia, sprzęt i notatki dodane w Garminie — nie.":
        "The deleted watch activity returns to Garmin Connect from the backup (as an import — it will not reach Strava a second time) and gets its old name. Only after it is back are the replacement activities deleted.\nThe restored activity is new in Garmin Connect: the watch data comes back in full, but comments, likes, photos, gear and notes added in Garmin do not.",
    "Zostanie usunięte":
        "To be deleted",
    "Cofnąć {n} podmian?\n\n• {n_rest} aktywności wróci z kopii do Garmin Connect (jako nowe aktywności, z dawną nazwą),\n• potem {n_del} podmienionych aktywności zostanie usuniętych z Garmin Connect.\n\nNie wrócą komentarze, polubienia, zdjęcia, sprzęt i notatki dodane w Garminie. Pliki jazd zostają na dysku. Szacowany czas ok. {minutes} min.":
        "Undo {n} replacements?\n\n• {n_rest} activities will return from backups to Garmin Connect (as new activities, with their old names),\n• then {n_del} replacement activities will be deleted from Garmin Connect.\n\nComments, likes, photos, gear and notes added in Garmin will not come back. The ride files stay on disk. Estimated time about {minutes} min.",
    "usuwanie podmienionej aktywności…":
        "deleting the replacement activity…",
    "  usunięto podmienioną aktywność: {id}":
        "  deleted replacement activity: {id}",
    "Garmin nie potwierdził przywróconej aktywności z kopii {name} — podmienione aktywności zostają nietknięte.":
        "Garmin did not confirm the activity restored from backup {name} — the replacement activities are left untouched.",
    "zegarek":
        "watch",
    # podmiana z danymi z zegarka
    "Dołącz dane z zegarka":
        "Add watch data",
    "tętno, moc, stamina, oddech i HRV z nagrania, trasa i dystans z pliku jazdy":
        "heart rate, power, stamina, respiration and HRV from the recording, route and distance from the ride file",
    "Efekt treningowy i obciążenie":
        "Training effect and load",
    "liczy Garmin":
        "calculated by Garmin",
    "z zegarka":
        "from the watch",
    "\n\nDo {n} jazd zostaną dołączone dane z zegarka. Efekt treningowy i obciążenie: {effect}.":
        "\n\nWatch data will be added to {n} rides. Training effect and load: {effect}.",
    "wysłana wcześniej":
        "uploaded earlier",
    "z danymi z zegarka":
        "with watch data",
    "z danymi z zegarka: {n} z {m} jazd":
        "with watch data: {n} of {m} rides",
    "zastąpi wersję wysłaną wcześniej bez tych danych":
        "will replace the version uploaded earlier without this data",
    "bez nagrania z zegarka — zwykła podmiana":
        "no watch recording — plain replacement",
    "! jazdy wysłane jako jedna scalona aktywność — danych z zegarka nie da się dołączyć, a nagranie zostałoby usunięte (domyślnie niezaznaczone)":
        "! rides uploaded as a single merged activity — watch data can’t be added, and the recording would be deleted (not selected by default)",
    "do uzupełnienia":
        "watch data available",
    "nagranie jest w kopii — jazda z danymi z zegarka zastąpi obecną wersję":
        "the recording is in the backup — the ride with watch data will replace the current version",
    "zegarek nie objął {n} min jazdy":
        "the watch missed {n} min of the ride",
    " (do uzupełnienia: {n})":
        " (watch data available: {n})",
    "\n\nW tym jazdy podmienione wcześniej: {n}. Nowa wersja zastąpi obecną i zachowa jej nazwę, ale komentarze, polubienia i zdjęcia dodane do obecnej przepadną.":
        "\n\nRides replaced earlier among them: {n}. The new version replaces the current one and keeps its name, but comments, likes and photos added to the current one will be lost.",
    "Podmiana: jazdy podmienione wcześniej, do których można dołączyć dane z zegarka z kopii: {n} (niezaznaczone).":
        "Replacement: rides replaced earlier that can get watch data from backups: {n} (not selected).",
    "łączenie z danymi z zegarka…":
        "adding watch data…",
    "  {name}: dołączono dane z zegarka (z pliku jazdy uzupełniono {filled} s bez nagrania i {dropouts} s zaniku mocy)":
        "  {name}: watch data added (filled in from the ride file: {filled} s without a recording and {dropouts} s of power dropouts)",
    "nagranie z zegarka obejmuje więcej niż tę jazdę — efekt treningowy i obciążenie policzy Garmin":
        "the watch recording covers more than this ride — Garmin will calculate the training effect and load",
    "nie udało się dołączyć danych z zegarka ({ex}) — stare aktywności zostają nietknięte. Żeby podmienić jazdę bez tych danych, wyłącz „Dołącz dane z zegarka”.":
        "could not add watch data ({ex}) — the old activities are left untouched. To replace the ride without this data, turn off “Add watch data”.",
    "nagranie nie pochodzi z urządzenia Garmin":
        "the recording does not come from a Garmin device",
    "nieznany układ nagrania z zegarka":
        "unknown layout of the watch recording",
    "plik jazdy nie ma podsumowania":
        "the ride file has no summary",
    "w pliku nie ma punktów jazdy":
        "the file has no ride data points",
    "nagranie z zegarka nie obejmuje tej jazdy":
        "the watch recording does not cover this ride",
    "zegarek i plik jazdy różnią się o {n} s — dane przesunięto":
        "the watch and the ride file differ by {n} s — the data has been shifted",
    "tętno z zegarka i z pliku jazdy różni się średnio o {n} — sprawdź, czy to ten sam trening":
        "heart rate from the watch and from the ride file differs by {n} on average — check that it is the same workout",
    "zegarek nie nagrał {n} min tej jazdy — tętno, moc i kadencja są tam z pliku jazdy":
        "the watch did not record {n} min of this ride — heart rate, power and cadence come from the ride file there",
}
