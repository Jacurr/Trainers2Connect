"""English Help (translation of help_text.HELP — keep the same sections, order and paragraph count)."""

HELP_EN: list[tuple[str, list[str]]] = [
    ("What the app is for", [
        "• After a workout it automatically gathers activities (.fit files) from three platforms in one list and "
        "processes them according to your settings.",
        "\tZWIFT — saved on disk or downloaded from your account (the whole history can be downloaded)",
        "\tMYWHOOSH — downloaded from your account (the whole history can be downloaded)",
        "• It changes their signature to the Garmin device of your choice and uploads them to Garmin Connect — when "
        "you click or automatically. The contents of the original files are not changed. The workout data (power, "
        "heart rate, cadence, speed, route) stays unchanged — only the information about which device recorded the "
        "workout changes. Thanks to this, challenges and badges in Garmin Connect count (unlike with the direct "
        "connection). Copies with the new signature go to the processed files folder (the “Processed files” button "
        "opens it).",
        "• It can rename workouts in Garmin Connect to match Strava, for new activities or for your "
        "whole history.",
        "• Did you record your Zwift/MyWhoosh rides with a Garmin device at the same time and delete the copy from the "
        "app? You can replace those workouts, one by one or in bulk, with the original Zwift/MyWhoosh ones — with the "
        "map, all the data, the name, and with the signature changed to the Garmin device of your choice.",
    ]),
    ("Window layout", [
        "• Top centre: four connection tiles: Garmin, Strava, Zwift and MyWhoosh. Click “Connect …” to log in; once "
        "connected, the tile is green, e.g. “✓ Garmin connected”, and clicking it lets you log out.",
        "• Top right: the “Settings”, “Help” "
        "(F1 also opens Help) and “Send feedback” buttons. Next to them are tools for your Garmin Connect "
        "history: “Replace activities in Garmin Connect” and “Strava names in Garmin Connect” — they open "
        "in windows that belong to the main one (one taskbar icon; they hide together with it).",
        "• Top left: the app name and a link to support the author.",
        "• Bar above the list: selection buttons, “Add file…”, “Refresh”, the list period (“Period from … "
        "to …”), the “Device” list (for choosing the Garmin device) and two background switches: “Automatically process new workouts to GC” "
        "and, below it, “Automatically rename new workouts in GC” (Strava names).",
        "• “Show workouts” (on the bar above the list): untick Zwift or MyWhoosh to hide workouts from "
        "that source. The filter only affects the list — it does not change downloading or automatic uploading.",
        "• Bar below the list: “Process selected” (with several selected workouts from one day also "
        "“Merge and process”), the “Send to Garmin Connect” switch, “Processed files”, and on the right "
        "the counters, the “Show short / empty” switch, “Clean up short” and “Log”.",
    ]),
    ("Connecting to Garmin Connect", [
        "Click “Connect Garmin” and enter your connect.garmin.com email and password (and the verification code "
        "if you have two-step verification turned on). Once logged in, the tile shows “✓ Garmin connected”.",
        "Your password is not saved — the app only keeps a login token, so you don’t have to log in again "
        "the next time you start it. Clicking this tile lets you log out (the token is deleted).",
        "If you sign in to Garmin with Apple or Google, set a password for your Garmin account first.",
    ]),
    ("Connecting to Zwift (names from the feed)", [
        "A .fit file doesn’t contain the activity name — the Zwift feed name exists only on Zwift’s server. "
        "After you log in to Zwift, the app downloads your activity list and matches names to files "
        "by start time, e.g. “Zwift - Race: Stage 2 - …”.",
        "The app downloads the whole feed (for all files in the folder) once — after you log in or after "
        "you change the workouts folder. After that, at startup and when checking for new workouts, it only "
        "refreshes the last 30 days — names already downloaded are remembered.",
        "Logging in is optional. Without it the app names workouts itself: the world (from the first GPS "
        "point) and the type of ride, e.g. “Watopia – workout” (structured workout) or "
        "“Makuri Islands – ride”.",
        "Your Zwift password isn’t saved either — only the token.",
    ]),
    ("Workouts from MyWhoosh", [
        "MyWhoosh: after you log in (“Connect MyWhoosh” tile), the app downloads .fit files with their names from the "
        "account and shows them on the list next to your Zwift workouts. Logging out turns downloading off and hides "
        "these workouts; the downloaded files stay in their folder.",
        "• You log in on the MyWhoosh page, which opens in a separate window. The app does not see the password — it "
        "only remembers the login token. When the login expires, you have to repeat it.",
        "• In Settings you choose the folder for these files and how many recent days to download (30 by default).",
        "• Automatic uploading only covers rides finished after you logged in. In the background the app checks the "
        "account at most every 15 minutes.",
        "• MyWhoosh sometimes offers a workout only as GPX. The app will not download such a ride — the log "
        "says so.",
    ]),
    ("Strava names in Garmin Connect", [
        "The “Strava names in Garmin Connect” button opens a window where activities in Garmin Connect get "
        "the same names as on Strava (including Strava’s default names, e.g. “Afternoon Ride”).",
        "• Choose a period (the last 30 days when the window opens) and click “Check”. The app downloads the activity lists from Garmin Connect and "
        "Strava (via the official Strava API) and pairs them by start time. Checking doesn’t change anything.",
        "• Zwift workouts (matching a file in the folder, uploaded by the app or synced by Zwift) also get "
        "their Strava name. If there is no such activity on Strava, they get the name from the Trainers2Connect "
        "list — from the Zwift feed or edited by hand; a workout with no known name is left unchanged. "
        "You can turn this off in Settings (the “Strava names in Garmin Connect” section) — then Zwift workouts keep "
        "the name they were uploaded with, and only the other activities get Strava names.",
        "• Select rows and click “Rename selected”. Only the name changes; the old one is saved in "
        "renames.json, with a copy of that file in the “Kopie nazw” (name backups) subfolder of the folder "
        "chosen in Settings. There is a 2 s pause between renames, and "
        "“Stop” finishes after the current activity. Double-clicking opens the activity in Garmin Connect.",
        "• “Undo changes…” lists all name changes (with search). Selected activities get back the name they "
        "had before — but only if Garmin still shows the name given by the app; a name you changed manually "
        "later is left alone. Automatic names no longer change undone activities, and in the names window "
        "they are not selected (you can select them and rename them on purpose).",
        "Connecting to Strava (one-time): Strava requires your own API application and, since June 2026, usually also a "
        "paid Strava subscription to use it. Without a Strava connection the rest of the app works normally. Click “Connect "
        "Strava”, open strava.com/settings/api and create an application (Authorization Callback "
        "Domain: localhost), paste the “Client ID” and “Client Secret”, click “Connect” and then "
        "“Authorize” on the Strava page. You enter your Strava password only on Strava’s page; the app keeps "
        "a token and only reads activities (except the name and description of a merged workout, with a separate permission). If the Strava page shows an error instead of the “Authorize” "
        "button, check the Client ID and Callback Domain.",
        "Automatically for new activities (a separate switch in this window, “Automatically rename new "
        "workouts in GC” on the main window bar, or Settings → Background): every 30 minutes the app checks "
        "activities from the last 3 days (adjustable in Settings) and renames them by the same rules, "
        "without asking. It works independently of automatic uploading, also after you close the window. "
        "A new activity reaches Strava a few minutes after Garmin, so its "
        "name changes at the next check. If you later rename it on Strava, the next check carries the new "
        "name over to Garmin (within those days). Note: a name you changed by hand in Garmin Connect will "
        "be overwritten with the Strava name.",
        "Strava API limit: 100 requests per 15 minutes and 1000 per day — one check uses one request "
        "for every 200 activities.",
    ]),
    ("Replace activities in Garmin Connect", [
        "The “Replace activities in Garmin Connect” button opens a window that "
        "replaces rides in Garmin Connect recorded with a watch (or uploaded directly by the "
        "platform) with the same rides from Zwift or MyWhoosh files, signed as the selected Garmin device.",
        "• Enter a period (the last 30 days when the window opens) and click “Analyze” — the app reads the Zwift files (the folders from Settings and "
        "both Zwift folders: AppData and Documents), the activity list from Garmin Connect and the names from "
        "the Zwift feed. It doesn’t change anything. Pairing: the Garmin activity and the ride from the file must "
        "overlap in time (at least half of the shorter one or 10 minutes).",
        "• MyWhoosh rides: the analysis uses the files already in the folder from Settings. To get older "
        "rides, increase the number of days in Settings and click “Refresh”.",
        "• For each selected ride: 1) a backup of the original from Garmin (a ZIP with the FIT file) to the "
        "backup folder — if that fails, nothing is deleted; 2) each ride file is uploaded as a separate "
        "activity with the name from the list; 3) the old activity is deleted — only once Garmin has "
        "confirmed the new ones.",
        "• Only cycling activities are deleted. A run, gym session or skiing at the same time means "
        "“skipped — other activity” — nothing is touched (“Show skipped” shows them).",
        "• Statuses: to replace (selected by default), to finish (deletion) — the new one is already there, "
        "only deleting the old one remains;, no match in Garmin (upload only, not selected by default), "
        "Replaced. Notes warn you e.g. when the ride file has no heart rate but the watch recorded it, or when the "
        "watch recorded over 30 minutes more than the ride lasted (it may contain another workout) — "
        "the app doesn’t select such rides.",
        "• “Add watch data”: instead of the ride file alone, Garmin Connect gets the ride joined with the watch "
        "recording. Route, elevation, speed, distance, time and laps come from the ride file; heart rate, power, cadence, "
        "stamina, respiration, Body Battery, temperature and HRV come from the watch. Seconds the watch did not record and "
        "short power dropouts are filled in from the ride file, and a clock difference (up to 2 minutes) is corrected "
        "using heart rate or power. A recording that covers several rides, e.g. a warm-up and a race, gives a separate "
        "joined activity for each of them.",
        "• With this option, a ride uploaded earlier without watch data (e.g. automatically in the background) is uploaded "
        "again, now joined; the previous version and the watch recording are deleted once their backups are saved. A ride "
        "without a watch recording is replaced as usual. If the files can’t be joined, the old activities are left "
        "untouched. The app does not split a merged activity (“Merge and process”).",
        "• Rides replaced earlier without watch data can get it too, without undoing the replacement: the watch recording is "
        "in the backup on disk. With the option on, they have the status “watch data available” and are not "
        "selected. A selected ride is uploaded already joined and keeps its name; the current version is deleted once its "
        "backup is saved (together with comments, likes and photos added to it in Garmin). “Undo replacements…” still "
        "restores the watch recording. The backup and the ride file must be on disk.",
        "• A joined activity is signed as the device selected in the app, like any other ride. By default Garmin calculates the "
        "training effect and load after the upload; choosing “from the watch” copies them from the recording, provided "
        "it covers only that one ride. Calories and sweat loss are estimates: the recording is divided between rides by "
        "work and time. Join one ride first and check the result — different watch models store data slightly differently.",
        "• If the watch was recording past midnight and only one of the rides is in the selected period, the app uploads "
        "the other one too — otherwise it would disappear together with the watch recording.",
        "• Every step is recorded in a journal (journal.json). After an interruption (an error, Garmin’s "
        "request limit, closing the app) the next analysis shows the ride as “to finish (deletion)”. "
        "Activities uploaded by Trainers2Connect are not deleted.",
        "• Deleting in Garmin Connect can’t be undone — you can only import the backup. Garmin’s past "
        "metrics (training load, training effect, VO2max) may not be recalculated. Gear, description and "
        "photos of the old activity are not carried over. Replace one ride first and check the result "
        "(double-clicking a row opens the activity).",
        "• There is a pause between rides (8 s by default, adjustable in the window — “Pause between "
        "rides”). “Stop” finishes after the current ride. “Activity backups” opens the backup folder; "
        "you choose its location in Settings.",
        "• “Undo replacements…” reverses the selected replacements: the deleted watch activity returns to "
        "Garmin Connect from the backup and gets "
        "its old name, and only then are the replacement activities deleted. The restored activity is new in Garmin "
        "Connect: the watch data comes back in full, but comments, likes, photos, gear and notes added in "
        "Garmin do not. The analysis does not select undone rides and they are not uploaded automatically. To replace such a "
        "ride again, turn on “Show skipped” and select it.",
    ]),
    ("Workouts folder", [
        "At the top of Settings you choose where the app gets Zwift .fit files: “from a folder” "
        "(saved by Zwift on this computer) or “from the feed” (downloaded from your Zwift account).",
        "From a folder: tick one or both locations. Since April 2026 Zwift saves workouts in "
        "AppData\\Local\\Zwift\\Activities (new location); older ones are in Documents\\Zwift\\Activities "
        "(old location). You can change each location with “Browse…”. A file that is in both folders "
        "appears on the list once.",
        "From the feed: the app downloads .fit files together with their names into a separate folder "
        "(by default Documents\\Trainers2Connect\\Feed Zwifta). Next to it you enter how many recent days "
        "to include (30 by default, 9999 at most). Feed mode requires a Zwift login and helps when "
        "you ride on another device (phone, Apple TV, another computer). A file deleted from this "
        "folder is not downloaded again.",
        "The “Refresh” button in the main window reloads the workouts (and downloads new files or "
        "names from Zwift).",
    ]),
    ("Workout list", [
        "• The checkbox in the first column selects a workout; the checkbox in the header selects or "
        "deselects all. Space toggles the selection of the highlighted rows.",
        "• “Period from … to …” next to “Refresh” sets which days the listed workouts come from (initially "
        "the last 30 days). Pick a day from the calendar or type a date (2026-11-20 or 20.11.2026) and click “Refresh” or press Enter. "
        "The app remembers the period you set; if it ends today, the next day it will extend to the new date. With files "
        "from the feed, older workouts appear only if Settings download enough days. Files added with "
        "“Add file…” are always listed.",
        "• “Select unsent” selects all listed workouts that haven’t been sent yet.",
        "• “Deselect all” clears the selection.",
        "• Double-clicking a name lets you edit it (Enter saves, Esc cancels, an empty name restores "
        "the feed name or the automatic one). This name will be used in Garmin Connect.",
        "• Double-clicking the “sent” status opens the activity in Garmin Connect.",
        "• “Show short / empty” shows files shorter than 2 minutes (e.g. aborted starts) — they are hidden "
        "by default, with their number in brackets.",
        "• “Add file…” adds a single .fit file from outside the folder.",
        "• “Clean up short (n)” in the bottom right corner moves files shorter than 2 minutes from the "
        "workouts folder and the chosen period to the Windows Recycle Bin (after confirmation; you can restore them from the "
        "Recycle Bin). Files that can’t be read and files saved in the last 5 minutes stay where they are.",
        "• The “Log” button in the bottom right corner expands and collapses the log — details of what "
        "the app is doing (loading, uploading, errors).",
        "Columns: name, distance, time, elevation gain, average power, average heart rate, date and status. "
        "Clicking a header sorts the list by that column, a second click reverses the order (in all windows). "
        "A green row means the workout has already been sent. When the list is sorted by date, a thicker line separates the days.",
    ]),
    ("Uploading", [
        "Select workouts and click “Process selected”. When the “Send to Garmin Connect” switch is on, the "
        "files are uploaded; without it they are only saved in the processed files folder (for manual "
        "import on Garmin’s website).",
        "After uploading, the app finds the activity in Garmin Connect, gives it the name from the list and "
        "remembers the link. Before uploading the same workout again it asks for confirmation; a duplicate "
        "detected by Garmin is marked as already sent.",
    ]),
    ("Merging workouts from one day", [
        "“Merge and process” combines the selected workouts from the same day (e.g. a warm-up and a race) "
        "into one — so a single activity goes to Garmin Connect. The button appears next to “Process "
        "selected” only when you select at least two workouts and all of them are from the same day. "
        "Before merging, the app asks for a name (by default the name of the longest ride).",
        "• The merge window shows which Zwift world each ride was in. Untick the ones you don’t want to combine, e.g. to merge "
        "only the rides from Watopia. Next to the list you can see the stats of the merged workout (with TSS if the app "
        "knows your FTP), a sketch of the route and the rides that will lose theirs. The green dot is the start, the red one is the end, and a dashed line joins the rides. Unticked rides stay unchanged and remain selected in the list. If a workout merged from a "
        "different set of these rides is already in Garmin Connect, delete it there first.",
        "• The data from all rides goes onto one timeline; the gap between them is recorded as a pause "
        "(like stop/start on a bike computer). Moving time excludes the gap, total time includes it.",
        "• Distance, moving time, calories and elevation gain are summed; average power, heart rate and "
        "cadence are weighted by moving time; maximums are the highest from both rides. Laps from each ride "
        "are kept.",
        "• The GPS route is kept in rides that started within 350 km of the start of the longest one. Routes from Watopia, Makuri "
        "Islands and Crit City therefore stay together, as do those from London and Paris, London and Yorkshire, and usually "
        "Yorkshire and Scotland. The map may join them with a straight line. Rides from more distant Zwift worlds lose their "
        "route — otherwise the line would run across half the globe. Their power, heart rate, cadence and distance are kept.",
        "• If these workouts are already in Garmin Connect, keep “Delete the individual rides from Garmin Connect” checked — "
        "otherwise they count twice. The app deletes them only once the merged workout is in Garmin, and saves copies in the "
        "“Kopie aktywności” folder first. Rides with watch data and watch recordings stay.",
        "• Garmin Connect passes the merged workout on to Strava if your accounts are linked. The app can’t delete the individual "
        "rides that are already on Strava, so do that there by hand.",
        "• “Copy the name and the individual rides’ descriptions to Strava” — the app immediately reads the descriptions of the merged "
        "rides from Strava (Zwift puts the route name there) and, once the merged workout gets there, adds them with the name. The "
        "first time, Strava asks in the browser for permission to change activities. A workout that already has a description is "
        "not changed. Photos can’t be copied. Delete the individual rides on Strava only after the message that the descriptions are in.",
        "• You can also fill in the descriptions later: merge the same rides again. A workout that is already in Garmin Connect is "
        "not sent a second time.",
        "• The merged file goes to the processed files folder as …_scalone_garmin.fit, and each of the "
        "original workouts gets the status “merged and sent”.",
    ]),
    ("Automatic background uploading", [
        "The “Automatically process new workouts to GC” switch on the right side of the bar above the "
        "list (or Settings → Background) turns on a mode in which the app checks the folder every few "
        "minutes and uploads new workouts to Garmin by itself, with a Windows notification.",
        "• Only workouts saved after the option was turned on are uploaded — send older unsent ones by hand.",
        "• When you are logged in to Zwift, the app waits up to 15 minutes for the name from the feed.",
        "• If an upload fails (e.g. no internet), the app tries again about every 20 minutes, up to 6 times. "
        "After that — or right away if Garmin rejects the file — it shows a notification and leaves the workout for you "
        "to send by hand.",
        "• Closing the window always hides the app to the system tray next to the clock, even with the automatic options "
        "off. Right-click the icon: “Show window”, “Check for new workouts now”, “Quit” (only this closes the app).",
        "• “Start with Windows (straight to the tray)” starts the app directly in the tray — the portable "
        "version (no installation) too. Only one copy starts with Windows: if you have both the installed "
        "and the portable version, Settings show which one starts and let you switch to the one you have "
        "open (“Switch to this copy”). If you move the portable version’s folder, autostart fixes itself "
        "the next time you run it. If you disable the app in Windows (Settings → Apps → Startup), "
        "Settings will tell you.",
        "• After starting with Windows, the app waits about 1.5 minutes before loading workouts and "
        "starting to check (so the system and network have time to start). Opening the window earlier "
        "loads the list right away.",
        "• Keep the portable version on a local drive (or in OneDrive with “Always keep on this device”), "
        "so it starts with Windows without waiting for files to download.",
        "The app runs only as a single copy — starting it again shows the window of the one already running.",
    ]),
    ("Settings", [
        "• Where to get Zwift .fit files: folders, or the feed and the number of days.",
        "• “Folder for processed files and backups”. The app creates subfolders in it: “Przetworzone pliki” "
        "(processed .fit files with the Garmin signature), “Kopie aktywności” (activities deleted from Garmin "
        "Connect during replacement) and “Kopie nazw” (old activity names). After you change the folder, earlier "
        "files stay where they were. If you move the activity backups to the new “Kopie aktywności” subfolder, "
        "undoing replacements will find them.",
        "• “Device signature in the FIT file”: choose a Garmin model from the list (Tacx trainers, Edge "
        "bike computers, watches) or a custom product ID, and a serial number. The default is Tacx NEO 2T "
        "Smart — as in the reference file. You can also change the device right in the main window — the "
        "“Device:” list on the bar above the workout list (the “Other — custom product ID” item opens "
        "Settings).",
        "• “Upload method”: “Import” (recommended) or “Regular upload” (like via the website). If Garmin is connected "
        "to Strava, it may forward the ride, but Strava rejects it as a duplicate when it already has the same ride from Zwift.",
        "• “Threshold power (FTP)”: Zwift and MyWhoosh don’t save your FTP in the ride file, so without it Garmin Connect "
        "has no TSS or IF. The app calculates TSS, IF and normalized power from the ride’s power and adds them to every "
        "ride it uploads — also automatically, when merging and when replacing. It reads the FTP from your profile: from "
        "Zwift for Zwift rides and from MyWhoosh for MyWhoosh rides (if one account isn’t connected, from the other). It "
        "checks it at startup, after “Refresh” and before uploading. You can also enter your own; an empty “Custom” field "
        "turns TSS off. The FTP at the time of upload counts, and rides uploaded earlier don’t change. Rides with watch "
        "data use the same FTP, because the value in the watch can be outdated or too low (its recordings sometimes have "
        "power dropouts). The FTP from the watch is used only when there is no other.",
        "• “Background”: automatic uploading and how often to check, and separately automatic Strava names "
        "(every how many minutes and from how many recent days).",
        "• “Strava names in Garmin Connect”: whether Zwift workouts also get Strava names (“Also rename Zwift workouts "
        "with Strava names”, on by default).",
        "• At the bottom of the window: “Start with Windows (straight to the tray)”, the theme (“Same as "
        "Windows” — following the Windows “app mode” setting, “Dark” or “Light”) and the language (“Same "
        "as Windows”, “Polski” or “English”). A new theme and language need a restart — "
        "after changing them the “Save” button becomes “Save and restart” and the app closes and reopens itself.",
    ]),
    ("Send feedback", [
        "The “Send feedback” button (below “Help”) opens a window where you can describe a bug, an "
        "idea or a comment. “Send” delivers it to the author right away — with the app and Windows "
        "versions and, if you tick the option, the latest log entries. If you want a reply, enter "
        "your e-mail (optional). If sending fails (e.g. no internet), you can try again or copy the "
        "text with “Copy text” and send it later.",
    ]),
    ("Your data", [
        "Everything is stored locally in the %USERPROFILE%\\.trainers2connect folder: settings, upload history, "
        "names, login tokens for Garmin, Zwift, MyWhoosh and Strava (plus the Client ID/Secret of the Strava API "
        "application), old names changed in Garmin Connect (renames.json), the replacement journal "
        "(journal.json) and the error log (app.log). Backups of activities deleted during replacement are "
        "in the “Kopie aktywności” subfolder, and a copy of the old names is in “Kopie nazw” (in the folder chosen in Settings).",
        "Passwords are not stored anywhere. Tokens are not encrypted — anyone with access to your Windows "
        "account could use them. “Log out” deletes the token. After uninstalling the app the folder stays "
        "(reinstalling doesn’t require logging in again); you can delete it by hand.",
    ]),
    ("Limitations", [
        "The connections to Garmin, Zwift and MyWhoosh use unofficial interfaces (the same as their apps "
        "and websites). If a service changes them, logging in or uploading may stop working — you can always import "
        "the processed files by hand (connect.garmin.com/modern/import-data).",
        "If Zwift or MyWhoosh is also connected directly to Garmin Connect, the same workout will appear twice.",
    ]),
]
