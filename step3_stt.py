"""
3단계 파트 A — Whisper STT
영상 파일 → transcript.json / transcript.srt 저장
"""

import json
import argparse
from pathlib import Path


def extract_audio(video_path: str, audio_path: str) -> None:
    """ffmpeg으로 영상에서 16kHz mono WAV 추출"""
    import subprocess
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-ar", "16000",
        "-ac", "1",
        "-vn",
        audio_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg 오디오 추출 실패:\n{result.stderr}")


def run_whisper(audio_path: str, model_size: str = "base", language: str = "ko"):
    """Whisper로 STT 처리 → segments 반환"""
    import whisper  # pip install openai-whisper

    print(f"[STT] 모델 로딩: {model_size}")
    model = whisper.load_model(model_size)

    print(f"[STT] 음성 인식 중: {audio_path}")
    result = model.transcribe(audio_path, language=language, verbose=False)
    return result


def segments_to_srt(segments: list) -> str:
    """segments 리스트를 SRT 문자열로 변환"""

    def fmt_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"

    lines = []
    for i, seg in enumerate(segments, 1):
        start = fmt_time(seg["start"])
        end = fmt_time(seg["end"])
        text = seg["text"].strip()
        lines.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def run_stt(
    video_path: str,
    output_dir: str = ".",
    model_size: str = "base",
    language: str = "ko",
    keep_audio: bool = False,
) -> str:
    """
    메인 실행 함수
    Returns: transcript.json 경로
    """
    video_path = Path(video_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    stem = video_path.stem
    audio_path = str(output_dir / f"{stem}_audio.wav")
    json_path = output_dir / f"{stem}_transcript.json"
    srt_path = output_dir / f"{stem}_transcript.srt"

    # 1. 오디오 추출
    print(f"[STT] 오디오 추출 중: {video_path}")
    extract_audio(str(video_path), audio_path)

    # 2. Whisper 실행
    result = run_whisper(audio_path, model_size=model_size, language=language)

    # 3. segments 정리
    segments = [
        {
            "id": seg["id"],
            "start": round(seg["start"], 3),
            "end": round(seg["end"], 3),
            "text": seg["text"].strip(),
        }
        for seg in result["segments"]
    ]

    transcript = {
        "video": str(video_path),
        "language": result.get("language", language),
        "duration": segments[-1]["end"] if segments else 0,
        "segments": segments,
    }

    # 4. JSON 저장
    json_path.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[STT] transcript 저장 완료: {json_path}")

    # 5. SRT 저장
    srt_path.write_text(segments_to_srt(segments), encoding="utf-8")
    print(f"[STT] SRT 저장 완료: {srt_path}")

    # 6. 임시 오디오 삭제 (옵션)
    if not keep_audio:
        Path(audio_path).unlink(missing_ok=True)

    return str(json_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Whisper STT — 영상 → transcript")
    parser.add_argument("video", help="입력 영상 파일 경로")
    parser.add_argument("--output-dir", default="output", help="결과 저장 폴더 (기본: output)")
    parser.add_argument(
        "--model",
        default="base",
        choices=["tiny", "base", "small", "medium", "large"],
        help="Whisper 모델 크기 (기본: base)",
    )
    parser.add_argument("--language", default="ko", help="언어 코드 (기본: ko)")
    parser.add_argument("--keep-audio", action="store_true", help="중간 WAV 파일 보존")
    args = parser.parse_args()

    run_stt(
        video_path=args.video,
        output_dir=args.output_dir,
        model_size=args.model,
        language=args.language,
        keep_audio=args.keep_audio,
    )
