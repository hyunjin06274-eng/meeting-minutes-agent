"""
Meeting Minutes SaaS - FastAPI Backend
"""

from dotenv import load_dotenv

load_dotenv()

import json
import os
import smtplib
import uuid
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, field_validator

app = FastAPI(title="Meeting Minutes API", version="0.1.0")

allowed_origins = os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:3001"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)


class Attendee(BaseModel):
    name: str
    email: EmailStr


class MeetingCreate(BaseModel):
    meeting_title: str
    start_time: str
    end_time: str
    attendees: list[Attendee]
    agenda: Optional[str] = ""

    @field_validator("attendees")
    @classmethod
    def at_least_one_attendee(cls, v: list[Attendee]) -> list[Attendee]:
        if len(v) < 1:
            raise ValueError("참석자는 최소 1명 이상이어야 합니다")
        return v


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "meeting-minutes-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/meetings", status_code=201)
async def create_meeting(meeting: MeetingCreate):
    meeting_id = str(uuid.uuid4())[:8]
    data = {
        "id": meeting_id,
        **meeting.model_dump(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    file_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


@app.get("/api/meetings")
async def list_meetings():
    meetings = []
    for fname in os.listdir(DATA_DIR):
        if not fname.endswith(".json"):
            continue
        with open(os.path.join(DATA_DIR, fname), "r", encoding="utf-8") as f:
            meetings.append(json.load(f))
    meetings.sort(key=lambda m: m.get("created_at", ""), reverse=True)
    return meetings


@app.get("/api/meetings/{meeting_id}")
async def get_meeting(meeting_id: str):
    file_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.post("/api/meetings/{meeting_id}/upload-audio", status_code=201)
async def upload_audio(meeting_id: str, file: UploadFile):
    meeting_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    if not os.path.exists(meeting_path):
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다")

    ext = os.path.splitext(file.filename or "audio.webm")[1] or ".webm"
    save_name = f"{meeting_id}{ext}"
    save_path = os.path.join(UPLOADS_DIR, save_name)

    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="빈 파일입니다")

    with open(save_path, "wb") as f:
        f.write(contents)

    return {
        "meeting_id": meeting_id,
        "filename": save_name,
        "size": len(contents),
    }


def _generate_mock_transcript(meeting_id: str) -> dict:
    """API 키가 없을 때 반환할 mock 변환 결과."""
    return {
        "meeting_id": meeting_id,
        "text": (
            "이것은 mock 변환 결과입니다. "
            "실제 Whisper API를 사용하려면 OPENAI_API_KEY 환경변수를 설정하세요.\n\n"
            "김민수: 안녕하세요, 오늘 회의를 시작하겠습니다.\n"
            "이영희: 네, 첫 번째 안건부터 논의하시죠.\n"
            "김민수: 지난주 작업 진행 상황을 공유해주세요.\n"
            "이영희: 프론트엔드 작업은 80% 완료되었습니다.\n"
            "김민수: 좋습니다. 다음 주까지 마무리 부탁드립니다."
        ),
        "segments": [
            {"start": 0.0, "end": 3.5, "text": "안녕하세요, 오늘 회의를 시작하겠습니다."},
            {"start": 3.5, "end": 6.8, "text": "네, 첫 번째 안건부터 논의하시죠."},
            {"start": 7.0, "end": 11.2, "text": "지난주 작업 진행 상황을 공유해주세요."},
            {"start": 11.5, "end": 15.0, "text": "프론트엔드 작업은 80% 완료되었습니다."},
            {"start": 15.3, "end": 19.0, "text": "좋습니다. 다음 주까지 마무리 부탁드립니다."},
        ],
        "language": "ko",
        "duration": 19.0,
        "is_mock": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/meetings/{meeting_id}/transcribe")
async def transcribe_meeting(meeting_id: str):
    """음성 파일을 Whisper API로 변환하거나, API 키가 없으면 mock 응답 반환."""
    # 회의 존재 확인
    meeting_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    if not os.path.exists(meeting_path):
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다")

    # 업로드된 오디오 파일 찾기
    audio_path = None
    for ext in [".webm", ".wav", ".mp3", ".m4a", ".ogg"]:
        candidate = os.path.join(UPLOADS_DIR, f"{meeting_id}{ext}")
        if os.path.exists(candidate):
            audio_path = candidate
            break

    if not audio_path:
        raise HTTPException(status_code=400, detail="업로드된 오디오 파일이 없습니다")

    api_key = os.environ.get("OPENAI_API_KEY", "")

    # API 키가 없으면 mock 응답
    if not api_key:
        transcript = _generate_mock_transcript(meeting_id)
        # 결과 저장
        result_path = os.path.join(DATA_DIR, f"{meeting_id}_transcript.json")
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump(transcript, f, ensure_ascii=False, indent=2)
        return transcript

    # Whisper API 호출
    try:
        async with httpx.AsyncClient(timeout=300) as client:
            with open(audio_path, "rb") as audio_file:
                response = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    files={"file": (os.path.basename(audio_path), audio_file)},
                    data={
                        "model": "whisper-1",
                        "language": "ko",
                        "response_format": "verbose_json",
                    },
                )

        if response.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"Whisper API 오류: {response.status_code} - {response.text}",
            )

        whisper_result = response.json()
        transcript = {
            "meeting_id": meeting_id,
            "text": whisper_result.get("text", ""),
            "segments": whisper_result.get("segments", []),
            "language": whisper_result.get("language", "ko"),
            "duration": whisper_result.get("duration", 0),
            "is_mock": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        # 결과 저장
        result_path = os.path.join(DATA_DIR, f"{meeting_id}_transcript.json")
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump(transcript, f, ensure_ascii=False, indent=2)

        return transcript

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Whisper API 요청 시간 초과")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Whisper API 연결 실패: {str(e)}")


