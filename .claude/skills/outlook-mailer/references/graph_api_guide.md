# Microsoft Graph API 설정 가이드

## 1. Azure AD 앱 등록

1. [Azure Portal](https://portal.azure.com) → **Azure Active Directory** → **앱 등록** → **새 등록**
2. 이름 입력 (예: `meeting-minutes-agent`)
3. 지원되는 계정 유형: **이 조직 디렉터리의 계정만**
4. 리디렉션 URI: 없음 (클라이언트 자격 증명 흐름 사용)

## 2. 클라이언트 시크릿 생성

1. 등록된 앱 → **인증서 및 비밀** → **새 클라이언트 비밀**
2. 설명: `meeting-agent-secret`, 만료: 12개월
3. 생성된 **값**을 즉시 복사 (이후 확인 불가)

## 3. API 권한 설정

**API 권한** → **권한 추가** → **Microsoft Graph** → **애플리케이션 권한**:

| 권한 | 용도 |
|------|------|
| `Calendars.Read` | 캘린더 이벤트 조회 |
| `Mail.Send` | 메일 발송 |

권한 추가 후 **관리자 동의 부여** 클릭 (필수).

## 4. 환경 변수 설정

`.env` 파일에 아래 값 입력:

```env
MICROSOFT_CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
MICROSOFT_TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
MICROSOFT_CLIENT_SECRET=your_secret_value_here
MICROSOFT_USER_EMAIL=your.email@company.com
```

- `CLIENT_ID`: 앱 등록 → **애플리케이션(클라이언트) ID**
- `TENANT_ID`: 앱 등록 → **디렉터리(테넌트) ID**
- `CLIENT_SECRET`: 위 2단계에서 복사한 값
- `USER_EMAIL`: 캘린더 조회 및 메일 발송에 사용할 Microsoft 365 계정

## 5. 필요한 API 엔드포인트

| 기능 | 메서드 | 경로 |
|------|--------|------|
| 캘린더 조회 | GET | `/users/{email}/calendarView` |
| 메일 발송 | POST | `/users/{email}/sendMail` |

## 6. 권한 문제 해결

**`403 Forbidden` 오류 발생 시:**
- Azure Portal에서 해당 앱의 API 권한에 **관리자 동의**가 부여됐는지 확인
- 서비스 계정(메일함이 있는 사용자)에 라이선스가 할당됐는지 확인

**`401 Unauthorized` 오류 발생 시:**
- 클라이언트 시크릿이 만료됐는지 확인
- `MICROSOFT_TENANT_ID`가 올바른지 확인

## 7. 클라이언트 자격 증명 흐름 (사용 중)

이 에이전트는 사용자 로그인 없이 서비스 계정으로 동작하는 **클라이언트 자격 증명(OAuth 2.0)** 방식을 사용한다.

```
앱 (client_id + client_secret)
    → POST https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token
    → access_token 수신
    → Graph API 호출 시 Bearer {access_token} 헤더 사용
```
