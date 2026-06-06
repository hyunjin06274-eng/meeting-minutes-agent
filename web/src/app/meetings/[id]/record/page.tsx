"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";

type RecordingState = "idle" | "recording" | "stopped" | "uploading" | "done";

export default function RecordPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;

  const [state, setState] = useState<RecordingState>("idle");
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [meetingTitle, setMeetingTitle] = useState("");

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    fetch(`${apiUrl}/api/meetings/${id}`)
      .then((r) => r.json())
      .then((d) => setMeetingTitle(d.meeting_title))
      .catch(() => {});
  }, [id]);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const startRecording = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        if (timerRef.current) clearInterval(timerRef.current);
      };

      recorder.start();
      setState("recording");
      setDuration(0);

      timerRef.current = setInterval(() => {
        setDuration((d) => d + 1);
      }, 1000);
    } catch {
      setError("마이크 접근이 거부되었습니다. 브라우저 설정에서 마이크를 허용해주세요.");
    }
  };

  const stopRecording = () => {
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state === "recording") {
      recorder.stop();
      setState("stopped");
    }
  };

  const uploadRecording = async () => {
    setState("uploading");
    setError(null);

    try {
      const blob = new Blob(chunksRef.current, { type: "audio/webm" });
      const formData = new FormData();
      formData.append("file", blob, `${id}.webm`);

      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const res = await fetch(`${apiUrl}/api/meetings/${id}/upload-audio`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }

      setState("done");
    } catch (e) {
      setError(e instanceof Error ? e.message : "업로드 실패");
      setState("stopped");
    }
  };

  const formatTime = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m.toString().padStart(2, "0")}:${sec.toString().padStart(2, "0")}`;
  };

  return (
    <main className="flex items-center justify-center min-h-screen p-8">
      <div className="w-full max-w-md space-y-6">
        <h1 className="text-2xl font-bold text-center">회의 녹음</h1>
        {meetingTitle && (
          <p className="text-gray-400 text-center text-sm">{meetingTitle}</p>
        )}

        {error && (
          <div className="bg-red-900/50 border border-red-700 rounded-lg p-3 text-red-300 text-sm">
            {error}
          </div>
        )}

        <div className="bg-gray-900 border border-gray-800 rounded-xl p-8 flex flex-col items-center space-y-6">
          <div className="text-5xl font-mono tabular-nums">
            {formatTime(duration)}
          </div>

          {state === "recording" && (
            <div className="flex items-center gap-2 text-red-400 text-sm">
              <span className="w-2.5 h-2.5 rounded-full bg-red-500 animate-pulse" />
              녹음 중...
            </div>
          )}

          {state === "idle" && (
            <button
              onClick={startRecording}
              className="px-8 py-3 bg-red-600 hover:bg-red-500 rounded-full font-medium transition-colors cursor-pointer"
            >
              녹음 시작
            </button>
          )}

          {state === "recording" && (
            <button
              onClick={stopRecording}
              className="px-8 py-3 bg-gray-600 hover:bg-gray-500 rounded-full font-medium transition-colors cursor-pointer"
            >
              녹음 중지
            </button>
          )}

          {state === "stopped" && (
            <div className="flex gap-3">
              <button
                onClick={startRecording}
                className="px-6 py-3 bg-gray-700 hover:bg-gray-600 rounded-full text-sm transition-colors cursor-pointer"
              >
                다시 녹음
              </button>
              <button
                onClick={uploadRecording}
                className="px-6 py-3 bg-blue-600 hover:bg-blue-500 rounded-full text-sm font-medium transition-colors cursor-pointer"
              >
                업로드
              </button>
            </div>
          )}

          {state === "uploading" && (
            <p className="text-gray-400 text-sm">업로드 중...</p>
          )}

          {state === "done" && (
            <div className="text-center space-y-3">
              <p className="text-green-400 font-medium">업로드 완료!</p>
              <button
                onClick={() => router.push(`/meetings/${id}`)}
                className="px-6 py-2 bg-gray-700 hover:bg-gray-600 rounded-lg text-sm transition-colors cursor-pointer"
              >
                회의 상세로 이동
              </button>
            </div>
          )}
        </div>

        <Link
          href={`/meetings/${id}`}
          className="block text-center text-sm text-gray-500 hover:text-gray-400"
        >
          돌아가기
        </Link>
      </div>
    </main>
  );
}
