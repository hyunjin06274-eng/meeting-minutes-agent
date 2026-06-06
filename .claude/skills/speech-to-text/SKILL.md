# speech-to-text 스킬

## 역할

두 단계로 구성된다:
1. **transcribe.py** — OpenAI Whisper API로 음성 파일을 텍스트로 변환
2. **diarize.py** — pyannote.audio로 화자를 분리하여 최종 transcript.json 생성

## 호출 방법

### 1단계: Whisper 변환

```bash
python .claude/skills/speech-to-text/scripts/transcribe.py \
  --input /output/recording.wav \
  --output /output/transcript_raw.json
```

### 2단계: 화자 분리

```bash
python .claude/skills/speech-to-text/scripts/diarize.py \
  --audio /output/recording.wav \
  --transcript /output/transcript_raw.json \
  --meeting-info /output/meeting_info.json \
  --output /output/transcript.json
```

## 전제 조건

- 환경 변수:
  - `OPENAI_API_KEY` — Whisper API 사용
  - `HUGGINGFACE_TOKEN` — pyannote.audio 모델 다운로드 (최초 1회)
- `pip install openai pyannote.audio torch python-dotenv` 설치 필요

## 출력

### transcript_raw.json (1단계 결과)

```json
{
  "text": "전체 변환 텍스트",
  "language": "ko",
  "confidence": 0.95,
  "segments": [
    {
      "id": 0,
      "start": 0.0,
      "end": 3.5,
      "text": "안녕하세요 오늘 회의 시작하겠습니다"
    }
  ]
}
```

### transcript.json (2단계 최종 결과)

```json
{
  "meeting_id": "20260330_140000",
  "total_duration": 3600.0,
  "language": "ko",
  "confidence": 0.95,
  "utterances": [
    {
      "id": 0,
      "start": 0.0,
      "end": 3.5,
      "speaker": "SPEAKER_00",
      "speaker_name": "김민수",
      "text": "안녕하세요 오늘 회의 시작하겠습니다"
    }
  ]
}
```

`speaker_name`은 `meeting_info.json`의 참석자 목록과 자동 매핑을 시도하며, 매핑 실패 시 `"SPEAKER_00"` 형태로 유지.

## 에러 처리

| 오류 | 처리 방법 |
|------|----------|
| API 키 없음 | 오류 메시지 출력 후 종료 (코드 1) |
| 오디오 파일 없음 | 오류 메시지 출력 후 종료 (코드 1) |
| 신뢰도 < 70% | 경고 메시지 출력 후 계속 진행, JSON에 `"low_confidence": true` 표시 |
| diarize 실패 | transcript_raw.json 기반으로 화자 분리 없이 transcript.json 생성 |

## 종료 코드

- `0`: 성공
- `1`: 오류 (파일 없음, API 키 없음)