@app.get("/api/meetings/{meeting_id}/transcript")
async def get_transcript(meeting_id: str):
    """저장된 변환 결과 조회."""
    result_path = os.path.join(DATA_DIR, f"{meeting_id}_transcript.json")
    if not os.path.exists(result_path):
        raise HTTPException(status_code=404, detail="변환 결과가 없습니다")
    with open(result_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _generate_mock_minutes(meeting_id: str, meeting_info: dict) -> dict:
    """API 키가 없을 때 반환할 mock 회의록."""
    title = meeting_info.get("meeting_title", "회의")
    attendees = meeting_info.get("attendees", [])
    attendee_names = ", ".join(a["name"] for a in attendees) if attendees else "참석자 없음"
    date = meeting_info.get("start_time", "")[:10]

    minutes_md = f"""# {title}

**일시:** {meeting_info.get("start_time", "")} ~ {meeting_info.get("end_time", "")}
**참석자:** {attendee_names}

---

## 1. 논의 사항

### 1-1. 프로젝트 진행 현황
- 프론트엔드 작업 80% 완료 보고
- 백엔드 API 개발 진행 중

### 1-2. 일정 조율
- 다음 주까지 프론트엔드 마무리 목표
- QA 일정은 추후 논의 예정

## 2. 결정 사항
- 프론트엔드 작업을 다음 주까지 완료하기로 결정
- 매주 월요일 진행 상황 공유 회의 진행

## 3. 기타
- 이것은 mock 회의록입니다. 실제 LLM API를 사용하려면 OPENAI_API_KEY 환경변수를 설정하세요.
"""

    first_attendee = attendees[0] if attendees else {"name": "미정", "email": ""}
    action_items = [
        {
            "id": "AI-001",
            "task": "프론트엔드 작업 마무리",
            "assignee": first_attendee["name"],
            "assignee_email": first_attendee.get("email", ""),
            "deadline": "다음 주 금요일",
            "deadline_source": "inferred",
            "priority": "높음",
        },
        {
            "id": "AI-002",
            "task": "QA 일정 수립 및 공유",
            "assignee": "미정",
            "assignee_email": "",
            "deadline": "미정",
            "deadline_source": "inferred",
            "priority": "중간",
        },
    ]

    return {
        "meeting_id": meeting_id,
        "minutes_md": minutes_md,
        "action_items": action_items,
        "is_mock": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


MINUTES_SYSTEM_PROMPT = """당신은 전문 회의록 작성자입니다. 회의 트랜스크립트를 분석하여 구조화된 회의록과 Action Item을 생성합니다.

반드시 아래 두 가지를 JSON으로 반환하세요:
{
  "minutes_md": "마크다운 형식 회의록 (# 제목, ## 논의사항, ## 결정사항 포함)",
  "action_items": [
    {
      "id": "AI-001",
      "task": "할 일 설명",
      "assignee": "담당자 이름",
      "assignee_email": "담당자 이메일 (알 수 없으면 빈 문자열)",
      "deadline": "기한",
      "deadline_source": "explicit 또는 inferred",
      "priority": "높음/중간/낮음"
    }
  ]
}

회의록은 한국어로 작성하세요. JSON만 반환하고 다른 텍스트는 포함하지 마세요."""


@app.post("/api/meetings/{meeting_id}/generate-minutes")
async def generate_minutes(meeting_id: str):
    """트랜스크립트로부터 회의록과 Action Item을 생성."""
    # 회의 존재 확인
    meeting_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    if not os.path.exists(meeting_path):
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다")

    with open(meeting_path, "r", encoding="utf-8") as f:
        meeting_info = json.load(f)

    # 트랜스크립트 확인
    transcript_path = os.path.join(DATA_DIR, f"{meeting_id}_transcript.json")
    if not os.path.exists(transcript_path):
        raise HTTPException(status_code=400, detail="음성 변환 결과가 없습니다. 먼저 음성 변환을 실행하세요.")

    with open(transcript_path, "r", encoding="utf-8") as f:
        transcript = json.load(f)

    api_key = os.environ.get("OPENAI_API_KEY", "")

    # API 키가 없으면 mock 응답
    if not api_key:
        result = _generate_mock_minutes(meeting_id, meeting_info)
        _save_minutes(meeting_id, result)
        return result

    # LLM API 호출
    attendees_str = ", ".join(
        f"{a['name']} ({a['email']})" for a in meeting_info.get("attendees", [])
    )
    user_prompt = f"""회의 정보:
- 제목: {meeting_info.get("meeting_title", "")}
- 일시: {meeting_info.get("start_time", "")} ~ {meeting_info.get("end_time", "")}
- 참석자: {attendees_str}
- 안건: {meeting_info.get("agenda", "없음")}

트랜스크립트:
{transcript.get("text", "")}"""

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": MINUTES_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"},
                },
            )

        if response.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"LLM API 오류: {response.status_code} - {response.text}",
            )

        llm_result = response.json()
        content = llm_result["choices"][0]["message"]["content"]
        parsed = json.loads(content)

        result = {
            "meeting_id": meeting_id,
            "minutes_md": parsed.get("minutes_md", ""),
            "action_items": parsed.get("action_items", []),
            "is_mock": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        _save_minutes(meeting_id, result)
        return result

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="LLM API 요청 시간 초과")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"LLM API 연결 실패: {str(e)}")
    except (json.JSONDecodeError, KeyError) as e:
        raise HTTPException(status_code=502, detail=f"LLM 응답 파싱 실패: {str(e)}")


