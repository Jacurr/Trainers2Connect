; Instalator Trainers2Connect (Inno Setup 6). Budowanie: packaging\build.ps1
; Instalacja dla bieżącego użytkownika — bez uprawnień administratora.

#define AppName "Trainers2Connect"
#define AppTitle "Trainers2Connect"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\build\dist\Trainers2Connect"
#endif

[Setup]
AppId={{6F0B8E52-3C1A-4E8B-9C0F-2A7D5E1B9D41}
AppName={#AppName}
AppVerName={#AppTitle} {#AppVersion}
AppVersion={#AppVersion}
AppPublisher=Trainers2Connect
; przy aktualizacji proponowany jest folder poprzedniej instalacji (DefaultDir)
DefaultDirName={code:DefaultDir}
UsePreviousAppDir=no
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Trainers2Connect-Setup-{#AppVersion}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\Trainers2Connect.exe
UninstallDisplayName={#AppTitle}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; działająca aplikacja (też w zasobniku) trzyma ten muteks (background.APP_ID) — instalator poprosi o jej zamknięcie
AppMutex={#AppName}_instance
CloseApplications=no
; język instalatora według Windows; okno wyboru tylko wtedy, gdy Windows nie jest ani po polsku, ani po angielsku
ShowLanguageDialog=auto

[Languages]
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
polish.DesktopIcon=Utwórz skrót na pulpicie
polish.Shortcuts=Skróty:
english.DesktopIcon=Create a desktop shortcut
english.Shortcuts=Shortcuts:

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; GroupDescription: "{cm:Shortcuts}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; obie pomoce trafiają do folderu programu; na końcu instalacji proponowana jest ta w języku instalatora
Source: "..\Pomoc.txt"; DestDir: "{app}"; Flags: ignoreversion isreadme; Languages: polish
Source: "..\Pomoc.txt"; DestDir: "{app}"; Flags: ignoreversion; Languages: english
Source: "..\Help.txt"; DestDir: "{app}"; Flags: ignoreversion isreadme; Languages: english
Source: "..\Help.txt"; DestDir: "{app}"; Flags: ignoreversion; Languages: polish

[Icons]
Name: "{autoprograms}\{#AppTitle}"; Filename: "{app}\Trainers2Connect.exe"; AppUserModelID: "{#AppName}"
Name: "{autodesktop}\{#AppTitle}"; Filename: "{app}\Trainers2Connect.exe"; AppUserModelID: "{#AppName}"; Tasks: desktopicon

[Registry]
; autostart włącza się w Ustawieniach aplikacji; przy odinstalowaniu usuwamy go
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "{#AppName}"; ValueType: none; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\Trainers2Connect.exe"; Description: "{cm:LaunchProgram,{#AppTitle}}"; Flags: nowait postinstall skipifsilent

; Ustawienia, logowania i historia w %USERPROFILE%\.trainers2connect zostają po odinstalowaniu
; (ponowna instalacja nie wymaga logowania).

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';

function PreviousDir: String;
var
  Key: String;
begin
  Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\' + ExpandConstant('{#emit SetupSetting("AppId")}') + '_is1';
  if not RegQueryStringValue(HKEY_CURRENT_USER, Key, 'Inno Setup: App Path', Result) then
    Result := '';
  Result := RemoveBackslashUnlessRoot(Result);
end;

function DefaultDir(Param: String): String;
begin
  Result := PreviousDir;
  if Result = '' then
    Result := ExpandConstant('{localappdata}\Programs\{#AppName}');
end;

// Poprzednia instalacja w innym folderze: usuwa ją jej własny deinstalator (tylko swoje pliki i skróty). Kasuje on też
// wpis autostartu, więc zapamiętujemy go i przywracamy — wskazujący poprzednią instalację od razu z nowym folderem.
procedure RemovePreviousInstall;
var
  Old, Uninstaller, Cmd: String;
  Code, I: Integer;
  HadAutostart: Boolean;
begin
  Old := PreviousDir;
  Uninstaller := Old + '\unins000.exe';
  if (Old = '') or (CompareText(Old, RemoveBackslashUnlessRoot(ExpandConstant('{app}'))) = 0)
    or not FileExists(Uninstaller) then
    exit;
  HadAutostart := RegQueryStringValue(HKEY_CURRENT_USER, RunKey, '{#AppName}', Cmd);
  if not Exec(Uninstaller, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE, ewWaitUntilTerminated, Code) then
    exit;
  // deinstalator kończy pracę w drugim procesie — czekamy, aż usunie sam siebie
  I := 0;
  while FileExists(Uninstaller) and (I < 150) do
  begin
    Sleep(200);
    I := I + 1;
  end;
  if HadAutostart then
  begin
    // wpis wskazujący inną kopię (np. wersję przenośną) wraca bez zmian
    StringChangeEx(Cmd, Old + '\{#AppName}.exe', ExpandConstant('{app}\{#AppName}.exe'), True);
    RegWriteStringValue(HKEY_CURRENT_USER, RunKey, '{#AppName}', Cmd);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    RemovePreviousInstall;
end;
