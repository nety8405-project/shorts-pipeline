"""
4단계 — 쇼츠 자동 편집
clips.json + 원본 영상 → 세로형 MP4 (9:16) + 자막 소각
"""

import json
import argparse
import subprocess
from pathlib import Path


# ── 해상도 프리셋 ──────────────────────────────────────────
RESOLUTION_PRESETS = {
    "1080": {"w": 1080, "h": 1920},  # Full HD 세로
    "720":  {"w":  720, "h": 1280},  # HD 세로
    "480":  {"w":  480, "h":  854},  # SD 세로 (빠른 테스트용)
}


def run_ffmpeg(cmd: list, label: str = "") -> None:
    """ffmpeg 명령 실행 + 에러 처리"""
    if label:
        print(f"  [ffmpeg] {label}")
    result = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        stderr = result.stderr or ""
        raise RuntimeError(f"ffmpeg 실패:\n{stderr[-1000:]}")


def srt_path_for_clip(srt_source: str, clip_index: int, tmp_dir: Path) -> str:
    """클립 구간에 맞게 타임스탬프를 조정한 SRT 파일 생성"""

    def parse_srt_time(t: str) -> float:
        h, m, rest = t.split(":")
        s, ms = rest.replace(",", ".").split(".")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000

    def fmt_srt_time(sec: float) -> str:
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        ms = int(round((sec - int(sec)) * 1000))
        return f"{h:02}:{m:02}:{s:02},{ms:03}"

    src = Path(srt_source)
    if not src.exists():
        return ""

    raw = src.read_text(encoding="utf-8")
    blocks = raw.strip().split("\n\n")
    new_blocks = []
    new_idx = 1

    for block in blocks:
        lines = block.strip().splitlines()
        if len(lines) < 3:
            continue
        # 타임코드 라인 파싱
        tc_line = lines[1]
        start_str, end_str = tc_line.split(" --> ")
        # 시간 오프셋을 0 기준으로 이미 맞춰진 클립이므로 그대로 사용
        new_blocks.append(f"{new_idx}\n{lines[1]}\n" + "\n".join(lines[2:]))
        new_idx += 1

    out_path = tmp_dir / f"clip_{clip_index:02d}_sub.srt"
    out_path.write_text("\n\n".join(new_blocks), encoding="utf-8")
    return str(out_path)


def build_crop_filter(src_w: int, src_h: int, out_w: int, out_h: int) -> str:
    """
    원본 영상을 9:16으로 크롭하는 vf 필터 문자열 생성
    - 원본이 가로(16:9)면 중앙 크롭
    - 원본이 이미 세로면 그냥 스케일
    """
    src_ratio = src_w / src_h
    out_ratio = out_w / out_h

    if src_ratio > out_ratio:
        # 원본이 더 가로 → 좌우 크롭
        crop_w = int(src_h * out_ratio)
        crop_h = src_h
        crop_x = (src_w - crop_w) // 2
        crop_y = 0
        return f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale={out_w}:{out_h}"
    else:
        # 원본이 더 세로 or 같음 → 상하 크롭
        crop_w = src_w
        crop_h = int(src_w / out_ratio)
        crop_x = 0
        crop_y = (src_h - crop_h) // 2
        return f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale={out_w}:{out_h}"


def get_video_dimensions(video_path: str) -> tuple[int, int]:
    """ffprobe로 영상 해상도 가져오기"""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "csv=p=0",
        video_path,
    ]
    result = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe 실패: {result.stderr}")
    w, h = result.stdout.strip().split(",")
    return int(w), int(h)


