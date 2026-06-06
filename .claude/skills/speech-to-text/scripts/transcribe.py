"""
transcribe.py
OpenAI Whisper API를 사용하여 음성 파일을 텍스트로 변환한다.
"""

import argparse
import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MAX_FILE_SIZE_MB = 25  # Whisper API 제한


def check_prerequisites(audio_path: str):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("[오류] OPENAI_API_KEY 환경 변수가 설정되지 않았습니다.", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(audio_path):
        print(f"[오류] 오디오 파일을 찾을 수 없습니다: {audio_path}", file=sys.stderr)
        sys.exit(1)

    file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
    if file_size_mb > MAX_FILE_SIZE_MB:
        print(
            f"[경고] 파일 크기 {file_size_mb:.1f}MB가 Whisper API 제한({MAX_FILE_SIZE_MB}MB)을 초과합니다.",
            file=sys.stderr,
        )
        print("[경고] 파일을 분할하거나 압축이 필요할 수 있습니다.", file=sys.stderr)


def transcribe(audio_path: str) -> dict:
    """Whisper API로 음성을 텍스트로 변환한다."""
    client = OpenAI()

    print(f"[정보] Whisper API 호출 중: {audio_path}")

    with open(audio_path, "rb") as f:
        response = client.audio.transcriptions.create(
            model="whisper-1",
            file=f,
            language="ko",
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

    segments = []
    for i, seg in enumerate(response.segments or []):
        segments.append({
            "id": i,
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
        })

    # 신뢰도 추정 (Whisper는 직접 제공하지 않으므로 avg_logprob 기반 추정)
    avg_logprob = None
    if response.segments:
        probs = [s.avg_logprob for s in response.segments if hasattr(s, "avg_logprob") and s.avg_logprob is not None]
        if probs:
            import math
            avg_logprob = sum(probs) / len(probs)

    # avg_logprob을 0~1 신뢰도로 변환 (-1.0 이상이면 높은 신뢰도)
    if avg_logprob is not None:
        confidence = min(1.0, max(0.0, 1.0 + avg_logprob))
    else:
        confidence = 0.85  # 기본값

    result = {
        "text": response.text.strip(),
        "language": response.language or "ko",
        "confidence": round(confidence, 3),
        "low_confidence": confidence < 0.70,
        "segments": segments,
    }

    if result["low_confidence"]:
        print(f"[경고] 음성 인식 신뢰도가 낮습니다: {confidence:.1%}", file=sys.stderr)

    return result


def main():
    parser = argparse.ArgumentParser(description="Whisper API로 음성을 텍스트로 변환합니다.")
    parser.add_argument("--input", required=True, help="입력 WAV 파일 경로")
    parser.add_argument("--output", default="/output/transcript_raw.json", help="출력 JSON 파일 경로")
    args = parser.parse_args()

    check_prerequisites(args.input)

    result = transcribe(args.input)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"[완료] 트랜스크립트 저장: {args.output}")
    print(f"  - 세그먼트 수: {len(result['segments'])}")
    print(f"  - 신뢰도: {result['confidence']:.1%}")
    print(f"  - 언어: {result['language']}")
    sys.exit(0)


if __name__ == "__main__":
    main()
