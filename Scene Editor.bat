@echo off
title Chrono Cross (PSX - NA) - Scene Editor
cd /d "%~dp0"
rem Starts the scene editor and opens it in your browser. Close this window to stop it.
rem First run: pick your original Disc 1 .bin when asked (it is remembered).
py -m csr.editor %*
if errorlevel 1 pause
