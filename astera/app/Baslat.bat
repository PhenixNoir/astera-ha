@echo off
chcp 65001 >nul
title Astera Management
cd /d "%~dp0"

rem Zip'in icinden acildiysa diger dosyalar yoktur
if not exist "server.py" goto klasoryok

echo.
echo  Python araniyor. Ilk acilista biraz surebilir...

rem "where python" yetmez: Python kurulu degilken Windows'un Microsoft Store'a
rem yonlendiren sahte bir python komutu vardir. O yuzden gercekten calistirip deneriz.
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if %errorlevel%==0 set "PY=py -3"
if defined PY goto bulundu
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if %errorlevel%==0 set "PY=python"
if defined PY goto bulundu
rem "Add python.exe to PATH" isaretlenmediyse Python'u kurulu oldugu klasorde ara
call :ara "%LocalAppData%\Programs\Python"
call :ara "%ProgramFiles%"
if defined PY goto bulundu
goto pythonyok

:bulundu
rem Astera zaten aciksa ikinci kez baslatma, paneli goster
%PY% -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/api/version', timeout=3)" >nul 2>nul
if %errorlevel%==0 goto acik

rem Tarayici, panel hazir olunca acilir
start "" /b %PY% -c "import time, socket, webbrowser; any((time.sleep(0.5), socket.socket().connect_ex(('127.0.0.1', 8080)) == 0)[1] for i in range(120)) and webbrowser.open('http://localhost:8080')"
%PY% server.py --port 8080
echo.
echo  Astera kapandi. Yukarida bir hata yaziyorsa Kurulum_Kilavuzu dosyasina bakin.
echo.
pause
exit /b 0

:acik
echo.
echo  Astera zaten acik, panel tarayicida aciliyor.
start "" http://localhost:8080
ping -n 4 127.0.0.1 >nul
exit /b 0

:pythonyok
echo.
echo  PYTHON BULUNAMADI
echo.
echo  Astera'nin calismasi icin Python gerekiyor. Bir kez kurmaniz yeterli.
echo.
echo   1. Simdi acilan resimli kilavuzda 2. ve 3. adimi yapin.
echo   2. Kurarken "Add python.exe to PATH" kutusunu isaretleyin.
echo   3. Bu pencereyi kapatip Baslat dosyasina yeniden cift tiklayin.
echo.
echo  Indirme adresi: https://www.python.org/downloads/
echo.
start "" https://www.python.org/downloads/
if exist "Kurulum_Kilavuzu.html" start "" "Kurulum_Kilavuzu.html"
pause
exit /b 1

:klasoryok
echo.
echo  ASTERA DOSYALARI BULUNAMADI
echo.
echo  Baslat, zip dosyasinin icinden acilmis gorunuyor.
echo   1. Zip dosyasina sag tiklayip "Tumunu ayikla" deyin.
echo   2. Cikan Atolye klasorunun icindeki Baslat dosyasina cift tiklayin.
echo.
pause
exit /b 1

:ara
if not exist "%~1\" exit /b 0
pushd "%~1"
for /d %%D in (Python3*) do call :dene "%%~fD\python.exe"
popd
exit /b 0

:dene
if defined PY exit /b 0
if not exist "%~1" exit /b 0
"%~1" -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if %errorlevel%==0 set PY="%~1"
exit /b 0