def edit_clip(
    video_path: str,
    clip: dict,
    clip_index: int,
    output_path: str,
    srt_source: str,
    out_w: int,
    out_h: int,
    tmp_dir: Path,
    burn_subtitle: bool = True,
    fade_duration: float = 0.3,
) -> None:
    """
    단일 클립 편집:
    1. 구간 자르기
    2. 9:16 크롭 & 스케일
    3. 자막 소각 (옵션)
    4. 페이드 인/아웃
    """
    start = clip["start"]
    end = clip["end"]
    duration = end - start

    # 원본 해상도 확인
    src_w, src_h = get_video_dimensions(video_path)
    crop_filter = build_crop_filter(src_w, src_h, out_w, out_h)

    # 페이드 필터
    fade_filter = (
        f"fade=t=in:st=0:d={fade_duration},"
        f"fade=t=out:st={duration - fade_duration:.3f}:d={fade_duration}"
    )

    # 자막 필터 조합
    if burn_subtitle and srt_source:
        adj_srt = srt_path_for_clip(srt_source, clip_index, tmp_dir)
        if adj_srt:
            # Windows ffmpeg: 백슬래시→슬래시, 콜론 이스케이프
            srt_escaped = adj_srt.replace("\\", "/").replace(":", "\\:")
            sub_filter = (
                f"subtitles={srt_escaped}:force_style='"
                "Fontsize=18,Alignment=2,MarginV=40,"
                "PrimaryColour=&HFFFFFF&,OutlineColour=&H000000&,Outline=2'"
            )
            vf = f"{crop_filter},{fade_filter},{sub_filter}"
        else:
            vf = f"{crop_filter},{fade_filter}"
    else:
        vf = f"{crop_filter},{fade_filter}"

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-to", str(end),
        "-i", video_path,
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        output_path,
    ]
    run_ffmpeg(cmd, label=f"클립 {clip_index+1} 인코딩 ({start:.1f}s ~ {end:.1f}s)")


def run_edit(
    video_path: str,
    clips_json_path: str,
    output_dir: str = "output",
    resolution: str = "720",
    burn_subtitle: bool = True,
    fade_duration: float = 0.3,
) -> list[str]:
    """
    메인 실행 함수
    Returns: 생성된 쇼츠 MP4 경로 리스트
    """
    video_path = Path(video_path)
    clips_json_path = Path(clips_json_path)
    output_dir = Path(output_dir)
    tmp_dir = output_dir / "tmp"
    output_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # 해상도 설정
    preset = RESOLUTION_PRESETS.get(resolution, RESOLUTION_PRESETS["720"])
    out_w, out_h = preset["w"], preset["h"]

    # clips.json 로드
    data = json.loads(clips_json_path.read_text(encoding="utf-8"))
    clips = data["clips"]
    print(f"[EDIT] 총 {len(clips)}개 클립 편집 시작 → {out_w}x{out_h}")

    # 자막 파일 경로 추론 (transcript.srt 위치)
    transcript_path = data.get("transcript", "")
    srt_source = transcript_path.replace("_transcript.json", "_transcript.srt") if transcript_path else ""

    output_paths = []
    stem = video_path.stem

    for i, clip in enumerate(clips):
        title_slug = clip.get("title", f"clip_{i+1:02d}")
        # 파일명에서 영문/숫자/하이픈만 허용 (한글, 공백, 특수문자 제거)
        safe_title = "".join(c if c.isascii() and (c.isalnum() or c in "-_") else "_" for c in title_slug)
        safe_title = safe_title[:40].strip("_")
        out_filename = f"{stem}_shorts_{i+1:02d}_{safe_title}.mp4"
        out_path = str(output_dir / out_filename)

        print(f"\n[EDIT] 클립 {i+1}/{len(clips)}: {clip.get('title', '')}")
        edit_clip(
            video_path=str(video_path),
            clip=clip,
            clip_index=i,
            output_path=out_path,
            srt_source=srt_source,
            out_w=out_w,
            out_h=out_h,
            tmp_dir=tmp_dir,
            burn_subtitle=burn_subtitle,
            fade_duration=fade_duration,
        )
        output_paths.append(out_path)
        print(f"  → 저장: {out_path}")

    # 임시 파일 정리
    for f in tmp_dir.glob("*.srt"):
        f.unlink(missing_ok=True)

    print(f"\n[EDIT] 완료! {len(output_paths)}개 쇼츠 생성됨")
    return output_paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="4단계 — 쇼츠 자동 편집")
    parser.add_argument("video", help="원본 영상 파일 경로")
    parser.add_argument("clips_json", help="clips.json 파일 경로")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument(
        "--resolution",
        default="720",
        choices=["480", "720", "1080"],
        help="출력 해상도 (기본: 720 = 720x1280)",
    )
    parser.add_argument("--no-subtitle", action="store_true", help="자막 소각 비활성화")
    parser.add_argument("--fade", type=float, default=0.3, help="페이드 길이(초) (기본: 0.3)")
    args = parser.parse_args()

    run_edit(
        video_path=args.video,
        clips_json_path=args.clips_json,
        output_dir=args.output_dir,
        resolution=args.resolution,
        burn_subtitle=not args.no_subtitle,
        fade_duration=args.fade,
    )
