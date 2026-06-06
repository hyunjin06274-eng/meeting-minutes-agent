"""
send_mail.py
Microsoft Graph API를 통해 Outlook으로 참석자별 메일을 발송한다.
"""

import argparse
import base64
import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta

import msal
import requests
from dotenv import load_dotenv

load_dotenv()

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
SCOPES = ["https://graph.microsoft.com/.default"]
MAX_RETRIES = 2
RETRY_DELAY = 2  # seconds
KST = timezone(timedelta(hours=9))


# ── 인증 ──────────────────────────────────────────────────────────────────────

def get_access_token() -> tuple[str, str]:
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
        sys.exit(1)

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
        sys.exit(1)

    return result["access_token"], user_email


# ── 첨부 파일 ─────────────────────────────────────────────────────────────────

def encode_attachment(file_path: str) -> dict | None:
    """파일을 Base64 인코딩하여 Graph API 첨부 파일 형식으로 반환한다."""
    if not file_path or not os.path.exists(file_path):
        return None

    with open(file_path, "rb") as f:
        content = base64.b64encode(f.read()).decode("utf-8")

    filename = os.path.basename(file_path)
    # .md 파일은 text/plain으로 발송
    content_type = "text/plain" if file_path.endswith(".md") else "application/octet-stream"

    return {
        "@odata.type": "#microsoft.graph.fileAttachment",
        "name": filename,
        "contentType": content_type,
        "contentBytes": content,
    }


# ── 메일 발송 ─────────────────────────────────────────────────────────────────

def send_single_email(
    token: str,
    sender_email: str,
    to_name: str,
    to_email: str,
    subject: str,
    body: str,
    attachment: dict | None,
) -> tuple[bool, str]:
    """단일 메일을 발송하고 (성공 여부, 오류 메시지)를 반환한다."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    message = {
        "subject": subject,
        "body": {
            "contentType": "Text",
            "content": body,
        },
        "toRecipients": [
            {
                "emailAddress": {
                    "name": to_name,
                    "address": to_email,
                }
            }
        ],
    }

    if attachment:
        message["attachments"] = [attachment]

    payload = {"message": message, "saveToSentItems": True}

    url = f"{GRAPH_BASE}/users/{sender_email}/sendMail"

    for attempt in range(MAX_RETRIES + 1):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=15)
            if resp.status_code == 202:
                return True, ""
            else:
                error_msg = resp.text[:200]
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                else:
                    return False, error_msg
        except requests.exceptions.RequestException as e:
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * (attempt + 1))
            else:
                return False, str(e)

    return False, "최대 재시도 횟수 초과"


# ── 메인 ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="mail_payload.json을 읽어 Outlook으로 메일을 발송합니다.")
    parser.add_argument("--payload", required=True, help="mail_payload.json 경로")
    parser.add_argument("--log-output", default="/output/email_log.json", help="로그 출력 경로")
    args = parser.parse_args()

    if not os.path.exists(args.payload):
        print(f"[오류] 페이로드 파일을 찾을 수 없습니다: {args.payload}", file=sys.stderr)
        sys.exit(1)

    with open(args.payload, "r", encoding="utf-8") as f:
        payload = json.load(f)

    emails = payload.get("emails", [])
    if not emails:
        print("[오류] 발송할 메일이 없습니다.", file=sys.stderr)
        sys.exit(1)

    token, sender_email = get_access_token()

    # 회의록 첨부 파일 인코딩
    minutes_file = payload.get("minutes_file")
    attachment = encode_attachment(minutes_file)
    if attachment:
        print(f"[정보] 첨부 파일: {os.path.basename(minutes_file)}")
    else:
        print("[경고] 첨부 파일을 찾을 수 없습니다. 본문만 발송합니다.")

    results = []
    success_count = 0
    failed_count = 0

    for email_item in emails:
        to_name = email_item["to_name"]
        to_email = email_item["to_email"]
        subject = email_item["subject"]
        body = email_item["body"]

        print(f"[발송] {to_name} <{to_email}> ...", end=" ", flush=True)

        ok, error = send_single_email(token, sender_email, to_name, to_email, subject, body, attachment)
        sent_at = datetime.now(KST).isoformat()

        if ok:
            print("완료")
            success_count += 1
            results.append({
                "to_email": to_email,
                "to_name": to_name,
                "status": "success",
                "sent_at": sent_at,
            })
        else:
            print(f"실패 — {error}")
            failed_count += 1
            results.append({
                "to_email": to_email,
                "to_name": to_name,
                "status": "failed",
                "error": error,
                "sent_at": sent_at,
            })

    log = {
        "sent_at": datetime.now(KST).isoformat(),
        "total": len(emails),
        "success": success_count,
        "failed": failed_count,
        "results": results,
    }

    os.makedirs(os.path.dirname(args.log_output), exist_ok=True)
    with open(args.log_output, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

    print(f"\n[완료] 발송 결과: {success_count}성공 / {failed_count}실패")
    print(f"[완료] 로그 저장: {args.log_output}")

    if failed_count > 0:
        failed_list = [r for r in results if r["status"] == "failed"]
        print("\n[실패 목록] 아래 수신자는 수동으로 발송해주세요:")
        for r in failed_list:
            print(f"  - {r['to_name']} ({r['to_email']}): {r.get('error', '')}")
        sys.exit(2)

    sys.exit(0)


if __name__ == "__main__":
    main()
