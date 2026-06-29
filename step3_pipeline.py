"""
3단계 통합 실행 스크립트
사용법:
  python step3_pipeline.py video.mp4
  python step3_pipeline.py video.mp4 --n-clips 5 --model small
  python step3_pipeline.py video.mp4 --skip-stt --transcript output/video_transcript.json
"""

import argparse
from step3_stt import run_stt
from step3_highlight import run_highlight


def run_pipeline(
    video_path: str,
    output_dir: str = "output",
    whisper_model: str = "base",
    language: str = "ko",
    n_clips: int = 3,
    claude_model: str = "claude-opus-4-6",
    skip_stt: bool = False,
    transcript_path: str = None,
):
    print("=" * 50)
    print("3단계 — AI 하이라이트 추출 파이프라인")
    print("=" * 50)

    # 파트 A: STT
    if skip_stt and transcript_path:
        print(f"[PIPELINE] STT 건너뜀 — 기존 transcript 사용: {transcript_path}")
    else:
        print("\n[PIPELINE] 파트 A: Whisper STT 시작")
        transcript_path = run_stt(
            video_path=video_path,
            output_dir=output_dir,
            model_size=whisper_model,
            language=language,
        )

    # 파트 B: 하이라이트 추출
    print("\n[PIPELINE] 파트 B: Claude API 하이라이트 추출 시작")
    clips_path = run_highlight(
        transcript_path=transcript_path,
        output_dir=output_dir,
        n_clips=n_clips,
        model=claude_model,
    )

    print("\n" + "=" * 50)
    print(f"완료! clips.json → {clips_path}")
    print("다음 단계: step4_edit.py 에 clips.json 전달")
    print("=" * 50)

    return clips_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="3단계 STT + 하이라이트 추출 파이프라인")
    parser.add_argument("video", nargs="?", help="입력 영상 파일 경로")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument(
        "--whisper-model",
        default="base",
        choices=["tiny", "base", "small", "medium", "large"],
    )
    parser.add_argument("--language", default="ko")
    parser.add_argument("--n-clips", type=int, default=3)
    parser.add_argument("--claude-model", default="claude-opus-4-6")
    parser.add_argument("--skip-stt", action="store_true", help="STT 건너뛰기 (재실행 시)")
    parser.add_argument("--transcript", help="기존 transcript.json 경로 (--skip-stt와 함께 사용)")
    args = parser.parse_args()

    if not args.video and not (args.skip_stt and args.transcript):
        parser.error("영상 파일 경로를 입력하거나 --skip-stt --transcript 옵션을 사용하세요.")

    run_pipeline(
        video_path=args.video or "",
        output_dir=args.output_dir,
        whisper_model=args.whisper_model,
        language=args.language,
        n_clips=args.n_clips,
        claude_model=args.claude_model,
        skip_stt=args.skip_stt,
        transcript_path=args.transcript,
    )
