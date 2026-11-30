import json
import re
from ibm_watsonx_orchestrate.agent_builder.tools import tool, ToolPermission

DAYS = ["월", "화", "수", "목", "금"]


def _parse_time(t: str) -> int:
    """'HH:MM' → 분 단위 정수"""
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def _parse_range(r: str):
    """'13:00-18:00' → (780, 1080)"""
    start, end = r.split("-")
    return _parse_time(start.strip()), _parse_time(end.strip())


def _txt_to_json(text: str) -> dict:
    """
    '가은: 월 13~18시, 화 10~12시\\n나은: ...' 형식을 JSON dict으로 변환.
    '13:30~15시'처럼 분도 처리.
    """
    result = {}
    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"파싱 실패: {line}")
        name, rest = line.split(":", 1)
        name = name.strip()
        result[name] = {}
        # "월 13~18시, 화 10~12시" → 토큰 분리
        tokens = [t.strip() for t in rest.split(",")]
        for token in tokens:
            token = token.strip()
            if not token:
                continue
            # 요일 추출
            day_match = re.match(r"([월화수목금])", token)
            if not day_match:
                raise ValueError(f"요일 파싱 실패: {token}")
            day = day_match.group(1)
            # 시간 범위 추출: "13~18시", "10:30~12시", "19~21시"
            time_match = re.search(r"(\d+)(?::(\d+))?~(\d+)(?::(\d+))?시", token)
            if not time_match:
                raise ValueError(f"시간 파싱 실패: {token}")
            sh, sm, eh, em = time_match.groups()
            start_str = f"{int(sh):02d}:{int(sm) if sm else 0:02d}"
            end_str = f"{int(eh):02d}:{int(em) if em else 0:02d}"
            if day not in result[name]:
                result[name][day] = []
            result[name][day].append(f"{start_str}-{end_str}")
    return result


def _intersect_ranges(ranges_list: list) -> list:
    """
    각 사람의 (start_min, end_min) 구간 목록을 받아 모두 겹치는 구간 반환.
    """
    if not ranges_list:
        return []

    def intersect_two(a_ranges, b_ranges):
        result = []
        for a_s, a_e in a_ranges:
            for b_s, b_e in b_ranges:
                s = max(a_s, b_s)
                e = min(a_e, b_e)
                if s < e:
                    result.append((s, e))
        return result

    combined = ranges_list[0]
    for other in ranges_list[1:]:
        combined = intersect_two(combined, other)
    return combined


def _build_table(avail: dict) -> str:
    """주간 가능 시간표 마크다운 생성."""
    total = len(avail)

    # 모든 시간대 범위 파악
    all_starts = []
    all_ends = []
    for person_days in avail.values():
        for day_ranges in person_days.values():
            for r in day_ranges:
                s, e = _parse_range(r)
                all_starts.append(s)
                all_ends.append(e)

    if not all_starts:
        return ""

    min_hour = min(all_starts) // 60
    max_hour = (max(all_ends) - 1) // 60  # 끝 시각 직전까지

    hours = list(range(min_hour, max_hour + 1))

    header = "| 요일 | " + " | ".join(f"{h}시" for h in hours) + " |"
    sep = "| --- | " + " | ".join("---" for _ in hours) + " |"

    rows = [header, sep]
    for day in DAYS:
        cells = []
        for h in hours:
            slot_s = h * 60
            slot_e = (h + 1) * 60
            count = 0
            for person_days in avail.values():
                day_ranges = person_days.get(day, [])
                for r in day_ranges:
                    ps, pe = _parse_range(r)
                    if ps <= slot_s and pe >= slot_e:
                        count += 1
                        break
            if count == total:
                cells.append(f"🟩{count}")
            elif count == total - 1:
                cells.append(f"🟨{count}")
            else:
                cells.append(f"⬜{count}")
        rows.append("| " + day + " | " + " | ".join(cells) + " |")

    rows.append("")
    rows.append("🟩 전원 가능 · 🟨 1명 빠짐 · ⬜ 2명 이상 빠짐")
    return "\n".join(rows)


def _available_set(avail: dict, day: str, minute: int) -> frozenset:
    """특정 요일 특정 분에 가능한 사람 집합 반환."""
    result = set()
    for person, person_days in avail.items():
        for r in person_days.get(day, []):
            s, e = _parse_range(r)
            if s <= minute < e:
                result.add(person)
                break
    return frozenset(result)


