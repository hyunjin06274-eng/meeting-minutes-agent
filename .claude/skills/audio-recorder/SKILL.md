# audio-recorder 스킬

## 역할

마이크 입력을 녹음하여 WAV 파일로 저장한다. 녹음 중 실시간 레벨 미터를 표시하며, Ctrl+C로 녹음을 중단한다.

## 호출 방법

```bash
python .claude/skills/audio-recorder/scripts/record_audio.py \
  --output /output/recording.wav
```

### 선택적 인수

```bash
# 최대 녹음 시간 설정 (초, 기본값: 3600 = 1시간)
python .claude/skills/audio-recorder/scripts/record_audio.py \
  --output /output/recording.wav \
  --max-duration 7200

# 샘플레이트 설정 (기본값: 16000 Hz — Whisper 권장)
python .claude/skills/audio-recorder/scripts/record_audio.py \
  --output /output/recording.wav \
  --sample-rate 16000
```

## 전제 조건

- `pip install sounddevice soundfile numpy` 설치 필요
- 마이크 장치 연결 및 OS 마이크 접근 권한 허용 필요

## 동작

1. 사용 가능한 마이크 목록 표시
2. 녹음 시작 (자동으로 기본 마이크 사용)
3. 실시간 오디오 레벨 표시 (`[████░░░░░░] 40 dB`)
4. Ctrl+C 입력 시 정상 종료 및 파일 저장

## 출력

`/output/recording.wav`:
- 포맷: WAV (PCM 16-bit)
- 샘플레이트: 16000 Hz (Whisper 최적)
- 채널: 1 (모노)

## 에러 처리

| 오류 | 처리 방법 |
|------|----------|
| 마이크 없음 | 장치 목록 표시 후 오류 종료 (코드 1) |
| 녹음 파일 비어있음 | 경고 후 오류 종료 (코드 1) |
| 디스크 공간 부족 | 오류 메시지 출력 후 종료 |

## 종료 코드

- `0`: 성공 (WAV 파일 저장 완료)
- `1`: 오류 (마이크 없음, 파일 저장 실패)
