@echo off
setlocal
cd /d "%~dp0"

set /p "POEM_TITLE=Enter poem title (e.g. Autumn Rain): "
if "%POEM_TITLE%"=="" exit /b 0

for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "$s = '%POEM_TITLE%'.Trim().ToLower() -replace '[^a-z0-9]+','-'; $s.Trim('-')"`) do set "SLUG=%%I"
if "%SLUG%"=="" (
    echo Invalid title.
    pause
    exit /b 1
)

set "TARGET=poetry\inbox\%SLUG%.txt"
if not exist "%TARGET%" (
    powershell -NoProfile -Command "$t = Get-Content -Raw -Encoding UTF8 'poetry\inbox\_poem-template.txt'; $t = $t -replace '^Poem Title Here', '%POEM_TITLE%'; [System.IO.File]::WriteAllText('%CD%\%TARGET%', $t, [System.Text.UTF8Encoding]::new($false))"
)

if exist "C:\Program Files\Notepad++\notepad++.exe" (
    start "" "C:\Program Files\Notepad++\notepad++.exe" "%CD%\%TARGET%"
) else if exist "C:\Program Files (x86)\Notepad++\notepad++.exe" (
    start "" "C:\Program Files (x86)\Notepad++\notepad++.exe" "%CD%\%TARGET%"
) else (
    start "" notepad.exe "%CD%\%TARGET%"
)
