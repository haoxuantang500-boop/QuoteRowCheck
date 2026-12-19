@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" scripts\launch.py %*
) else (
  where uv >nul 2>nul
  if not errorlevel 1 (
    uv run --no-project --python 3.12 scripts\launch.py %*
  ) else (
    where py >nul 2>nul
    if not errorlevel 1 (
      py -3 scripts\launch.py %*
    ) else (
      python scripts\launch.py %*
    )
  )
)
if errorlevel 1 pause
endlocal
