"""
fetch_calendar.py
회의 정보를 수집한다.

기본 모드: 사용자가 터미널에서 직접 입력
선택 모드: --from-calendar 플래그로 Outlook Graph API 조회 (회사 보안 정책에 따라 불가할 수 있음)
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


# ── 수동 입력 ────────────────────────────────────────────────────────────────────


def prompt_required(message: str) -> str:
    """빈 값이 올 수 없는 필수 입력을 받는다."""
    while True:
        value = input(message).strip()
        if value:
            return value
        print("  [!] 필수 입력입니다. 다시 입력해주세요.")


def parse_datetime(date_str: str, time_str: str) -> str:
    """날짜(YYYY-MM-DD) + 시간(HH:MM)을 ISO 8601 KST 문자열로 변환한다."""
    dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    dt = dt.replace(tzinfo=KST)
    return dt.isoformat()


def parse_attendees_line(line: str) -> dict | None:
    """'이름,이메일' 형식의 한 줄을 파싱한다."""
    line = line.strip()
    if not line:
        return None

    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 2:
        return None

    name = parts[0]
    email = parts[1]

    # 기본적인 이메일 형식 검증
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return None

    return {"name": name, "email": email}


def collect_manual_input() -> dict:
    """터미널에서 회의 정보를 대화형으로 수집한다."""
    print()
    print("=" * 50)
    print("  회의 정보 입력")
    print("=" * 50)
    print()

    # 1. 회의 제목
    title = prompt_required("  회의 제목: ")

    # 2. 날짜
    today = datetime.now(tz=KST).strftime("%Y-%m-%d")
    while True:
        date_str = input(f"  회의 날짜 (YYYY-MM-DD) [{today}]: ").strip()
        if not date_str:
            date_str = today
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            break
        except ValueError:
            print("  [!] 날짜 형식이 올바르지 않습니다. 예: 2026-05-01")

    # 3. 시작 시간
    while True:
        start_time_str = prompt_required("  시작 시간 (HH:MM, 24시간): ")
        try:
            datetime.strptime(start_time_str, "%H:%M")
            break
        except ValueError:
            print("  [!] 시간 형식이 올바르지 않습니다. 예: 14:00")

    # 4. 종료 시간
    while True:
        end_time_str = prompt_required("  종료 시간 (HH:MM, 24시간): ")
        try:
            datetime.strptime(end_time_str, "%H:%M")
            break
        except ValueError:
            print("  [!] 시간 형식이 올바르지 않습니다. 예: 15:00")

    # 5. 참석자
    print()
    print("  참석자 입력 (한 줄에 한 명, '이름,이메일' 형식)")
    print("  입력 완료 시 빈 줄에서 Enter")
    print("  예: 김민수,minsu.kim@company.com")
    print()

    attendees = []
    idx = 1
    while True:
        line = input(f"  참석자 {idx}: ").strip()
        if not line:
            if attendees:
                break
            print("  [!] 참석자를 1명 이상 입력해주세요.")
            continue

        parsed = parse_attendees_line(line)
        if parsed:
            attendees.append(parsed)
            print(f"       -> {parsed['name']} <{parsed['email']}> 추가됨")
            idx += 1
        else:
            print("  [!] 형식 오류. '이름,이메일' 형식으로 입력해주세요.")
            print("      예: 김민수,minsu.kim@company.com")

    # 6. 안건 (선택)
    print()
    agenda = input("  안건 (선택, Enter로 건너뛰기): ").strip()

    meeting_info = {
        "meeting_title": title,
        "start_time": parse_datetime(date_str, start_time_str),
        "end_time": parse_datetime(date_str, end_time_str),
        "attendees": attendees,
        "agenda": agenda,
    }

    return meeting_info


# ── Outlook Graph API (선택적) ────────────────────────────────────────────────


GRAPH_BASE = "https://graph.microsoft.com/v1.0"
SCOPES = ["https://graph.microsoft.com/.default"]
MAX_RETRIES = 2
RETRY_DELAY = 2


def get_access_token() -> tuple[str, str]:
    """클라이언트 자격 증명으로 Microsoft Graph API 액세스 토큰을 가져온다."""
    try:
        import msal
        import requests as req  # noqa: F811
    except ImportError:
        print("[오류] Graph API 사용에 필요한 패키지가 없습니다: pip install msal requests", file=sys.stderr)
        sys.exit(1)

    from dotenv import load_dotenv
    load_dotenv()

    client_id = os.environ.get("MICROSOFT_CLIENT_ID")
    tenant_id = os.environ.get("MICROSOFT_TENANT_ID")
    client_secret = os.environ.get("MICROSOFT_CLIENT_SECRET")
    user_email = os.environ.get("MICROSOFT_USER_EMAIL")

    missing = [k for k, v in {
        "MICROSOFT_CLIENT_ID": client_id,
        "MICROSOFT_TENANT_ID": tenant_id,
        "MICROSOFT_CLIENT_SECRET": client_secret,
        "MICROSOFT_USER_EMAIL": user_email,
    }.items() if not v]

    if missing:
        print(f"[오류] 환경 변수 누락: {', '.join(missing)}", file=sys.stderr)
        return None, None

    authority = f"https://login.microsoftonline.com/{tenant_id}"
    app = msal.ConfidentialClientApplication(
        client_id,
        authority=authority,
        client_credential=client_secret,
    )
    result = app.acquire_token_for_client(scopes=SCOPES)

    if "access_token" not in result:
        error = result.get("error_description", result.get("error", "알 수 없는 오류"))
        print(f"[오류] 토큰 획득 실패: {error}", file=sys.stderr)
        return None, None

    return result["access_token"], user_email


def fetch_events(token: str, user_email: str, start_dt: datetime, end_dt: datetime) -> list[dict]:
    """지정 시간 범위의 캘린더 이벤트를 가져온다."""
    import requests as req

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Prefer": 'outlook.timezone="Asia/Seoul"',
    }

    url = (
        f"{GRAPH_BASE}/users/{user_email}/calendarView"
        f"?startDateTime={start_dt.isoformat()}&endDateTime={end_dt.isoformat()}"
        f"&$select=subject,start,end,attendees,body&$orderby=start/dateTime"
        f"&$top=10"
    )

    for attempt in range(MAX_RETRIES + 1):
        try:
            resp = req.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            return resp.json().get("value", [])
        except req.exceptions.RequestException as e:
            if attempt < MAX_RETRIES:
                print(f"[경고] API 호출 실패 (시도 {attempt + 1}/{MAX_RETRIES + 1}): {e}", file=sys.stderr)
                time.sleep(RETRY_DELAY * (attempt + 1))
            else:
                print(f"[오류] API 호출 최종 실패: {e}", file=sys.stderr)
                return None

    return []


def parse_event(event: dict) -> dict:
    """Graph API 이벤트 객체를 meeting_info 형식으로 변환한다."""
    attendees = []
    for att in event.get("attendees", []):
        email_info = att.get("emailAddress", {})
        name = email_info.get("name", "")
        email = email_info.get("address", "")
        if email:
            attendees.append({"name": name, "email": email})

    body_content = event.get("body", {}).get("content", "")
    body_type = event.get("body", {}).get("contentType", "text")
    if body_type == "html":
        body_content = re.sub(r"<[^>]+>", "", body_content).strip()
    agenda = body_content[:500] if body_content else ""

    return {
        "meeting_title": event.get("subject", "제목 없음"),
        "start_time": event["start"]["dateTime"],
        "end_time": event["end"]["dateTime"],
        "attendees": attendees,
        "agenda": agenda,
        "calendar_event_id": event.get("id", ""),
    }


def collect_from_calendar(start: str | None, end: str | None) -> dict | None:
    """Outlook 캘린더에서 회의 정보를 가져온다. 실패 시 None 반환."""
    token, user_email = get_access_token()
    if not token:
        return None

    now = datetime.now(tz=KST)
    start_dt = datetime.fromisoformat(start) if start else now - timedelta(minutes=30)
    end_dt = datetime.fromisoformat(end) if end else start_dt + timedelta(hours=8)

    print(f"[정보] 캘린더 조회 범위: {start_dt.isoformat()} ~ {end_dt.isoformat()}")

    events = fetch_events(token, user_email, start_dt, end_dt)
    if not events:
        print("[결과] 조회 범위 내 회의 없음")
        return None

    meeting_info = parse_event(events[0])
    if not meeting_info["attendees"]:
        print("[경고] 캘린더 회의에 참석자 정보가 없습니다.", file=sys.stderr)
        return None

    return meeting_info


# ── JSON 파일 직접 로드 ──────────────────────────────────────────────────────────


def load_from_file(path: str) -> dict | None:
    """기존 JSON 파일에서 회의 정보를 로드한다."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # 최소 검증
        if data.get("meeting_title") and data.get("attendees"):
            return data
        print(f"[경고] {path} 파일에 필수 필드가 부족합니다.", file=sys.stderr)
        return None
    except (FileNotFoundError, json.JSONDecodeError):
        return None