def _find_slots_by_group(avail: dict, day: str, min_minutes: int) -> list:
    """
    1분 단위로 가능 인원 집합을 추적해 집합이 같은 연속 구간을 묶어 반환.
    조건: 가능 인원 2명 이상, min_minutes 이상.
    """
    # 해당 요일에 존재하는 모든 시간 경계를 모아 구간 범위 결정
    breakpoints = set()
    for person_days in avail.values():
        for r in person_days.get(day, []):
            s, e = _parse_range(r)
            breakpoints.add(s)
            breakpoints.add(e)
    if not breakpoints:
        return []

    # 경계점 사이 각 1분짜리 구간의 집합을 구한 뒤 연속 구간 병합
    sorted_bp = sorted(breakpoints)
    segments = []  # (start, end, frozenset)
    for i in range(len(sorted_bp) - 1):
        seg_s = sorted_bp[i]
        seg_e = sorted_bp[i + 1]
        grp = _available_set(avail, day, seg_s)
        if not grp:
            continue
        if segments and segments[-1][2] == grp:
            # 같은 집합 → 이전 구간 연장
            segments[-1] = (segments[-1][0], seg_e, grp)
        else:
            segments.append([seg_s, seg_e, grp])

    slots = []
    for seg_s, seg_e, grp in segments:
        duration = seg_e - seg_s
        if len(grp) >= 2 and duration >= min_minutes:
            slots.append((seg_s, seg_e, grp))
    return slots


def compute_common_slots(availability: str, min_minutes: int = 60, top_n: int = 3) -> dict:
    """실제 계산 로직 (테스트에서 @tool 없이 호출)."""
    # 파싱
    try:
        text = availability.strip()
        if text.startswith("{"):
            avail = json.loads(text)
        else:
            avail = _txt_to_json(text)
    except Exception:
        return {"slots": [], "table": "", "message": "가능 시간 형식을 확인해 주세요 (예: 가은: 월 13~18시)"}

    # table 생성
    table = _build_table(avail)

    people = list(avail.keys())
    all_slots = []

    for day in DAYS:
        for seg_s, seg_e, grp in _find_slots_by_group(avail, day, min_minutes):
            duration = seg_e - seg_s
            missing = [p for p in people if p not in grp]
            all_slots.append({
                "요일": day,
                "시작": f"{seg_s // 60:02d}:{seg_s % 60:02d}",
                "끝": f"{seg_e // 60:02d}:{seg_e % 60:02d}",
                "분": duration,
                "인원": len(grp),
                "빠지는 사람": missing,
            })

    if not all_slots:
        # 가장 많은 인원이 가능한 시간 찾기 (1분 단위)
        best_count = 0
        best_info = ""
        for day in DAYS:
            breakpoints = set()
            for person_days in avail.values():
                for r in person_days.get(day, []):
                    s, e = _parse_range(r)
                    breakpoints.add(s)
                    breakpoints.add(e)
            sorted_bp = sorted(breakpoints)
            for i in range(len(sorted_bp) - 1):
                seg_s = sorted_bp[i]
                seg_e = sorted_bp[i + 1]
                grp = _available_set(avail, day, seg_s)
                count = len(grp)
                if count > best_count:
                    best_count = count
                    best_info = f"{day} {seg_s // 60:02d}:{seg_s % 60:02d}-{seg_e // 60:02d}:{seg_e % 60:02d}"
        msg = f"모두 되는 시간이 없습니다. 가장 많은 인원({best_count}명)이 되는 시간: {best_info}"
        return {"slots": [], "table": table, "message": msg}

    # 정렬: (1) 인원 많은 순 (2) 길이 긴 순 (3) 월→금, 이른 시작 순
    day_order = {d: i for i, d in enumerate(DAYS)}
    all_slots.sort(key=lambda x: (
        -x["인원"],
        -x["분"],
        day_order[x["요일"]],
        _parse_time(x["시작"]),
    ))

    # 전원 가능한 구간이 있는지 확인
    total = len(people)
    has_full = any(s["인원"] == total for s in all_slots)

    if has_full:
        full_slots = [s for s in all_slots if s["인원"] == total]
        return {"slots": full_slots[:top_n], "table": table, "message": ""}
    else:
        top_slots = all_slots[:top_n]
        best_count = top_slots[0]["인원"]
        summary = ", ".join(
            f"{s['요일']} {s['시작']}-{s['끝']}" for s in top_slots
        )
        msg = f"모두 되는 시간이 없습니다. 가장 많은 인원({best_count}명)이 되는 시간: {summary}"
        return {"slots": top_slots, "table": table, "message": msg}


@tool(permission=ToolPermission.READ_ONLY)
def find_common_slots(availability: str, min_minutes: int = 60, top_n: int = 3) -> dict:
    """팀원 모두가 가능한 겹치는 시간을 찾아 Top N과 주간 가능 시간표를 반환한다.

    Args:
        availability (str): 팀원별 가능 시간. JSON 문자열 또는 "가은: 월 13~18시, 화 10~12시\\n나은: ..." 형식.
        min_minutes (int): 최소 회의 시간(분). 기본 60.
        top_n (int): 반환할 최대 슬롯 수. 기본 3.
    Returns:
        dict: slots(겹치는 시간 Top N), table(주간 가능 시간표 마크다운), message(오류/안내 메시지).
    """
    return compute_common_slots(availability, min_minutes, top_n)
