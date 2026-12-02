@echo off
rem Tournage des demos OpenBridge Industrial HUD sur de vraies lunettes ENGO (lien via le telephone / Companion).
chcp 65001 >nul
cd /d "%~dp0"
if not defined OPENBRIDGE_HOME if exist "%~dp0..\OpenBridge\src\glasses\industrial.py" set "OPENBRIDGE_HOME=%~dp0..\OpenBridge"
title Tournage OpenBridge x ENGO
:menu
cls
echo.
echo   TOURNAGE OpenBridge x ENGO  (lunettes reliees par le telephone, Companion OpenBridge)
echo   ---------------------------------------------------------------------------------
echo   Avant : lunettes chargees et allumees, appli ENGO FERMEE, Companion ouvert sur le
echo   telephone (PC appaire, meme Wi-Fi), piece un peu sombre, luminosite des lunettes au max.
echo.
echo     0  Test de connexion (20 s : le menu OpenBridge doit s'afficher dans les lunettes)
echo     1  Demo 1 : alarme machine, acquittee d'un tap
echo     2  Demo 2 : chariot en approche
echo     3  Demo 3 : consignation pas a pas
echo     4  Demo 4 : un connecteur pour tout le site
echo     T  Les 4 a la suite (pause entre chaque pour couper / relancer l'enregistrement)
echo     Q  Quitter
echo.
set "C="
set /p C=  Ton choix : 
if /i "%C%"=="Q" goto :eof
if "%C%"=="0" goto test
set "S="
if "%C%"=="1" set S=alarm
if "%C%"=="2" set S=proximity
if "%C%"=="3" set S=procedure
if "%C%"=="4" set S=connector
if /i "%C%"=="T" set S=all
if not defined S goto menu
python demo.py film %S% --link phone --mirror --lang fr
echo.
pause
goto menu
:test
pushd "%OPENBRIDGE_HOME%"
python -m src.cli glasses run --link phone --providers android --site --seconds 20
popd
echo.
echo   Le menu s'est affiche dans les lunettes ? Si oui, tout est pret. Sinon : appli ENGO fermee ?
echo   Companion ouvert et appaire ? Telephone sur le meme Wi-Fi que le PC ?
pause
goto menu
