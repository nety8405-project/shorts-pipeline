# 쇼츠 자동 생산 파이프라인

영상 파일 하나를 넣으면 **STT → 하이라이트 추출 → 세로형 쇼츠 편집 → 배포**까지 자동으로 처리합니다.

```
원본 영상 (.mp4)
    │
    ▼
[3A] Whisper STT ──────────► transcript.json / .srt
    │
    ▼
[3B] Claude API ───────────► clips.json (하이라이트 구간)
    │
    ▼
[4]  FFmpeg 편집 ──────────► 9:16 쇼츠 MP4 + 자막
    │
    ▼
[5]  배포 ─────────────────► 로컬 복사 / YouTube 업로드
```

---

## 빠른 시작 (Windows)

```bat
setup.bat          :: 최초 1회: venv + 패키지 + .env 생성
notepad .env       :: ANTHROPIC_API_KEY 입력
run.bat video.mp4  :: 파이프라인 실행
```

---

## 사전 요구사항

| 항목 | 용도 | 설치 |
|------|------|------|
| Python 3.10+ | 실행 환경 | [python.org](https://www.python.org/downloads/) |
| ffmpeg / ffprobe | 오디오 추출·영상 편집 | `winget install Gyan.FFmpeg` |
| Anthropic API Key | 하이라이트 추출 | [console.anthropic.com](https://console.anthropic.com/settings/keys) |
| client_secrets.json | YouTube 업로드 (선택) | [Google Cloud Console](https://console.cloud.google.com/) |

---

## 환경 변수 (.env)

`.env.example`을 복사해 `.env`를 만듭니다.

```bat
copy .env.example .env
```

| 변수 | 필수 | 설명 |
|------|------|------|
| `ANTHROPIC_API_KEY` | ✅ | Claude API 키 |
| `WHISPER_MODEL` | | STT 모델 (`tiny`~`large`, 기본 `base`) |
| `WHISPER_LANGUAGE` | | 언어 코드 (기본 `ko`) |
| `CLAUDE_MODEL` | | Claude 모델 (기본 `claude-opus-4-6`) |
| `N_CLIPS` | | 추출 클립 수 (기본 `3`) |
| `OUTPUT_RESOLUTION` | | 출력 해상도 `480`/`720`/`1080` |
| `OUTPUT_DIR` | | 결과 폴더 (기본 `output`) |

> `.env`와 `client_secrets.json`, `token.json`은 **절대 Git에 커밋하지 마세요.**

---

## 사용법

### 전체 파이프라인

```bat
:: 로컬 저장만
run.bat video.mp4

:: YouTube 업로드 (비공개)
run.bat video.mp4 --mode youtube

:: 로컬 + YouTube 동시
run.bat video.mp4 --mode both --dest D:\shorts --privacy unlisted

:: STT 건너뛰고 편집+배포만
run.bat video.mp4 --skip-stt --transcript output\video_transcript.json --mode youtube
```

### 단계별 실행

```bat
:: 3단계만 (STT + 하이라이트)
python step3_pipeline.py video.mp4

:: 4단계만 (편집)
python step4_edit.py video.mp4 output\video_clips.json

:: 5단계만 (배포)
python step5_deliver.py output\video_clips.json output\video_shorts_01.mp4 --mode youtube
```

### 주요 옵션

```
--whisper-model   tiny | base | small | medium | large
--n-clips         추출할 클립 수 (기본 3)
--resolution      480 | 720 | 1080
--no-subtitle     자막 소각 비활성화
--mode            local | youtube | both
--privacy         private | unlisted | public
--output-dir      작업 폴더 (기본 output)
```

---

## YouTube 업로드 설정

1. [Google Cloud Console](https://console.cloud.google.com/) → 프로젝트 생성
2. **YouTube Data API v3** 활성화
3. **OAuth 2.0 클라이언트 ID** (데스크톱 앱) 생성 → `client_secrets.json` 다운로드
4. 프로젝트 루트에 `client_secrets.json` 배치
5. 최초 실행 시 브라우저 OAuth 인증 → `token.json` 자동 생성

---

## 다른 PC로 옮기기

### 방법 A: Git (권장)

```bat
:: PC-A: 저장소 초기화 & 푸시
git init
git add .
git commit -m "initial commit"
git remote add origin <your-repo-url>
git push -u origin main

:: PC-B: 클론 & 설치
git clone <your-repo-url>
cd <project-folder>
setup.bat
notepad .env          :: API 키 입력 (Git에 없음)
:: YouTube 사용 시 client_secrets.json, token.json 수동 복사
```

### 방법 B: USB / 네트워크 드라이브

아래 파일/폴더를 **함께** 복사합니다.

| 복사 대상 | 설명 |
|-----------|------|
| `*.py`, `requirements.txt` | 소스 코드 |
| `setup.bat`, `run.bat` | 실행 스크립트 |
| `.env` | API 키 (USB는 분실 주의) |
| `client_secrets.json` | YouTube OAuth (선택) |
| `token.json` | YouTube 토큰 (선택, 없으면 재인증) |
| `venv/` | **복사하지 않음** — PC-B에서 `setup.bat` 재실행 |

---

## Docker (팀 / 서버 / 재현성)

동일한 환경을 어디서든 재현하려면 Docker를 사용합니다.

### 준비

```bat
:: .env 파일 준비 (호스트에 보관, 컨테이너에 마운트)
copy .env.example .env
notepad .env
```

### 실행

```bat
:: input\ 폴더에 영상 넣고 실행
docker-run.bat video.mp4
docker-run.bat video.mp4 --mode youtube --privacy unlisted

:: 또는 docker compose 직접 사용
docker compose build
docker compose run --rm pipeline main.py /data/input/video.mp4 --output-dir /data/output
```

YouTube 업로드 시 `client_secrets.json`과 `token.json`을 프로젝트 루트에 두고,  
추가 마운트로 전달합니다.

```bat
docker compose run --rm ^
  -v "%cd%\client_secrets.json:/app/client_secrets.json:ro" ^
  -v "%cd%\token.json:/app/token.json" ^
  pipeline main.py /data/input/video.mp4 --mode youtube --output-dir /data/output
```

### 폴더 구조

```
project/
├── input/          ← 원본 영상 넣기
├── output/         ← 결과물 (자동 생성)
├── .env            ← API 키
├── client_secrets.json  ← YouTube (선택)
└── token.json      ← YouTube 토큰 (선택)
```

> Whisper 모델은 컨테이너 **첫 실행 시** 자동 다운로드됩니다 (수백 MB~수 GB).  
> GPU가 있으면 `docker-compose.yml`의 GPU 설정 주석을 해제하세요.

---

## 출력 파일

`output/` 폴더에 생성됩니다.

| 파일 | 설명 |
|------|------|
| `{name}_transcript.json` | STT 결과 (타임스탬프 포함) |
| `{name}_transcript.srt` | 자막 파일 |
| `{name}_clips.json` | 하이라이트 구간 목록 |
| `{name}_shorts_01_*.mp4` | 편집된 쇼츠 |
| `{name}_report.json` | 배포 결과 리포트 |

---

## 문제 해결

| 증상 | 해결 |
|------|------|
| `ffmpeg 오류` | `ffmpeg -version` 확인, PATH 등록 |
| `ANTHROPIC_API_KEY` 오류 | `.env` 파일 키 확인, `run.bat`으로 실행 |
| Whisper 느림 | `--whisper-model tiny` 또는 `base` 사용 |
| YouTube 인증 실패 | `client_secrets.json` 위치 확인, `token.json` 삭제 후 재인증 |
| 한글 자막 깨짐 | ffmpeg subtitles 필터 — Windows 경로 이스케이프는 코드에서 처리됨 |

---

## 파일 구성

```
main.py              전체 파이프라인 (3~5단계)
step3_stt.py         Whisper STT
step3_highlight.py   Claude 하이라이트 추출
step3_pipeline.py    3단계만 실행
step4_edit.py        쇼츠 편집 (9:16 + 자막)
step5_deliver.py     로컬 복사 / YouTube 업로드
requirements.txt     Python 의존성
setup.bat            Windows 최초 설치
run.bat              Windows 실행 래퍼
docker-run.bat       Docker 실행 래퍼
.env.example         환경 변수 템플릿
Dockerfile           Docker 이미지
docker-compose.yml   Docker 실행 설정
input/               Docker용 원본 영상 폴더
```
