# validator 스킬

## 역할

JSON 산출물이 정해진 스키마를 만족하는지 검증한다. STEP 1, 3, 5 완료 후 호출한다.

## 호출 방법

```bash
python .claude/skills/validator/scripts/validate_schema.py \
  --schema {schema_name} \
  --file {file_path}
```

## 지원 스키마

| schema_name | 검증 대상 파일 | 호출 시점 |
|-------------|--------------|-----------|
| `meeting_info` | `/output/meeting_info.json` | STEP 1 후 |
| `transcript` | `/output/transcript.json` | STEP 3 후 |
| `action_items` | `/output/action_items.json` | STEP 5 후 |

## 예시

```bash
# STEP 1 완료 후 meeting_info 검증
python .claude/skills/validator/scripts/validate_schema.py \
  --schema meeting_info \
  --file /output/meeting_info.json

# STEP 3 완료 후 transcript 검증
python .claude/skills/validator/scripts/validate_schema.py \
  --schema transcript \
  --file /output/transcript.json
```

## 출력

검증 성공:
```
[검증 통과] meeting_info 스키마 검증 완료: /output/meeting_info.json
```

검증 실패:
```
[검증 실패] action_items 스키마 오류:
  - action_items[0]: 'task' 필드가 없습니다
  - action_items[2]: 'assignee_email' 필드 값이 null이고 'assignee'가 '미정'이 아닙니다
```

## 종료 코드

- `0`: 검증 통과
- `1`: 파일 없음 또는 JSON 파싱 오류
- `2`: 스키마 검증 실패 (필수 필드 누락 등)
