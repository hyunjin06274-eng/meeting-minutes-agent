"""
record_audio.py
마이크 입력을 녹음하여 WAV 파일로 저장한다.
Ctrl+C로 녹음을 중단한다.
"""

import argparse
import os
import queue
import sys
import threading

import numpy as np
import sounddevice as sd
import soundfile as sf


# ── 설정 ──────────────────────────────────────────────────────────────────────

DEFAULT_SAMPLE_RATE = 16000  # Whisper API 권장 샘플레이트
DEFAULT_CHANNELS = 1         # 모노
CHUNK_SIZE = 1024            # 프레임당 샘플 수
LEVEL_BAR_WIDTH = 20         # 레벨 미터 너비


# ── 레벨 미터 ─────────────────────────────────────────────────────────────────

def compute_db(data: np.ndarray) -> float:
    rms = np.sqrt(np.mean(data ** 2))
    if rms == 0:
        return -80.0
    return 20 * np.log10(rms)


def render_level(db: float) -> str:
    normalized = max(0.0, min(1.0, (db + 60) / 60))  # -60dB ~ 0dB 범위
    filled = int(normalized * LEVEL_BAR_WIDTH)
    bar = "█" * filled + "░" * (LEVEL_BAR_WIDTH - filled)
    return f"\r[{bar}] {db:5.1f} dB  "


# ── 녹음 ──────────────────────────────────────────────────────────────────────

class AudioRecorder:
    def __init__(self, sample_rate: int, channels: int, max_duration: int):
        self.sample_rate = sample_rate
        self.channels = channels
        self.max_duration = max_duration
        self._queue: queue.Queue = queue.Queue()
        self._frames: list[np.ndarray] = []
        self._stop_event = threading.Event()

    def _callback(self, indata: np.ndarray, frames: int, time_info, status):
        if status:
            print(f"\n[경고] 오디오 스트림 오류: {status}", file=sys.stderr)
        self._queue.put(indata.copy())

    def _display_level(self):
        while not self._stop_event.is_set():
            try:
                data = self._queue.get(timeout=0.1)
                self._frames.append(data)
                db = compute_db(data.flatten())
                print(render_level(db), end="", flush=True)
            except queue.Empty:
                continue

    def record(self) -> list[np.ndarray]:
        print(f"[녹음] 시작 — 샘플레이트: {self.sample_rate} Hz, 채널: {self.channels}")
        print("[녹음] Ctrl+C를 눌러 녹음을 중단하세요.\n")

        display_thread = threading.Thread(target=self._display_level, daemon=True)
        display_thread.start()

        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                blocksize=CHUNK_SIZE,
                callback=self._callback,
            ):
                sd.sleep(self.max_duration * 1000)
        except KeyboardInterrupt:
            pass
        finally:
            self._stop_event.set()
            display_thread.join(timeout=1.0)

        print("\n[녹음] 중단됨")
        return self._frames


# ── 메인 ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="마이크 음성을 녹음하여 WAV 파일로 저장합니다.")
    parser.add_argument("--output", default="/output/recording.wav", help="출력 WAV 파일 경로")
    parser.add_argument("--sample-rate", type=int, default=DEFAULT_SAMPLE_RATE, help="샘플레이트 (Hz)")
    parser.add_argument("--max-duration", type=int, default=3600, help="최대 녹음 시간 (초)")
    args = parser.parse_args()

    # 마이크 장치 확인
    devices = sd.query_devices()
    input_devices = [d for d in devices if d["max_input_channels"] > 0]
    if not input_devices:
        print("[오류] 사용 가능한 마이크 장치가 없습니다.", file=sys.stderr)
        sys.exit(1)

    print("[장치] 사용 가능한 마이크:")
    for i, d in enumerate(input_devices):
        print(f"  {i}: {d['name']}")

    default_device = sd.query_devices(kind="input")
    print(f"[장치] 기본 마이크: {default_device['name']}\n")

    # 출력 디렉토리 생성
    os.makedirs(os.path.dirname(args.output), exist_ok=True)

    recorder = AudioRecorder(args.sample_rate, DEFAULT_CHANNELS, args.max_duration)
    frames = recorder.record()

    if not frames:
        print("[오류] 녹음된 데이터가 없습니다.", file=sys.stderr)
        sys.exit(1)

    # WAV 파일 저장
    audio_data = np.concatenate(frames, axis=0)
    duration = len(audio_data) / args.sample_rate

    if duration < 1.0:
        print(f"[경고] 녹음 길이가 너무 짧습니다 ({duration:.1f}초).", file=sys.stderr)
        sys.exit(1)

    sf.write(args.output, audio_data, args.sample_rate, subtype="PCM_16")

    print(f"[완료] 녹음 파일 저장: {args.output}")
    print(f"  - 길이: {duration:.1f}초 ({duration / 60:.1f}분)")
    print(f"  - 샘플레이트: {args.sample_rate} Hz")
    sys.exit(0)


if __name__ == "__main__":
    main()
