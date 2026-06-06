"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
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

type Segment = {
  start: number;
  end: number;
  text: string;
};

type Transcript = {
  meeting_id: string;
  text: string;
  segments: Segment[];
  language: string;
  duration: number;
  is_mock: boolean;
  created_at: string;
};

type ActionItem = {
  id: string;
  task: string;
  assignee: string;
  assignee_email: string;
  deadline: string;
  deadline_source: string;
  priority: string;
};

type Minutes = {
  meeting_id: string;
  minutes_md: string;
  action_items: ActionItem[];
  is_mock: boolean;
  approved?: boolean;
  approved_at?: string;
  created_at: string;
};

type EmailPreview = {
  to_name: string;
  to_email: string;
  subject: string;
  body: string;
};

type EmailResult = {
  to_name: string;
  to_email: string;
  subject: string;
  status: string;
  is_mock: boolean;
  message?: string;
  error?: string;
};

type EmailLog = {
  meeting_id: string;
  is_mock: boolean;
  sent_at: string;
  results: EmailResult[];
};

export default function MeetingDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [transcribing, setTranscribing] = useState(false);
  const [transcribeError, setTranscribeError] = useState<string | null>(null);
  const [minutes, setMinutes] = useState<Minutes | null>(null);
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [editMd, setEditMd] = useState("");
  const [editItems, setEditItems] = useState<ActionItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [approving, setApproving] = useState(false);
  const [emailPreviews, setEmailPreviews] = useState<EmailPreview[] | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [emailLog, setEmailLog] = useState<EmailLog | null>(null);
  const [sending, setSending] = useState(false);
  const [emailError, setEmailError] = useState<string | null>(null);

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  useEffect(() => {
    const fetchMeeting = async () => {
      try {
        const res = await fetch(`${apiUrl}/api/meetings/${id}`);
        if (!res.ok) {
          throw new Error(
            res.status === 404 ? "회의를 찾을 수 없습니다" : `HTTP ${res.status}`
          );
        }
        setMeeting(await res.json());
      } catch (e) {
        setError(e instanceof Error ? e.message : "알 수 없는 오류");
      } finally {
        setLoading(false);
      }
    };
    fetchMeeting();

    // 기존 변환 결과 있으면 불러오기
    fetch(`${apiUrl}/api/meetings/${id}/transcript`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => { if (data) setTranscript(data); })
      .catch(() => {});

    // 기존 회의록 있으면 불러오기
    fetch(`${apiUrl}/api/meetings/${id}/minutes`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => { if (data) setMinutes(data); })
      .catch(() => {});

    // 기존 메일 발송 로그 있으면 불러오기
    fetch(`${apiUrl}/api/meetings/${id}/email-log`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => { if (data) setEmailLog(data); })
      .catch(() => {});
  }, [id, apiUrl]);

  const handleTranscribe = async () => {
    setTranscribing(true);
    setTranscribeError(null);
    try {
      const res = await fetch(`${apiUrl}/api/meetings/${id}/transcribe`, {
        method: "POST",
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      setTranscript(await res.json());
    } catch (e) {
      setTranscribeError(e instanceof Error ? e.message : "변환 실패");
    } finally {
      setTranscribing(false);
    }
  };

  const handleGenerateMinutes = async () => {
    setGenerating(true);
    setGenerateError(null);
    try {
      const res = await fetch(`${apiUrl}/api/meetings/${id}/generate-minutes`, {
        method: "POST",
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      setMinutes(await res.json());
    } catch (e) {
      setGenerateError(e instanceof Error ? e.message : "회의록 생성 실패");
    } finally {
      setGenerating(false);
    }
  };

  const startEditing = () => {
    if (!minutes) return;
    setEditMd(minutes.minutes_md);
    setEditItems(minutes.action_items.map((ai) => ({ ...ai })));
    setEditing(true);
  };

  const cancelEditing = () => {
    setEditing(false);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const res = await fetch(`${apiUrl}/api/meetings/${id}/minutes`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ minutes_md: editMd, action_items: editItems }),
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      setMinutes(await res.json());
      setEditing(false);
    } catch (e) {
      setGenerateError(e instanceof Error ? e.message : "저장 실패");
    } finally {
      setSaving(false);
    }
  };

  const handleApprove = async () => {
    if (!confirm("승인하면 더 이상 편집할 수 없습니다. 승인하시겠습니까?")) return;
    setApproving(true);
    try {
      const res = await fetch(`${apiUrl}/api/meetings/${id}/approve`, {
        method: "POST",
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      setMinutes(await res.json());
      setEditing(false);
    } catch (e) {
      setGenerateError(e instanceof Error ? e.message : "승인 실패");
    } finally {
      setApproving(false);
    }
  };

  const updateItem = (index: number, field: keyof ActionItem, value: string) => {
    setEditItems((prev) =>
      prev.map((item, i) => (i === index ? { ...item, [field]: value } : item))
    );
  };

  const addItem = () => {
    const newId = `AI-${String(editItems.length + 1).padStart(3, "0")}`;
    setEditItems((prev) => [
      ...prev,
      {
        id: newId,
        task: "",
        assignee: "",
        assignee_email: "",
        deadline: "",
        deadline_source: "explicit",
        priority: "중간",
      },
    ]);
  };

  const removeItem = (index: number) => {
    setEditItems((prev) => prev.filter((_, i) => i !== index));
  };

  const handleEmailPreview = async () => {
    setLoadingPreview(true);
    setEmailError(null);
    try {
      const res = await fetch(`${apiUrl}/api/meetings/${id}/email-preview`, {
        method: "POST",
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      const data = await res.json();
      setEmailPreviews(data.emails);
    } catch (e) {
      setEmailError(e instanceof Error ? e.message : "미리보기 실패");
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleSendEmails = async () => {
    if (!confirm("메일을 발송하시겠습니까?")) return;
    setSending(true);
    setEmailError(null);
    try {
      const res = await fetch(`${apiUrl}/api/meetings/${id}/send-emails`, {
        method: "POST",
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || `HTTP ${res.status}`);
      }
      const log = await res.json();
      setEmailLog(log);
      setEmailPreviews(null);
    } catch (e) {
      setEmailError(e instanceof Error ? e.message : "발송 실패");
    } finally {
      setSending(false);
    }
  };

  const formatSeconds = (s: number) => {
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m.toString().padStart(2, "0")}:${sec.toString().padStart(2, "0")}`;
  };

  const formatDateTime = (dt: string) => {
    try {
      return new Date(dt).toLocaleString("ko-KR");
    } catch {
      return dt;
    }
  };

  if (loading) {
    return (
      <main className="flex items-center justify-center min-h-screen">
        <p className="text-gray-400">로딩 중...</p>
      </main>
    );
  }

  if (error) {
    return (
      <main className="flex items-center justify-center min-h-screen p-8">
        <div className="text-center space-y-4">
          <p className="text-red-400">{error}</p>
          <Link
            href="/meetings/new"
            className="text-blue-400 hover:text-blue-300 text-sm"
          >
            새 회의 등록으로 이동
          </Link>
        </div>
      </main>
    );
  }

  if (!meeting) return null;

  return (
    <main className="flex items-center justify-center min-h-screen p-8">
      <div className="w-full max-w-lg space-y-6">
        <h1 className="text-2xl font-bold text-center">
          {meeting.meeting_title}
        </h1>

        <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 space-y-4">
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <p className="text-gray-500">시작</p>
              <p>{formatDateTime(meeting.start_time)}</p>
            </div>
            <div>
              <p className="text-gray-500">종료</p>
              <p>{formatDateTime(meeting.end_time)}</p>
            </div>
          </div>

          {meeting.agenda && (
            <div>
              <p className="text-gray-500 text-sm mb-1">안건</p>
              <p className="text-sm">{meeting.agenda}</p>
            </div>
          )}

          <div>
            <p className="text-gray-500 text-sm mb-2">
              참석자 ({meeting.attendees.length}명)
            </p>
            <ul className="space-y-1">
              {meeting.attendees.map((att, i) => (
                <li key={i} className="text-sm flex justify-between">
                  <span>{att.name}</span>
                  <span className="text-gray-400">{att.email}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="text-xs text-gray-600 pt-2 border-t border-gray-800">
            ID: {meeting.id} | 생성: {formatDateTime(meeting.created_at)}
          </div>
        </div>

        <div className="flex justify-center gap-4">
          <Link
            href={`/meetings/${meeting.id}/record`}
            className="px-5 py-2.5 bg-red-600 hover:bg-red-500 rounded-lg text-sm font-medium transition-colors"
          >
            녹음 시작
          </Link>
          <button
            onClick={handleTranscribe}
            disabled={transcribing}
            className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-500 disabled:bg-indigo-800 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors cursor-pointer"
          >
            {transcribing ? "변환 중..." : "음성 변환"}
          </button>
          <button
            onClick={handleGenerateMinutes}
            disabled={generating || !transcript}
            title={!transcript ? "먼저 음성 변환을 실행하세요" : ""}
            className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:bg-emerald-800 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-colors cursor-pointer"
          >
            {generating ? "생성 중..." : "회의록 생성"}
          </button>
          <Link
            href="/meetings/new"
            className="px-5 py-2.5 bg-gray-800 hover:bg-gray-700 rounded-lg text-sm transition-colors"
          >
            새 회의 등록
          </Link>
          <Link
            href="/"
            className="px-5 py-2.5 bg-gray-800 hover:bg-gray-700 rounded-lg text-sm transition-colors"
          >
            목록으로
          </Link>
        </div>

        {transcribeError && (
          <div className="bg-red-900/50 border border-red-700 rounded-lg p-3 text-red-300 text-sm">
            {transcribeError}
          </div>
        )}

        {transcript && (
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">변환 결과</h2>
              <div className="flex items-center gap-2">
                {transcript.is_mock && (
                  <span className="text-xs bg-yellow-900/50 text-yellow-400 border border-yellow-700 px-2 py-0.5 rounded">
                    Mock
                  </span>
                )}
                <span className="text-xs text-gray-500">
                  {transcript.language} | {formatSeconds(transcript.duration)}
                </span>
              </div>
            </div>

            <div className="bg-gray-950 rounded-lg p-4 max-h-64 overflow-y-auto">
              <p className="text-sm whitespace-pre-wrap leading-relaxed">
                {transcript.text}
              </p>
            </div>

            {transcript.segments.length > 0 && (
              <details className="group">
                <summary className="text-sm text-gray-400 cursor-pointer hover:text-gray-300">
                  타임라인 보기 ({transcript.segments.length}개 구간)
                </summary>
                <ul className="mt-3 space-y-1.5 max-h-48 overflow-y-auto">
                  {transcript.segments.map((seg, i) => (
                    <li
                      key={i}
                      className="flex gap-3 text-sm"
                    >
                      <span className="text-gray-500 font-mono text-xs shrink-0 pt-0.5">
                        {formatSeconds(seg.start)}
                      </span>
                      <span className="text-gray-300">{seg.text}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        )}

        {generateError && (
          <div className="bg-red-900/50 border border-red-700 rounded-lg p-3 text-red-300 text-sm">
            {generateError}
          </div>
        )}

        {minutes && (
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">회의록</h2>
              <div className="flex items-center gap-2">
                {minutes.approved && (
                  <span className="text-xs bg-green-900/50 text-green-400 border border-green-700 px-2 py-0.5 rounded">
                    승인됨
                  </span>
                )}
                {minutes.is_mock && (
                  <span className="text-xs bg-yellow-900/50 text-yellow-400 border border-yellow-700 px-2 py-0.5 rounded">
                    Mock
                  </span>
                )}
              </div>
            </div>

            {editing ? (
              <textarea
                value={editMd}
                onChange={(e) => setEditMd(e.target.value)}
                className="w-full bg-gray-950 border border-gray-700 rounded-lg p-4 text-sm font-mono leading-relaxed resize-y min-h-[200px] focus:outline-none focus:border-indigo-500"
                rows={12}
              />
            ) : (
              <div className="bg-gray-950 rounded-lg p-4 max-h-80 overflow-y-auto">
                <div className="text-sm whitespace-pre-wrap leading-relaxed prose prose-invert prose-sm max-w-none">
                  {minutes.minutes_md}
                </div>
              </div>
            )}

            <div>
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold">
                  Action Items ({editing ? editItems.length : minutes.action_items.length})
                </h3>
                {editing && (
                  <button
                    onClick={addItem}
                    className="text-xs bg-gray-800 hover:bg-gray-700 px-3 py-1 rounded transition-colors cursor-pointer"
                  >
                    + 추가
                  </button>
                )}
              </div>

              {editing ? (
                <div className="space-y-3">
                  {editItems.map((item, i) => (
                    <div
                      key={i}
                      className="bg-gray-950 border border-gray-800 rounded-lg p-3 space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs text-gray-500">{item.id}</span>
                        <button
                          onClick={() => removeItem(i)}
                          className="text-red-400 hover:text-red-300 text-xs cursor-pointer"
                        >
                          삭제
                        </button>
                      </div>
                      <input
                        value={item.task}
                        onChange={(e) => updateItem(i, "task", e.target.value)}
                        placeholder="할 일"
                        className="w-full bg-gray-900 border border-gray-700 rounded px-2 py-1.5 text-sm focus:outline-none focus:border-indigo-500"
                      />
                      <div className="grid grid-cols-3 gap-2">
                        <input
                          value={item.assignee}
                          onChange={(e) => updateItem(i, "assignee", e.target.value)}
                          placeholder="담당자"
                          className="bg-gray-900 border border-gray-700 rounded px-2 py-1.5 text-sm focus:outline-none focus:border-indigo-500"
                        />
                        <input
                          value={item.deadline}
                          onChange={(e) => updateItem(i, "deadline", e.target.value)}
                          placeholder="기한"
                          className="bg-gray-900 border border-gray-700 rounded px-2 py-1.5 text-sm focus:outline-none focus:border-indigo-500"
                        />
                        <select
                          value={item.priority}
                          onChange={(e) => updateItem(i, "priority", e.target.value)}
                          className="bg-gray-900 border border-gray-700 rounded px-2 py-1.5 text-sm focus:outline-none focus:border-indigo-500"
                        >
                          <option value="높음">높음</option>
                          <option value="중간">중간</option>
                          <option value="낮음">낮음</option>
                        </select>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                minutes.action_items.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-gray-400 text-left border-b border-gray-800">
                          <th className="pb-2 pr-3">ID</th>
                          <th className="pb-2 pr-3">할 일</th>
                          <th className="pb-2 pr-3">담당자</th>
                          <th className="pb-2 pr-3">기한</th>
                          <th className="pb-2">우선순위</th>
                        </tr>
                      </thead>
                      <tbody>
                        {minutes.action_items.map((item) => (
                          <tr
                            key={item.id}
                            className="border-b border-gray-800/50"
                          >
                            <td className="py-2 pr-3 font-mono text-xs text-gray-500">
                              {item.id}
                            </td>
                            <td className="py-2 pr-3">{item.task}</td>
                            <td className="py-2 pr-3">
                              {item.assignee === "미정" ? (
                                <span className="text-yellow-400">미정</span>
                              ) : (
                                item.assignee
                              )}
                            </td>
                            <td className="py-2 pr-3 text-gray-400">
                              {item.deadline_source === "inferred" && (
                                <span title="추정된 기한">* </span>
                              )}
                              {item.deadline}
                            </td>
                            <td className="py-2">
                              <span
                                className={`px-2 py-0.5 rounded text-xs ${
                                  item.priority === "높음"
                                    ? "bg-red-900/50 text-red-300"
                                    : item.priority === "중간"
                                      ? "bg-yellow-900/50 text-yellow-300"
                                      : "bg-gray-800 text-gray-400"
                                }`}
                              >
                                {item.priority}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              )}
            </div>

            {!minutes.approved && (
              <div className="flex justify-end gap-3 pt-2 border-t border-gray-800">
                {editing ? (
                  <>
                    <button
                      onClick={cancelEditing}
                      className="px-4 py-2 bg-gray-800 hover:bg-gray-700 rounded-lg text-sm transition-colors cursor-pointer"
                    >
                      취소
                    </button>
                    <button
                      onClick={handleSave}
                      disabled={saving}
                      className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:bg-indigo-800 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                    >
                      {saving ? "저장 중..." : "저장"}
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      onClick={startEditing}
                      className="px-4 py-2 bg-gray-800 hover:bg-gray-700 rounded-lg text-sm transition-colors cursor-pointer"
                    >
                      편집
                    </button>
                    <button
                      onClick={handleApprove}
                      disabled={approving}
                      className="px-4 py-2 bg-green-600 hover:bg-green-500 disabled:bg-green-800 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                    >
                      {approving ? "승인 중..." : "승인"}
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        )}
        {minutes?.approved && !emailLog && (
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 space-y-4">
            <h2 className="text-lg font-semibold">메일 발송</h2>

            {emailError && (
              <div className="bg-red-900/50 border border-red-700 rounded-lg p-3 text-red-300 text-sm">
                {emailError}
              </div>
            )}

            {!emailPreviews ? (
              <div className="flex justify-center">
                <button
                  onClick={handleEmailPreview}
                  disabled={loadingPreview}
                  className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-800 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                >
                  {loadingPreview ? "미리보기 생성 중..." : "메일 미리보기"}
                </button>
              </div>
            ) : (
              <>
                <div className="space-y-3">
                  {emailPreviews.map((email, i) => (
                    <details key={i} className="group">
                      <summary className="cursor-pointer bg-gray-950 rounded-lg px-4 py-3 text-sm flex justify-between items-center hover:bg-gray-950/80">
                        <span>
                          <span className="font-medium">{email.to_name}</span>
                          <span className="text-gray-500 ml-2">{email.to_email}</span>
                        </span>
                      </summary>
                      <div className="bg-gray-950 rounded-b-lg px-4 pb-3 -mt-1 border-t border-gray-800">
                        <p className="text-xs text-gray-500 pt-2 mb-2">
                          제목: {email.subject}
                        </p>
                        <pre className="text-sm whitespace-pre-wrap text-gray-300 leading-relaxed">
                          {email.body}
                        </pre>
                      </div>
                    </details>
                  ))}
                </div>

                <div className="flex justify-end gap-3 pt-2 border-t border-gray-800">
                  <button
                    onClick={() => setEmailPreviews(null)}
                    className="px-4 py-2 bg-gray-800 hover:bg-gray-700 rounded-lg text-sm transition-colors cursor-pointer"
                  >
                    취소
                  </button>
                  <button
                    onClick={handleSendEmails}
                    disabled={sending}
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-800 rounded-lg text-sm font-medium transition-colors cursor-pointer"
                  >
                    {sending ? "발송 중..." : `${emailPreviews.length}명에게 발송`}
                  </button>
                </div>
              </>
            )}
          </div>
        )}

        {emailLog && (
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">발송 결과</h2>
              <div className="flex items-center gap-2">
                {emailLog.is_mock && (
                  <span className="text-xs bg-yellow-900/50 text-yellow-400 border border-yellow-700 px-2 py-0.5 rounded">
                    Mock
                  </span>
                )}
                <span className="text-xs text-gray-500">
                  {new Date(emailLog.sent_at).toLocaleString("ko-KR")}
                </span>
              </div>
            </div>

            <div className="space-y-2">
              {emailLog.results.map((r, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between bg-gray-950 rounded-lg px-4 py-2.5 text-sm"
                >
                  <div>
                    <span className="font-medium">{r.to_name}</span>
                    <span className="text-gray-500 ml-2">{r.to_email}</span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-xs ${
                      r.status === "sent" || r.status === "mock_sent"
                        ? "bg-green-900/50 text-green-400"
                        : "bg-red-900/50 text-red-400"
                    }`}
                  >
                    {r.status === "sent"
                      ? "발송 완료"
                      : r.status === "mock_sent"
                        ? "Mock 발송"
                        : `실패: ${r.error || ""}`}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </main>
  );
}
