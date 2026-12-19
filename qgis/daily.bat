@echo off
rem The daily fire bulletin of Chapters 14 and 15: what Windows Task Scheduler runs.
rem Change the four lines below to your own folders. Any argument is passed on, for example --day 2019-09-14.

rem the folder that holds python-qgis.bat and qgis_process-qgis.bat (the bin folder of an OSGeo4W install)
set "OSGEO4W_BIN=C:\Users\benny\AppData\Local\Programs\OSGeo4W\bin"
set "QGIS_PROCESS=%OSGEO4W_BIN%\qgis_process-qgis.bat"
rem where the chain writes: today, season, firms, bulletins, logs; bulletin.qgz of Chapter 15 goes here too
set "FIRE_DAILY=%USERPROFILE%\Documents\kalteng\daily"
rem the folder of kalteng.gpkg (Chapter 1), for a day of the 2019 season
set "FIRE_WORK=%USERPROFILE%\Documents\kalteng\data"
rem the sample-data folder of the tutorial: boundaries and peat
set "FIRE_DATA=%~dp0..\sample-data"

rem Task Scheduler starts a task in C:\Windows\System32: work from the folder of this file instead.
cd /d "%~dp0"
if not exist "%FIRE_DAILY%\logs" mkdir "%FIRE_DAILY%\logs"

rem One line per run in runs.txt; the chain writes its own log per day in the same folder.
echo %DATE% %TIME% start %* >> "%FIRE_DAILY%\logs\runs.txt"
call "%OSGEO4W_BIN%\python-qgis.bat" daily.py %*
set CODE=%ERRORLEVEL%
echo %DATE% %TIME% exit code %CODE% >> "%FIRE_DAILY%\logs\runs.txt"
exit /b %CODE%
