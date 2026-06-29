"""
3단계 파트 B — Claude API 하이라이트 추출
transcript.json → clips.json 저장
"""

import json
import argparse
from pathlib import Path

import anthropic  # pip install anthropic

SYSTEM_PROMPT = """당신은 영상 편집 전문가입니다.
주어진 영상 스크립트(타임스탬프 포함)를 분석해서
쇼츠(Shorts)로 만들기에 가장 적합한 구간을 선별해주세요.

반드시 아래 JSON 형식으로만 응답하세요. 다른 텍스트는 절대 포함하지 마세요.
[
  {
    "start": 12.5,
    "end": 72.1,
    "title": "구간 제목 (한 줄)",
    "reason": "선택 이유 (한 줄)"
  }
]"""

USER_PROMPT_TEMPLATE = """아래 영상 스크립트에서 쇼츠로 만들기 좋은 구간 {n}개를 골라주세요.

선택 기준:
- 핵심 메시지가 담긴 구간
- 감정이 고조되거나 임팩트 있는 발언
- 단독으로 봐도 맥락이 이해되는 구간
- 권장 길이: 30초~90초

영상 총 길이: {duration}초
언어: {language}

스크립트:
{transcript_text}"""


def build_transcript_text(segments: list) -> str:
    """segments를 LLM에 넘기기 좋은 텍스트로 변환"""
    lines = []
    for seg in segments:
        start = f"{seg['start']:.1f}"
        end = f"{seg['end']:.1f}"
        lines.append(f"[{start}s ~ {end}s] {seg['text']}")
    return "\n".join(lines)


def chunk_segments(segments: list, max_chars: int = 6000) -> list[list]:
    """
    스크립트가 길 경우 청킹 처리
    max_chars: 청크당 최대 문자수 (토큰 비용 조절)
    """
    chunks = []
    current_chunk = []
    current_len = 0

    for seg in segments:
        text_len = len(seg["text"]) + 30  # 타임스탬프 오버헤드 포함
        if current_len + text_len > max_chars and current_chunk:
            chunks.append(current_chunk)
            current_chunk = [seg]
            current_len = text_len
        else:
            current_chunk.append(seg)
            current_len += text_len

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def extract_highlights_from_chunk(
    client: anthropic.Anthropic,
    segments: list,
    duration: float,
    language: str,
    n: int,
    model: str,
) -> list:
    """단일 청크에서 하이라이트 추출"""
    transcript_text = build_transcript_text(segments)
    user_prompt = USER_PROMPT_TEMPLATE.format(
        n=n,
        duration=round(duration, 1),
        language=language,
        transcript_text=transcript_text,
    )

    response = client.messages.create(
        model=model,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw = response.content[0].text.strip()

    # JSON 파싱 (코드블록 감싸진 경우 대비)
    raw = raw.replace("```json", "").replace("```", "").strip()
    clips = json.loads(raw)

    # 타입 안전 처리
    for clip in clips:
        clip["start"] = float(clip["start"])
        clip["end"] = float(clip["end"])

    return clips


def run_highlight(
    transcript_path: str,
    output_dir: str = ".",
    n_clips: int = 3,
    model: str = "claude-opus-4-6",
    max_chars_per_chunk: int = 6000,
) -> str:
    """
    메인 실행 함수
    Returns: clips.json 경로
    """
    transcript_path = Path(transcript_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. transcript.json 로드
    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    segments = transcript["segments"]
    duration = transcript.get("duration", 0)
    language = transcript.get("language", "ko")

    print(f"[HIGHLIGHT] 총 세그먼트: {len(segments)}개 / 영상 길이: {duration:.1f}초")

    # 2. 청킹 (긴 영상 대응)
    chunks = chunk_segments(segments, max_chars=max_chars_per_chunk)
    print(f"[HIGHLIGHT] 청크 수: {len(chunks)}")

    # 3. Claude API 호출
    client = anthropic.Anthropic()  # ANTHROPIC_API_KEY 환경변수 자동 참조
    all_clips = []

    for i, chunk in enumerate(chunks):
        print(f"[HIGHLIGHT] 청크 {i+1}/{len(chunks)} 처리 중...")
        clips = extract_highlights_from_chunk(
            client=client,
            segments=chunk,
            duration=duration,
            language=language,
            n=n_clips,
            model=model,
        )
        all_clips.extend(clips)

    # 4. 중복 제거 및 정렬 (청크가 여럿일 때 비슷한 구간 통합)
    all_clips.sort(key=lambda c: c["start"])

    # 청크가 여럿인 경우 상위 n_clips개만 유지
    if len(chunks) > 1:
        # 이유(reason) 길이 기준으로 상위 선별 (임시 휴리스틱)
        all_clips = all_clips[:n_clips]

    # 5. clips.json 저장
    stem = transcript_path.stem.replace("_transcript", "")
    clips_path = output_dir / f"{stem}_clips.json"

    output = {
        "video": transcript["video"],
        "transcript": str(transcript_path),
        "n_clips": len(all_clips),
        "clips": all_clips,
    }
    clips_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[HIGHLIGHT] clips 저장 완료: {clips_path}")

    # 결과 미리보기
    print("\n--- 추출된 하이라이트 ---")
    for i, clip in enumerate(all_clips, 1):
        print(f"  {i}. [{clip['start']}s ~ {clip['end']}s] {clip.get('title', '')}")
        print(f"     이유: {clip.get('reason', '')}")

    return str(clips_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Claude API 하이라이트 추출")
    parser.add_argument("transcript", help="transcript.json 파일 경로")
    parser.add_argument("--output-dir", default="output", help="결과 저장 폴더 (기본: output)")
    parser.add_argument("--n-clips", type=int, default=3, help="추출할 클립 수 (기본: 3)")
    parser.add_argument("--model", default="claude-opus-4-6", help="사용할 Claude 모델")
    args = parser.parse_args()

    run_highlight(
        transcript_path=args.transcript,
        output_dir=args.output_dir,
        n_clips=args.n_clips,
        model=args.model,
    )
