@echo off
title TradeBull Paper Bot - Pure Quant
cd /d C:\Users\user\TradeBull\tradebull_bot

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] venv missing. Run: python -m venv .venv
  pause
  exit /b 1
)

call .venv\Scripts\activate.bat

set PYTHONUNBUFFERED=1
set PYTHONIOENCODING=utf-8

REM === PURE MATH QUANT ONLY ===
set AI_MODE=off
set AI_ENRICHMENT=false
set PRECISION_MODE=true
set TARGET_ACCURACY=0.85
set MIN_EDGE=0.02
set MIN_KELLY_FRACTION=0.005
set MAX_OPEN_POSITIONS=8
set SCAN_UNIVERSE_CAP=1500
set SCAN_DEEP_LIMIT=30
set SCAN_MIN_VOLUME=1000
set SCAN_INTERVAL_SECONDS=40
set TRADE_ALLOCATION_MODE=manual
set REQUIRE_BOOK_FILTER=true
set DEMO_INITIAL_BALANCE=1000

echo.
echo ========================================
echo   TradeBull PAPER - Pure Quant Maths
echo ========================================
echo   Dashboard: http://localhost:3000
echo   Phone:     http://192.168.1.144:3000
echo   Mode:      AI_MODE=off  (math only)
echo   Ctrl+C to stop
echo ========================================
echo.

python run_demo.py
echo.
echo Bot exited with code %ERRORLEVEL%
pause
