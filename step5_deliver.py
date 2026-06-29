"""
5단계 — 쇼츠 출력 & 배포
clips.json + 편집된 MP4 → 로컬 복사 or YouTube 업로드
"""

import json
import shutil
import argparse
from pathlib import Path
from datetime import datetime


# ── 로컬 복사 ──────────────────────────────────────────────

def deliver_local(mp4_paths: list[str], dest_dir: str) -> list[str]:
    """지정 경로에 파일 복사"""
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)

    copied = []
    for src in mp4_paths:
        src = Path(src)
        dst = dest / src.name
        shutil.copy2(src, dst)
        print(f"  [LOCAL] 복사 완료: {dst}")
        copied.append(str(dst))
    return copied


# ── YouTube 업로드 ──────────────────────────────────────────

def get_youtube_service():
    """
    YouTube Data API v3 인증
    최초 실행 시 브라우저에서 OAuth 인증 → token.json 저장
    이후 실행은 token.json으로 자동 로그인
    """
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
    TOKEN_PATH = Path("token.json")
    CREDS_PATH = Path("client_secrets.json")  # Google Cloud Console에서 다운로드

    if not CREDS_PATH.exists():
        raise FileNotFoundError(
            "client_secrets.json 파일이 없습니다.\n"
            "Google Cloud Console → API & Services → OAuth 2.0 Client IDs에서 다운로드 후\n"
            "이 스크립트와 같은 폴더에 저장하세요."
        )

    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_PATH), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_PATH.write_text(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def upload_to_youtube(
    youtube,
    mp4_path: str,
    clip: dict,
    privacy: str = "private",
) -> str:
    """
    단일 MP4를 YouTube에 업로드
    Returns: YouTube video ID
    """
    from googleapiclient.http import MediaFileUpload

    mp4_path = Path(mp4_path)
    title = clip.get("title", mp4_path.stem)[:100]  # YouTube 제목 최대 100자
    description = (
        f"{clip.get('reason', '')}\n\n"
        f"원본 구간: {clip.get('start', 0):.1f}s ~ {clip.get('end', 0):.1f}s\n"
        f"생성일: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": ["shorts", "자동생성"],
            "categoryId": "22",  # People & Blogs
        },
        "status": {
            "privacyStatus": privacy,  # private / unlisted / public
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        str(mp4_path),
        mimetype="video/mp4",
        resumable=True,  # 대용량 파일 대응
        chunksize=5 * 1024 * 1024,  # 5MB 청크
    )

    print(f"  [YOUTUBE] 업로드 중: {mp4_path.name}")
    request = youtube.videos().insert(
        part=",".join(body.keys()),
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"    업로드 진행: {pct}%", end="\r")

    video_id = response["id"]
    print(f"  [YOUTUBE] 완료: https://youtu.be/{video_id}  (공개설정: {privacy})")
    return video_id


def deliver_youtube(
    mp4_paths: list[str],
    clips: list[dict],
    privacy: str = "private",
) -> list[dict]:
    """
    여러 클립을 YouTube에 순서대로 업로드
    Returns: [{path, video_id, url}] 리스트
    """
    youtube = get_youtube_service()
    results = []

    for mp4_path, clip in zip(mp4_paths, clips):
        video_id = upload_to_youtube(youtube, mp4_path, clip, privacy=privacy)
        results.append({
            "path": mp4_path,
            "video_id": video_id,
            "url": f"https://youtu.be/{video_id}",
            "title": clip.get("title", ""),
        })

    return results


# ── 결과 리포트 저장 ───────────────────────────────────────

def save_report(
    clips: list[dict],
    output_paths: list[str],
    youtube_results: list[dict] | None,
    report_path: str,
) -> None:
    """배포 결과를 JSON 리포트로 저장"""
    report = {
        "generated_at": datetime.now().isoformat(),
        "total_clips": len(output_paths),
        "clips": [],
    }

    yt_map = {r["path"]: r for r in (youtube_results or [])}

    for clip, path in zip(clips, output_paths):
        entry = {
            "title": clip.get("title", ""),
            "start": clip.get("start"),
            "end": clip.get("end"),
            "reason": clip.get("reason", ""),
            "file": path,
        }
        if path in yt_map:
            entry["youtube_url"] = yt_map[path]["url"]
            entry["youtube_id"] = yt_map[path]["video_id"]
        report["clips"].append(entry)

    Path(report_path).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n[REPORT] 리포트 저장: {report_path}")


# ── 메인 ──────────────────────────────────────────────────

def run_deliver(
    clips_json_path: str,
    mp4_paths: list[str],
    output_dir: str = "output",
    mode: str = "local",          # "local" | "youtube" | "both"
    dest_dir: str = None,         # 로컬 복사 대상 경로
    youtube_privacy: str = "private",
) -> None:
    clips_json_path = Path(clips_json_path)
    output_dir = Path(output_dir)

    data = json.loads(clips_json_path.read_text(encoding="utf-8"))
    clips = data["clips"]

    print("=" * 50)
    print("5단계 — 쇼츠 출력 & 배포")
    print(f"  모드: {mode} / 클립 수: {len(mp4_paths)}")
    print("=" * 50)

    youtube_results = None

    # 로컬 복사
    if mode in ("local", "both"):
        target = dest_dir or str(output_dir / "delivered")
        print(f"\n[LOCAL] 복사 대상 경로: {target}")
        deliver_local(mp4_paths, target)

    # YouTube 업로드
    if mode in ("youtube", "both"):
        print(f"\n[YOUTUBE] 업로드 시작 (공개설정: {youtube_privacy})")
        youtube_results = deliver_youtube(mp4_paths, clips, privacy=youtube_privacy)

    # 리포트 저장
    stem = clips_json_path.stem.replace("_clips", "")
    report_path = str(output_dir / f"{stem}_report.json")
    save_report(clips, mp4_paths, youtube_results, report_path)

    print("\n완료!")
    if youtube_results:
        print("업로드된 영상:")
        for r in youtube_results:
            print(f"  - {r['title']}: {r['url']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="5단계 — 쇼츠 배포")
    parser.add_argument("clips_json", help="clips.json 경로")
    parser.add_argument("mp4_files", nargs="+", help="편집된 MP4 파일 경로들")
    parser.add_argument(
        "--mode",
        default="local",
        choices=["local", "youtube", "both"],
        help="배포 방식 (기본: local)",
    )
    parser.add_argument("--dest-dir", help="로컬 복사 대상 경로")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument(
        "--privacy",
        default="private",
        choices=["private", "unlisted", "public"],
        help="YouTube 공개 설정 (기본: private)",
    )
    args = parser.parse_args()

    run_deliver(
        clips_json_path=args.clips_json,
        mp4_paths=args.mp4_files,
        output_dir=args.output_dir,
        mode=args.mode,
        dest_dir=args.dest_dir,
        youtube_privacy=args.privacy,
    )
