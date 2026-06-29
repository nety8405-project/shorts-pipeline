@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"

echo.
echo  쇼츠 파이프라인 — 최초 설치
echo  ════════════════════════════════════════
echo.

:: ── Python 확인 ──
where python >nul 2>&1
if errorlevel 1 (
    echo [오류] Python 3.10+ 가 필요합니다.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  Python 버전: %PYVER%

:: ── 가상환경 생성 ──
if not exist venv (
    echo.
    echo  [1/4] 가상환경 생성 중...
    python -m venv venv
) else (
    echo  [1/4] 가상환경 이미 존재 — 건너뜀
)

:: ── 가상환경 활성화 ──
call venv\Scripts\activate.bat

:: ── 패키지 설치 ──
echo  [2/4] Python 패키지 설치 중...
python -m pip install --upgrade pip
pip install -r requirements.txt

:: ── .env 생성 ──
if not exist .env (
    echo  [3/4] .env 파일 생성 중...
    copy /Y .env.example .env >nul
    echo        .env 파일을 열어 ANTHROPIC_API_KEY 를 입력하세요.
) else (
    echo  [3/4] .env 이미 존재 — 건너뜀
)

:: ── output 폴더 ──
if not exist output mkdir output
echo  [4/4] output 폴더 준비 완료

:: ── ffmpeg 확인 ──
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo.
    echo  [경고] ffmpeg 미설치
    echo         winget install Gyan.FFmpeg
    echo         또는 https://ffmpeg.org/download.html
) else (
    echo.
    echo  ffmpeg: OK
)

echo.
echo  ════════════════════════════════════════
echo  설치 완료!
echo.
echo  다음 단계:
echo    1. .env 파일에 ANTHROPIC_API_KEY 입력
echo    2. ^(YouTube 업로드 시^) client_secrets.json 배치
echo    3. run.bat video.mp4 실행
echo.
pause
