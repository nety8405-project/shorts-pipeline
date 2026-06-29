"""
전체 파이프라인 — 3단계~5단계 통합 실행
영상 파일 하나를 넣으면 쇼츠 MP4까지 자동 생성 & 배포

사용법:
  # 로컬 복사
  python main.py video.mp4 --dest /nas/shorts

  # YouTube 업로드 (비공개)
  python main.py video.mp4 --mode youtube

  # 로컬 + YouTube 동시
  python main.py video.mp4 --mode both --dest /nas/shorts --privacy unlisted

  # STT는 이미 완료, 편집+배포만
  python main.py video.mp4 --skip-stt --transcript output/video_transcript.json --mode youtube
"""

import argparse
from pathlib import Path

from step3_stt import run_stt
from step3_highlight import run_highlight
from step4_edit import run_edit
from step5_deliver import run_deliver


def run_pipeline(args):
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 55)
    print("  쇼츠 자동 생산 파이프라인 시작")
    print("=" * 55)

    # ── 3단계 파트 A: STT ────────────────────────────────
    if args.skip_stt and args.transcript:
        transcript_path = args.transcript
        print(f"\n[3A] STT 건너뜀 → {transcript_path}")
    else:
        print("\n[3A] Whisper STT 시작...")
        transcript_path = run_stt(
            video_path=args.video,
            output_dir=str(output_dir),
            model_size=args.whisper_model,
            language=args.language,
        )

    # ── 3단계 파트 B: 하이라이트 추출 ───────────────────
    if args.skip_highlight and args.clips:
        clips_path = args.clips
        print(f"\n[3B] 하이라이트 추출 건너뜀 → {clips_path}")
    else:
        print("\n[3B] Claude API 하이라이트 추출 시작...")
        clips_path = run_highlight(
            transcript_path=transcript_path,
            output_dir=str(output_dir),
            n_clips=args.n_clips,
            model=args.claude_model,
        )

    # ── 4단계: 쇼츠 편집 ────────────────────────────────
    print("\n[4] 쇼츠 편집 시작...")
    mp4_paths = run_edit(
        video_path=args.video,
        clips_json_path=clips_path,
        output_dir=str(output_dir),
        resolution=args.resolution,
        burn_subtitle=not args.no_subtitle,
        fade_duration=args.fade,
    )

    # ── 5단계: 배포 ──────────────────────────────────────
    print("\n[5] 배포 시작...")
    run_deliver(
        clips_json_path=clips_path,
        mp4_paths=mp4_paths,
        output_dir=str(output_dir),
        mode=args.mode,
        dest_dir=args.dest,
        youtube_privacy=args.privacy,
    )

    print("\n" + "=" * 55)
    print("  전체 파이프라인 완료!")
    print(f"  결과 폴더: {output_dir.resolve()}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="쇼츠 자동 생산 파이프라인 (3~5단계)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # 필수
    parser.add_argument("video", help="원본 영상 파일 경로")

    # 3단계 옵션
    g3 = parser.add_argument_group("3단계 — STT & 하이라이트")
    g3.add_argument("--whisper-model", default="base",
                    choices=["tiny", "base", "small", "medium", "large"])
    g3.add_argument("--language", default="ko")
    g3.add_argument("--n-clips", type=int, default=3, help="추출할 클립 수 (기본: 3)")
    g3.add_argument("--claude-model", default="claude-opus-4-6")
    g3.add_argument("--skip-stt", action="store_true", help="STT 건너뛰기")
    g3.add_argument("--transcript", help="기존 transcript.json 경로")
    g3.add_argument("--skip-highlight", action="store_true", help="하이라이트 추출 건너뛰기")
    g3.add_argument("--clips", help="기존 clips.json 경로")

    # 4단계 옵션
    g4 = parser.add_argument_group("4단계 — 편집")
    g4.add_argument("--resolution", default="720", choices=["480", "720", "1080"])
    g4.add_argument("--no-subtitle", action="store_true", help="자막 소각 비활성화")
    g4.add_argument("--fade", type=float, default=0.3, help="페이드 길이(초)")

    # 5단계 옵션
    g5 = parser.add_argument_group("5단계 — 배포")
    g5.add_argument("--mode", default="local",
                    choices=["local", "youtube", "both"],
                    help="배포 방식 (기본: local)")
    g5.add_argument("--dest", help="로컬 복사 대상 경로")
    g5.add_argument("--privacy", default="private",
                    choices=["private", "unlisted", "public"],
                    help="YouTube 공개 설정 (기본: private)")

    # 공통
    parser.add_argument("--output-dir", default="output", help="작업 폴더 (기본: output)")

    args = parser.parse_args()
    run_pipeline(args)
