# Buduje Trainers2Connect.exe (PyInstaller) i instalator (Inno Setup 6).
# Wynik: dist\Trainers2Connect-Setup-<wersja>.exe oraz wydanie w ..\Wersje produkcyjne:
#        Trainers2Connect (instalator + pomoc + ZIP wersji przenośnej) i Trainers2Connect-portable (bez instalacji)
# Wymaga: python -m pip install --user -r requirements.txt pyinstaller
#         Inno Setup 6 (winget install JRSoftware.InnoSetup)
# (bez $ErrorActionPreference = "Stop": PyInstaller pisze zwykłe komunikaty na stderr; błędy łapie $LASTEXITCODE)
$root = Split-Path $PSScriptRoot -Parent
$work = Join-Path $env:TEMP "trainers2connect-build"      # poza OneDrive — bez synchronizacji plików tymczasowych
$version = (Select-String -Path (Join-Path $root "app.py") -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value

Write-Host "Pomoc.txt..."
python (Join-Path $PSScriptRoot "make_help_txt.py")
if ($LASTEXITCODE -ne 0) { throw "Nie udało się zapisać Pomoc.txt" }

# numer wersji w opisie pliku .exe (Właściwości → Szczegóły) — zawsze ten sam co w app.py
$vi = Join-Path $PSScriptRoot "version_info.txt"
$v4 = (($version.Split(".") + @("0", "0", "0", "0"))[0..3]) -join ", "
$text = [IO.File]::ReadAllText($vi, [Text.Encoding]::UTF8)
$text = $text -replace 'filevers=\([^)]*\)', "filevers=($v4)" -replace 'prodvers=\([^)]*\)', "prodvers=($v4)"
$text = $text -replace "'(FileVersion|ProductVersion)', '[^']*'", "'`$1', '$version'"
[IO.File]::WriteAllText($vi, $text, [Text.UTF8Encoding]::new($false))

Write-Host "Wersja $version — PyInstaller..."
python -m PyInstaller --noconfirm --clean --distpath "$work\dist" --workpath "$work\build" (Join-Path $PSScriptRoot "Trainers2Connect.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller zakończył się błędem" }

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Nie znaleziono Inno Setup 6 (ISCC.exe)" }

Write-Host "Inno Setup..."
& $iscc "/DAppVersion=$version" "/DSourceDir=$work\dist\Trainers2Connect" (Join-Path $PSScriptRoot "installer.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup zakończył się błędem" }
Copy-Item (Join-Path $root "Pomoc.txt"), (Join-Path $root "Help.txt") (Join-Path $root "dist") -Force   # pomoc obok instalatora
$setup = Join-Path $root "dist\Trainers2Connect-Setup-$version.exe"

# Wydanie: ..\Wersje produkcyjne\Trainers2Connect (instalator) i ...\Trainers2Connect-portable (bez instalacji)
$release = Join-Path (Split-Path $root -Parent) "Wersje produkcyjne"
$inst = Join-Path $release "Trainers2Connect"
$mobile = Join-Path $release "Trainers2Connect-portable"
if ($inst -eq $root -or $mobile -eq $root) { throw "Folder wydania nie może być folderem projektu: $root" }
New-Item -ItemType Directory -Force $inst, $mobile | Out-Null
Get-ChildItem $inst -Filter "Trainers2Connect-Setup-*.exe" | Remove-Item -Force    # tylko starsze instalatory
Copy-Item $setup, (Join-Path $root "Pomoc.txt"), (Join-Path $root "Help.txt") $inst -Force
# wersja przenośna: program z PyInstallera + pomoc; podmieniamy tylko własne pliki
Remove-Item (Join-Path $mobile "_internal"), (Join-Path $mobile "Trainers2Connect.exe") -Recurse -Force -ErrorAction SilentlyContinue
Copy-Item "$work\dist\Trainers2Connect\*" $mobile -Recurse -Force
Copy-Item (Join-Path $root "Pomoc.txt"), (Join-Path $root "Help.txt") $mobile -Force
# ZIP wersji przenośnej obok instalatora (gotowe pliki do GitHub Releases)
Get-ChildItem $inst -Filter "Trainers2Connect-*-portable.zip" | Remove-Item -Force
$zip = Join-Path $inst "Trainers2Connect-$version-portable.zip"
# plik po pliku z „/” w nazwach: Compress-Archive i ZipFile w PowerShell 5.1 zapisują „\”, co psuje rozpakowanie poza Eksploratorem
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$base = Split-Path $mobile -Leaf
$archive = [IO.Compression.ZipFile]::Open($zip, [IO.Compression.ZipArchiveMode]::Create)
try {
    Get-ChildItem $mobile -Recurse -File | ForEach-Object {
        $name = "$base/" + $_.FullName.Substring($mobile.Length + 1).Replace("\", "/")
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $_.FullName, $name, [IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $archive.Dispose() }
Write-Host "Instalator: $inst"
Write-Host "ZIP (portable): $zip"
Write-Host "Bez instalacji: $mobile"
Get-Item $setup
