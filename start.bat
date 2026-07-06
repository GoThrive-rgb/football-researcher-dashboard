@echo off
echo =============================================
echo   Football Research Dashboard
echo =============================================

REM Install dependencies if needed
pip install -r requirements.txt --quiet

REM Copy .env.example to .env if .env does not exist
if not exist .env (
    copy .env.example .env
    echo Created .env file. Add your API keys there and restart.
    pause
    exit /b
)

echo Starting server...
echo Open http://localhost:5000 in your browser
echo.
python app.py
pause
