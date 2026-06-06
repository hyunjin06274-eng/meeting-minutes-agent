"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

type Meeting = {
  id: string;
  meeting_title: string;
  start_time: string;
  end_time: string;
  attendees: { name: string; email: string }[];
  agenda: string;
  created_at: string;
};

export default function Home() {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);
  const [apiOk, setApiOk] = useState(false);

  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

    fetch(`${apiUrl}/health`)
      .then((r) => r.ok && setApiOk(true))
      .catch(() => {});

    fetch(`${apiUrl}/api/meetings`)
      .then((r) => r.json())
      .then((data) => setMeetings(data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const formatDate = (dt: string) => {
    try {
      const d = new Date(dt);
      return d.toLocaleDateString("ko-KR", {
        year: "numeric",
        month: "short",
        day: "numeric",
      });
    } catch {
      return dt;
    }
  };

  const formatTime = (dt: string) => {
    try {
      return new Date(dt).toLocaleTimeString("ko-KR", {
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return dt;
    }
  };

  return (
    <main className="min-h-screen p-8">
      <div className="max-w-2xl mx-auto space-y-8">
        {/* Header */}
        <div className="text-center space-y-2 pt-8">
          <h1 className="text-4xl font-bold tracking-tight">Meeting Minutes</h1>
          <p className="text-gray-500 text-sm">
            AI-powered meeting minutes agent
          </p>
          <div className="flex items-center justify-center gap-2 text-xs text-gray-600">
            <span
              className={`w-1.5 h-1.5 rounded-full ${apiOk ? "bg-green-500" : "bg-red-500"}`}
            />
            {apiOk ? "API Connected" : "API Disconnected"}
          </div>
        </div>

        {/* New Meeting Button */}
        <div className="flex justify-center">
          <Link
            href="/meetings/new"
            className="px-6 py-3 bg-blue-600 hover:bg-blue-500 rounded-xl font-medium transition-colors text-sm"
          >
            + 새 회의 등록
          </Link>
        </div>

        {/* Meeting List */}
        <div className="space-y-3">
          <h2 className="text-lg font-semibold text-gray-300">
            회의 목록
            {!loading && (
              <span className="text-sm font-normal text-gray-600 ml-2">
                {meetings.length}건
              </span>
            )}
          </h2>

          {loading && (
            <div className="text-center py-12 text-gray-500 text-sm">
              불러오는 중...
            </div>
          )}

          {!loading && meetings.length === 0 && (
            <div className="text-center py-16 space-y-3">
              <p className="text-gray-600 text-5xl">-</p>
              <p className="text-gray-500 text-sm">
                아직 등록된 회의가 없습니다
              </p>
              <Link
                href="/meetings/new"
                className="inline-block text-blue-400 hover:text-blue-300 text-sm"
              >
                첫 회의를 등록해보세요
              </Link>
            </div>
          )}

          {meetings.map((m) => (
            <Link
              key={m.id}
              href={`/meetings/${m.id}`}
              className="block bg-gray-900 border border-gray-800 hover:border-gray-600 rounded-xl p-5 transition-colors group"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <h3 className="font-semibold text-gray-100 group-hover:text-white truncate">
                    {m.meeting_title}
                  </h3>
                  <div className="flex items-center gap-3 mt-1.5 text-sm text-gray-500">
                    <span>{formatDate(m.start_time)}</span>
                    <span className="text-gray-700">|</span>
                    <span>
                      {formatTime(m.start_time)} - {formatTime(m.end_time)}
                    </span>
                  </div>
                  {m.agenda && (
                    <p className="mt-2 text-sm text-gray-500 truncate">
                      {m.agenda}
                    </p>
                  )}
                </div>
                <div className="flex-shrink-0 text-right">
                  <div className="flex -space-x-1">
                    {m.attendees.slice(0, 3).map((att, i) => (
                      <div
                        key={i}
                        className="w-7 h-7 rounded-full bg-gray-700 border-2 border-gray-900 flex items-center justify-center text-xs text-gray-300"
                        title={att.name}
                      >
                        {att.name[0]}
                      </div>
                    ))}
                    {m.attendees.length > 3 && (
                      <div className="w-7 h-7 rounded-full bg-gray-800 border-2 border-gray-900 flex items-center justify-center text-xs text-gray-400">
                        +{m.attendees.length - 3}
                      </div>
                    )}
                  </div>
                  <p className="text-xs text-gray-600 mt-1">
                    {m.attendees.length}명
                  </p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </main>
  );
}
