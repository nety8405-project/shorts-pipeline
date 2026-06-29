@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

cd /d "%~dp0"

:: ── .env 로드 ──
if exist .env (
    for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do (
        if not "%%a"=="" (
            set "%%a=%%b"
        )
    )
) else (
    echo [경고] .env 파일이 없습니다.
    echo        .env.example 을 복사해 .env 를 만들고 API 키를 입력하세요.
    echo.
)

:: ── Python 확인 ──
where python >nul 2>&1
if errorlevel 1 (
    echo [오류] Python 이 설치되어 있지 않습니다.
    echo        https://www.python.org/downloads/ 에서 Python 3.10+ 를 설치하세요.
    pause
    exit /b 1
)

:: ── ffmpeg 확인 ──
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo [경고] ffmpeg 가 PATH 에 없습니다. 영상 편집 단계에서 실패할 수 있습니다.
    echo        https://ffmpeg.org/download.html 에서 설치 후 PATH 에 추가하세요.
    echo.
)

:: ── 인자 없으면 사용법 표시 ──
if "%~1"=="" (
    echo.
    echo  쇼츠 자동 생산 파이프라인
    echo  ─────────────────────────────────────────
    echo  사용법:
    echo    run.bat video.mp4
    echo    run.bat video.mp4 --mode youtube
    echo    run.bat video.mp4 --mode both --dest D:\shorts
    echo    run.bat video.mp4 --skip-stt --transcript output\video_transcript.json
    echo.
    echo  옵션 전체 보기: python main.py --help
    echo.
    pause
    exit /b 0
)

:: ── 파이프라인 실행 ──
python main.py %*
set EXIT_CODE=%ERRORLEVEL%

if %EXIT_CODE% neq 0 (
    echo.
    echo [오류] 파이프라인 실행 실패 ^(exit code: %EXIT_CODE%^)
    pause
)

exit /b %EXIT_CODE%
