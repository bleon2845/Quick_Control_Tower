@echo off

cd /d "C:\Users\Quick\OneDrive - BlueJay Trucking\Escritorio\Quick_Control_Tower"

call venv\Scripts\activate

python -m services.etl.sync_bigin_activities

python -m services.etl.sync_bigin_deals

pause