# ── 메인 ──────────────────────────────────────────────────────────────────────


def save_output(meeting_info: dict, output_path: str):
    """meeting_info를 JSON 파일로 저장한다."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(meeting_info, f, ensure_ascii=False, indent=2)

    print()
    print(f"[완료] 회의 정보 저장: {output_path}")
    print(f"  - 제목: {meeting_info['meeting_title']}")
    print(f"  - 일시: {meeting_info['start_time']} ~ {meeting_info['end_time']}")
    print(f"  - 참석자: {len(meeting_info['attendees'])}명")
    for att in meeting_info["attendees"]:
        print(f"    - {att['name']} <{att['email']}>")


def main():
    parser = argparse.ArgumentParser(
        description="회의 정보를 수집합니다 (수동 입력 또는 Outlook 캘린더)."
    )
    parser.add_argument(
        "--from-calendar",
        action="store_true",
        help="Outlook 캘린더에서 자동 조회 (Graph API 필요. 실패 시 수동 입력으로 전환)",
    )
    parser.add_argument(
        "--from-file",
        metavar="PATH",
        help="기존 JSON 파일에서 회의 정보를 로드",
    )
    parser.add_argument("--start", help="캘린더 조회 시작 시간 (ISO 8601)")
    parser.add_argument("--end", help="캘린더 조회 종료 시간 (ISO 8601)")
    parser.add_argument(
        "--output",
        default="output/meeting_info.json",
        help="출력 파일 경로 (기본값: output/meeting_info.json)",
    )
    args = parser.parse_args()

    meeting_info = None

    # 모드 1: 기존 파일 로드
    if args.from_file:
        print(f"[정보] 파일에서 로드: {args.from_file}")
        meeting_info = load_from_file(args.from_file)
        if not meeting_info:
            print("[경고] 파일 로드 실패. 수동 입력으로 전환합니다.")

    # 모드 2: Outlook 캘린더
    if not meeting_info and args.from_calendar:
        print("[정보] Outlook 캘린더에서 회의 정보를 조회합니다...")
        meeting_info = collect_from_calendar(args.start, args.end)
        if not meeting_info:
            print("[경고] 캘린더 조회 실패. 수동 입력으로 전환합니다.")

    # 모드 3 (기본): 수동 입력
    if not meeting_info:
        meeting_info = collect_manual_input()

    save_output(meeting_info, args.output)
    sys.exit(0)


if __name__ == "__main__":
    main()
