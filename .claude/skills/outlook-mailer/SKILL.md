# outlook-mailer 스킬

## 역할

Microsoft Graph API를 통해 Outlook으로 참석자별 맞춤 메일을 발송하고, 발송 결과를 로그로 저장한다.

## 호출 방법

```bash
python .claude/skills/outlook-mailer/scripts/send_mail.py \
  --payload /output/mail_payload.json
```

## 전제 조건

- 환경 변수 (`.env`):
  - `MICROSOFT_CLIENT_ID`
  - `MICROSOFT_TENANT_ID`
  - `MICROSOFT_CLIENT_SECRET`
  - `MICROSOFT_USER_EMAIL` — 발신자 이메일
- `pip install msal requests python-dotenv` 설치 필요
- `calendar-reader` 스킬과 동일한 Microsoft 365 앱 권한 필요:
  - `Mail.Send` (위임 권한 또는 애플리케이션 권한)

## 입력: mail_payload.json

```json
{
  "meeting_title": "Q2 전략 회의",
  "date": "2026-03-30",
  "minutes_file": "/output/meeting_minutes.md",
  "emails": [
    {
      "to_name": "김민수",
      "to_email": "minsu.kim@company.com",
      "subject": "[회의록] Q2 전략 회의 - 2026-03-30",
      "body": "메일 본문 텍스트"
    }
  ]
}
```

## 출력: email_log.json

```json
{
  "sent_at": "2026-03-30T15:30:00+09:00",
  "total": 3,
  "success": 2,
  "failed": 1,
  "results": [
    {
      "to_email": "minsu.kim@company.com",
      "to_name": "김민수",
      "status": "success",
      "sent_at": "2026-03-30T15:30:01+09:00"
    },
    {
      "to_email": "error@company.com",
      "to_name": "오류 사용자",
      "status": "failed",
      "error": "Mailbox does not exist",
      "sent_at": "2026-03-30T15:30:02+09:00"
    }
  ]
}
```

## 에러 처리

| 오류 | 처리 방법 |
|------|----------|
| 인증 실패 | 전체 발송 중단 (코드 1) |
| 개별 수신자 오류 | 스킵 후 계속 진행, 로그에 실패 기록 |
| 첨부 파일 없음 | 경고 출력 후 본문만 발송 |

## 종료 코드

- `0`: 전원 발송 성공
- `1`: 인증 오류 또는 전체 실패
- `2`: 일부 발송 실패 (로그 파일에 상세 기록)
