"""
diarize.py
pyannote.audio를 사용하여 화자를 분리하고, Whisper 트랜스크립트와 합쳐 최종 transcript.json을 생성한다.
"""

import argparse
import json
import os
import sys
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_diarization(audio_path: str) -> list[dict]:
    """pyannote.audio로 화자 분리를 수행하여 세그먼트 목록을 반환한다."""
    hf_token = os.environ.get("HUGGINGFACE_TOKEN")
    if not hf_token:
        print("[경고] HUGGINGFACE_TOKEN이 없습니다. 화자 분리를 건너뜁니다.", file=sys.stderr)
        return []

    try:
        from pyannote.audio import Pipeline

        print("[정보] pyannote.audio 파이프라인 로딩 중...")
        pipeline = Pipeline.from_pretrained(
            "pyannote/speaker-diarization-3.1",
            use_auth_token=hf_token,
        )

        print("[정보] 화자 분리 처리 중...")
        diarization = pipeline(audio_path)

        segments = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            segments.append({
                "start": round(turn.start, 3),
                "end": round(turn.end, 3),
                "speaker": speaker,
            })

        print(f"[정보] 화자 분리 완료: {len(set(s['speaker'] for s in segments))}명 감지")
        return segments

    except ImportError:
        print("[경고] pyannote.audio가 설치되지 않았습니다. 화자 분리를 건너뜁니다.", file=sys.stderr)
        print("[정보] 설치: pip install pyannote.audio torch", file=sys.stderr)
        return []
    except Exception as e:
        print(f"[경고] 화자 분리 실패: {e}", file=sys.stderr)
        return []


def find_speaker_for_segment(seg_start: float, seg_end: float, diarization: list[dict]) -> str:
    """Whisper 세그먼트 시간 범위에 가장 많이 겹치는 화자를 찾는다."""
    best_speaker = None
    best_overlap = 0.0

    for d in diarization:
        overlap_start = max(seg_start, d["start"])
        overlap_end = min(seg_end, d["end"])
        overlap = max(0.0, overlap_end - overlap_start)

        if overlap > best_overlap:
            best_overlap = overlap
            best_speaker = d["speaker"]

    return best_speaker or "SPEAKER_UNKNOWN"


def map_speakers_to_names(utterances: list[dict], meeting_info: dict) -> list[dict]:
    """화자 레이블(SPEAKER_00 등)을 참석자 이름과 매핑을 시도한다.

    자동 매핑이 불가하면 레이블 그대로 유지.
    발화량 기준으로 주요 화자를 참석자와 순서대로 매핑.
    """
    attendees = meeting_info.get("attendees", [])
    if not attendees:
        return utterances

    # 화자별 발화량 집계
    speaker_duration: dict[str, float] = {}
    for u in utterances:
        spk = u["speaker"]
        duration = u["end"] - u["start"]
        speaker_duration[spk] = speaker_duration.get(spk, 0.0) + duration

    # 발화량 기준 내림차순 정렬
    sorted_speakers = sorted(speaker_duration, key=lambda s: speaker_duration[s], reverse=True)

    # 참석자 수만큼 매핑 (초과 화자는 레이블 유지)
    speaker_map: dict[str, str] = {}
    for i, speaker in enumerate(sorted_speakers):
        if i < len(attendees):
            speaker_map[speaker] = attendees[i]["name"]

    # 매핑 적용
    for u in utterances:
        u["speaker_name"] = speaker_map.get(u["speaker"], u["speaker"])

    return utterances


def merge_transcript(raw: dict, diarization: list[dict], meeting_info: dict) -> dict:
    """Whisper 세그먼트와 화자 분리 결과를 합쳐 최종 transcript를 생성한다."""
    segments = raw.get("segments", [])

    utterances = []
    for seg in segments:
        if diarization:
            speaker = find_speaker_for_segment(seg["start"], seg["end"], diarization)
        else:
            speaker = "SPEAKER_00"

        utterances.append({
            "id": seg["id"],
            "start": seg["start"],
            "end": seg["end"],
            "speaker": speaker,
            "speaker_name": speaker,  # 이후 map_speakers_to_names에서 업데이트
            "text": seg["text"],
        })

    utterances = map_speakers_to_names(utterances, meeting_info)

    # meeting_id 생성
    start_time = meeting_info.get("start_time", "")
    if start_time:
        try:
            dt = datetime.fromisoformat(start_time)
            meeting_id = dt.strftime("%Y%m%d_%H%M%S")
        except ValueError:
            meeting_id = "unknown"
    else:
        meeting_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    total_duration = max((u["end"] for u in utterances), default=0.0)

    return {
        "meeting_id": meeting_id,
        "total_duration": round(total_duration, 3),
        "language": raw.get("language", "ko"),
        "confidence": raw.get("confidence", 0.0),
        "low_confidence": raw.get("low_confidence", False),
        "utterances": utterances,
    }


def main():
    parser = argparse.ArgumentParser(description="화자 분리를 수행하고 최종 transcript.json을 생성합니다.")
    parser.add_argument("--audio", required=True, help="원본 WAV 파일 경로")
    parser.add_argument("--transcript", required=True, help="Whisper transcript_raw.json 경로")
    parser.add_argument("--meeting-info", required=True, help="meeting_info.json 경로")
    parser.add_argument("--output", default="/output/transcript.json", help="출력 파일 경로")
    args = parser.parse_args()

    for path in [args.audio, args.transcript, args.meeting_info]:
        if not os.path.exists(path):
            print(f"[오류] 파일을 찾을 수 없습니다: {path}", file=sys.stderr)
            sys.exit(1)

    raw = load_json(args.transcript)
    meeting_info = load_json(args.meeting_info)

    diarization = run_diarization(args.audio)
    result = merge_transcript(raw, diarization, meeting_info)

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    speakers = set(u["speaker_name"] for u in result["utterances"])
    print(f"[완료] 최종 트랜스크립트 저장: {args.output}")
    print(f"  - 발화 수: {len(result['utterances'])}")
    print(f"  - 화자: {', '.join(sorted(speakers))}")
    print(f"  - 총 길이: {result['total_duration']:.1f}초")
    sys.exit(0)


if __name__ == "__main__":
    main()
