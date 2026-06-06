"""
validate_schema.py
산출물 JSON 파일의 스키마를 검증한다.
"""

import argparse
import json
import sys


# ── 스키마 정의 ───────────────────────────────────────────────────────────────

SCHEMAS = {
    "meeting_info": {
        "required_fields": ["meeting_title", "start_time", "end_time", "attendees"],
        "attendee_fields": ["name", "email"],
        "custom_validators": ["validate_attendees"],
    },
    "transcript": {
        "required_fields": ["meeting_id", "total_duration", "language", "utterances"],
        "utterance_fields": ["id", "start", "end", "speaker", "text"],
        "custom_validators": ["validate_utterances"],
    },
    "action_items": {
        "required_fields": ["action_items"],
        "item_fields": ["id", "task", "assignee", "deadline", "priority", "context"],
        "custom_validators": ["validate_action_items"],
    },
}


# ── 검증 함수 ─────────────────────────────────────────────────────────────────

def validate_meeting_info(data: dict) -> list[str]:
    errors = []

    # 필수 필드 체크
    for field in SCHEMAS["meeting_info"]["required_fields"]:
        if field not in data:
            errors.append(f"필수 필드 없음: '{field}'")

    # 참석자 검증
    attendees = data.get("attendees", [])
    if not isinstance(attendees, list):
        errors.append("'attendees' 는 배열이어야 합니다")
    elif len(attendees) == 0:
        errors.append("참석자가 1명 이상이어야 합니다")
    else:
        for i, att in enumerate(attendees):
            for field in SCHEMAS["meeting_info"]["attendee_fields"]:
                if not att.get(field):
                    errors.append(f"attendees[{i}]: '{field}' 필드가 없거나 비어있습니다")

    return errors


def validate_transcript(data: dict) -> list[str]:
    errors = []

    for field in SCHEMAS["transcript"]["required_fields"]:
        if field not in data:
            errors.append(f"필수 필드 없음: '{field}'")

    utterances = data.get("utterances", [])
    if not isinstance(utterances, list):
        errors.append("'utterances' 는 배열이어야 합니다")
    elif len(utterances) == 0:
        errors.append("발화 내용이 1개 이상 있어야 합니다")
    else:
        for i, utt in enumerate(utterances):
            for field in ["id", "start", "end", "speaker", "text"]:
                if field not in utt:
                    errors.append(f"utterances[{i}]: '{field}' 필드 없음")
            if not utt.get("text", "").strip():
                errors.append(f"utterances[{i}]: 'text' 가 비어있습니다")

    return errors


def validate_action_items(data: dict) -> list[str]:
    errors = []

    items = data.get("action_items", [])
    if not isinstance(items, list):
        errors.append("'action_items' 는 배열이어야 합니다")
        return errors

    valid_priorities = {"high", "medium", "low"}
    valid_deadline_sources = {"explicit", "inferred", "unknown"}

    for i, item in enumerate(items):
        # 필수 필드
        for field in ["id", "task", "assignee", "priority", "context"]:
            if not item.get(field):
                errors.append(f"action_items[{i}]: '{field}' 필드가 없거나 비어있습니다")

        # priority 유효값 체크
        priority = item.get("priority")
        if priority and priority not in valid_priorities:
            errors.append(f"action_items[{i}]: priority 값 오류 '{priority}' (high/medium/low 중 하나)")

        # deadline_source 유효값 체크
        deadline_source = item.get("deadline_source")
        if deadline_source and deadline_source not in valid_deadline_sources:
            errors.append(
                f"action_items[{i}]: deadline_source 값 오류 '{deadline_source}' "
                f"(explicit/inferred/unknown 중 하나)"
            )

        # assignee와 assignee_email 일관성
        assignee = item.get("assignee", "")
        assignee_email = item.get("assignee_email")
        if assignee != "미정" and not assignee_email:
            errors.append(
                f"action_items[{i}]: assignee='{assignee}'인데 assignee_email이 없습니다. "
                f"담당자 불확실 시 assignee를 '미정'으로 설정하세요."
            )

    return errors


# ── 디스패처 ──────────────────────────────────────────────────────────────────

VALIDATORS = {
    "meeting_info": validate_meeting_info,
    "transcript": validate_transcript,
    "action_items": validate_action_items,
}


def validate(schema_name: str, file_path: str) -> list[str]:
    if schema_name not in VALIDATORS:
        print(f"[오류] 알 수 없는 스키마: '{schema_name}'", file=sys.stderr)
        print(f"[정보] 지원 스키마: {', '.join(VALIDATORS.keys())}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"[오류] 파일을 찾을 수 없습니다: {file_path}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"[오류] JSON 파싱 실패: {e}", file=sys.stderr)
        sys.exit(1)

    return VALIDATORS[schema_name](data)


# ── 메인 ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="JSON 파일의 스키마를 검증합니다.")
    parser.add_argument("--schema", required=True, help=f"스키마 이름 ({', '.join(SCHEMAS.keys())})")
    parser.add_argument("--file", required=True, help="검증할 JSON 파일 경로")
    args = parser.parse_args()

    errors = validate(args.schema, args.file)

    if errors:
        print(f"[검증 실패] {args.schema} 스키마 오류:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(2)
    else:
        print(f"[검증 통과] {args.schema} 스키마 검증 완료: {args.file}")
        sys.exit(0)


if __name__ == "__main__":
    main()
