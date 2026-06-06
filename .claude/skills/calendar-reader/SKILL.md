# calendar-reader 스킬

## 역할

회의 정보(제목, 일시, 참석자)를 수집한다.
기본은 **수동 입력** 모드이며, Outlook 캘린더 연동이 가능한 환경에서는 `--from-calendar` 옵션으로 자동 조회할 수 있다.

## 호출 방법

### 기본: 수동 입력 (권장)

```bash
python .claude/skills/calendar-reader/scripts/fetch_calendar.py
```

터미널에서 대화형으로 다음 정보를 입력받는다:
1. 회의 제목 (필수)
2. 회의 날짜 — YYYY-MM-DD, Enter 시 오늘 날짜
3. 시작 시간 — HH:MM, 24시간제
4. 종료 시간 — HH:MM, 24시간제
5. 참석자 — `이름,이메일` 형식으로 한 줄에 한 명, 빈 줄로 완료
6. 안건 — 선택, Enter로 건너뛰기

### 옵션: Outlook 캘린더 자동 조회

```bash
python .claude/skills/calendar-reader/scripts/fetch_calendar.py --from-calendar
```

Graph API 연동 실패 시 자동으로 수동 입력 모드로 전환된다.

### 옵션: 기존 파일에서 로드

```bash
python .claude/skills/calendar-reader/scripts/fetch_calendar.py \
  --from-file /path/to/existing_meeting_info.json
```

### 공통 옵션

```bash
# 출력 파일 경로 지정 (기본값: output/meeting_info.json)
--output output/meeting_info.json

# 캘린더 조회 시간 범위 (--from-calendar 사용 시)
--start "2026-05-01T09:00:00"
--end "2026-05-01T18:00:00"
```

## 전제 조건

### 수동 입력 모드
- 추가 패키지 불필요 (Python 표준 라이브러리만 사용)

### 캘린더 모드 (선택)
- 환경 변수 설정 필요 (`.env` 파일 또는 환경 변수):
  - `MICROSOFT_CLIENT_ID`
  - `MICROSOFT_TENANT_ID`
  - `MICROSOFT_CLIENT_SECRET`
  - `MICROSOFT_USER_EMAIL`
- `pip install msal requests python-dotenv` 설치 필요
- 회사 보안 정책에 따라 사용 불가할 수 있음

## 출력

`output/meeting_info.json` 생성:

```json
{
  "meeting_title": "Q2 전략 회의",
  "start_time": "2026-05-01T14:00:00+09:00",
  "end_time": "2026-05-01T15:00:00+09:00",
  "attendees": [
    { "name": "김민수", "email": "minsu.kim@company.com" },
    { "name": "이지현", "email": "jihyun.lee@company.com" }
  ],
  "agenda": "Q2 목표 검토 및 마케팅 전략 수립"
}
```

## 입력 형식 안내

참석자 입력 예시:
```
김민수,minsu.kim@company.com
이지현,jihyun.lee@company.com
박서준,seojun.park@company.com
```

## 종료 코드

- `0`: 성공 (회의 정보 저장 완료)
- `1`: 오류 (캘린더 인증 실패 등)
