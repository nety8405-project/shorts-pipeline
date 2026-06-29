@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"

if not exist .env (
    echo [오류] .env 파일이 없습니다. setup.bat 또는 copy .env.example .env
    pause
    exit /b 1
)

if not exist input mkdir input
if not exist output mkdir output

if "%~1"=="" (
    echo.
    echo  Docker 파이프라인
    echo  ─────────────────────────────────────────
    echo  사용법:
    echo    docker-run.bat video.mp4
    echo    docker-run.bat video.mp4 --mode youtube
    echo.
    echo  영상 파일을 input\ 폴더에 넣은 뒤 파일명만 지정하세요.
    echo.
    pause
    exit /b 0
)

set VIDEO=%~1
shift

docker compose build
docker compose run --rm pipeline main.py /data/input/%VIDEO% --output-dir /data/output %*