def _save_minutes(meeting_id: str, result: dict):
    """회의록과 Action Items를 파일로 저장."""
    # 회의록 마크다운 저장
    md_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(result["minutes_md"])

    # Action Items JSON 저장
    ai_path = os.path.join(DATA_DIR, f"{meeting_id}_action_items.json")
    with open(ai_path, "w", encoding="utf-8") as f:
        json.dump(result["action_items"], f, ensure_ascii=False, indent=2)

    # 전체 결과 저장
    full_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    with open(full_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


@app.get("/api/meetings/{meeting_id}/minutes")
async def get_minutes(meeting_id: str):
    """저장된 회의록 조회."""
    result_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    if not os.path.exists(result_path):
        raise HTTPException(status_code=404, detail="회의록이 없습니다")
    with open(result_path, "r", encoding="utf-8") as f:
        return json.load(f)


class ActionItemUpdate(BaseModel):
    id: str
    task: str
    assignee: str
    assignee_email: str = ""
    deadline: str
    deadline_source: str = "explicit"
    priority: str


class MinutesUpdate(BaseModel):
    minutes_md: str
    action_items: list[ActionItemUpdate]


@app.put("/api/meetings/{meeting_id}/minutes")
async def update_minutes(meeting_id: str, body: MinutesUpdate):
    """회의록과 Action Items 수정."""
    result_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    if not os.path.exists(result_path):
        raise HTTPException(status_code=404, detail="회의록이 없습니다")

    with open(result_path, "r", encoding="utf-8") as f:
        existing = json.load(f)

    if existing.get("approved"):
        raise HTTPException(status_code=403, detail="승인된 회의록은 수정할 수 없습니다")

    existing["minutes_md"] = body.minutes_md
    existing["action_items"] = [ai.model_dump() for ai in body.action_items]
    existing["updated_at"] = datetime.now(timezone.utc).isoformat()

    _save_minutes(meeting_id, existing)
    return existing


@app.post("/api/meetings/{meeting_id}/approve")
async def approve_minutes(meeting_id: str):
    """회의록 승인 — 이후 편집 잠금."""
    result_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    if not os.path.exists(result_path):
        raise HTTPException(status_code=404, detail="회의록이 없습니다")

    with open(result_path, "r", encoding="utf-8") as f:
        existing = json.load(f)

    if existing.get("approved"):
        raise HTTPException(status_code=400, detail="이미 승인된 회의록입니다")

    existing["approved"] = True
    existing["approved_at"] = datetime.now(timezone.utc).isoformat()

    full_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    with open(full_path, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)

    return existing


def _build_email_body(
    attendee_name: str,
    attendee_email: str,
    meeting_info: dict,
    minutes_result: dict,
) -> str:
    """참석자별 개인화 메일 본문 생성."""
    title = meeting_info.get("meeting_title", "회의")

    # 해당 참석자의 Action Items 추출
    my_items = [
        ai for ai in minutes_result.get("action_items", [])
        if ai.get("assignee_email") == attendee_email
        or ai.get("assignee") == attendee_name
    ]

    lines = [f"{attendee_name}님,", "", "안녕하세요.", ""]

    if my_items:
        lines.append("■ 본인 Action Items:")
        for ai in my_items:
            lines.append(
                f"  - {ai['task']} | 기한: {ai.get('deadline', '미정')} | "
                f"우선순위: {ai.get('priority', '중간')}"
            )
        lines.append("")

    # 회의록에서 핵심 요약 추출
    md = minutes_result.get("minutes_md", "")
    summary_lines = []
    for line in md.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- ") and len(summary_lines) < 3:
            summary_lines.append(stripped)

    lines.append("■ 전체 회의 요약:")
    if summary_lines:
        for sl in summary_lines:
            lines.append(f"  {sl}")
    else:
        lines.append(f"  {title} 회의가 진행되었습니다.")
    lines.append("")
    lines.append("■ 전체 회의록은 별도 첨부 또는 시스템에서 확인해주세요.")
    lines.append("")
    lines.append("감사합니다.")

    return "\n".join(lines)


@app.post("/api/meetings/{meeting_id}/email-preview")
async def email_preview(meeting_id: str):
    """발송 전 참석자별 메일 미리보기 생성."""
    meeting_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    if not os.path.exists(meeting_path):
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다")

    result_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    if not os.path.exists(result_path):
        raise HTTPException(status_code=400, detail="회의록이 없습니다")

    with open(meeting_path, "r", encoding="utf-8") as f:
        meeting_info = json.load(f)

    with open(result_path, "r", encoding="utf-8") as f:
        minutes_result = json.load(f)

    if not minutes_result.get("approved"):
        raise HTTPException(status_code=400, detail="회의록을 먼저 승인해주세요")

    title = meeting_info.get("meeting_title", "회의")
    date = meeting_info.get("start_time", "")[:10]
    subject = f"[회의록] {title} - {date}"

    emails = []
    for att in meeting_info.get("attendees", []):
        body = _build_email_body(att["name"], att["email"], meeting_info, minutes_result)
        emails.append({
            "to_name": att["name"],
            "to_email": att["email"],
            "subject": subject,
            "body": body,
        })

    return {
        "meeting_id": meeting_id,
        "meeting_title": title,
        "date": date,
        "emails": emails,
    }


@app.post("/api/meetings/{meeting_id}/send-emails")
async def send_emails(meeting_id: str):
    """참석자별 개인화 메일 발송. SMTP 미설정 시 mock 모드."""
    meeting_path = os.path.join(DATA_DIR, f"{meeting_id}.json")
    if not os.path.exists(meeting_path):
        raise HTTPException(status_code=404, detail="회의를 찾을 수 없습니다")

    result_path = os.path.join(DATA_DIR, f"{meeting_id}_minutes_result.json")
    if not os.path.exists(result_path):
        raise HTTPException(status_code=400, detail="회의록이 없습니다")

    with open(meeting_path, "r", encoding="utf-8") as f:
        meeting_info = json.load(f)

    with open(result_path, "r", encoding="utf-8") as f:
        minutes_result = json.load(f)

    if not minutes_result.get("approved"):
        raise HTTPException(status_code=400, detail="회의록을 먼저 승인해주세요")

    title = meeting_info.get("meeting_title", "회의")
    date = meeting_info.get("start_time", "")[:10]
    subject = f"[회의록] {title} - {date}"

    smtp_host = os.environ.get("SMTP_HOST", "")
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", "")
    smtp_pass = os.environ.get("SMTP_PASS", "")
    smtp_from = os.environ.get("SMTP_FROM", smtp_user)
    is_mock = not (smtp_host and smtp_user and smtp_pass)

    results = []

    for att in meeting_info.get("attendees", []):
        body = _build_email_body(att["name"], att["email"], meeting_info, minutes_result)
        entry = {
            "to_name": att["name"],
            "to_email": att["email"],
            "subject": subject,
            "status": "pending",
            "is_mock": is_mock,
        }

        if is_mock:
            entry["status"] = "mock_sent"
            entry["message"] = "SMTP 미설정 — mock 발송 완료"
            results.append(entry)
            continue

        try:
            msg = MIMEMultipart()
            msg["From"] = smtp_from
            msg["To"] = att["email"]
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)

            entry["status"] = "sent"
        except Exception as e:
            entry["status"] = "failed"
            entry["error"] = str(e)

        results.append(entry)

    # 발송 로그 저장
    email_log = {
        "meeting_id": meeting_id,
        "is_mock": is_mock,
        "sent_at": datetime.now(timezone.utc).isoformat(),
        "results": results,
    }
    log_path = os.path.join(DATA_DIR, f"{meeting_id}_email_log.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(email_log, f, ensure_ascii=False, indent=2)

    return email_log


@app.get("/api/meetings/{meeting_id}/email-log")
async def get_email_log(meeting_id: str):
    """메일 발송 로그 조회."""
    log_path = os.path.join(DATA_DIR, f"{meeting_id}_email_log.json")
    if not os.path.exists(log_path):
        raise HTTPException(status_code=404, detail="발송 기록이 없습니다")
    with open(log_path, "r", encoding="utf-8") as f:
        return json.load(f)
