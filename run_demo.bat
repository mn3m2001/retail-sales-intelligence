@echo off
cd /d "%~dp0"
echo Starting Retail Demand ^& Sales Intelligence App...
python -m streamlit run app.py --server.port 8501
pause
