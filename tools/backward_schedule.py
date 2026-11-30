from datetime import date, timedelta
from ibm_watsonx_orchestrate.agent_builder.tools import tool, ToolPermission


def _parse_date(s: str):
    try:
        y, m, d = s.split("-")
        return date(int(y), int(m), int(d))
    except Exception:
        return None


def _round_half_up(x: float) -> int:
    """반올림: int(x + 0.5). Python round()와 달리 2.5→3."""
    return int(x + 0.5)


def compute_backward_schedule(start_date: str, deadline: str, research_ratio: float = 0.4) -> dict:
    """실제 계산 로직 (테스트에서 @tool 없이 호출)."""
    if research_ratio < 0.2 or research_ratio > 0.6:
        return {
            "schedule": [],
            "message": f"research_ratio는 0.2~0.6 사이여야 합니다. 입력값: {research_ratio}",
        }

    start = _parse_date(start_date)
    deadline_d = _parse_date(deadline)

    if start is None or deadline_d is None:
        return {"schedule": [], "message": "날짜 형식이 올바르지 않습니다 (YYYY-MM-DD)."}

    if deadline_d <= start:
        return {"schedule": [], "message": "발표일은 시작일보다 뒤여야 합니다."}

    # 발표 리허설: 발표 전날 (1일)
    rehearsal_day = deadline_d - timedelta(days=1)

    # 시작일 ~ 리허설 전날까지 일수 N
    work_end = rehearsal_day - timedelta(days=1)
    N = (work_end - start).days + 1

    if N < 3:
        return {"schedule": [], "message": f"일정이 너무 짧습니다 (작업 가능 일수: {N}일, 최소 3일 필요)."}

    research_days = _round_half_up(N * research_ratio)
    draft_days = _round_half_up(N * 0.25)
    ppt_days = N - research_days - draft_days

    if research_days < 1 or draft_days < 1 or ppt_days < 1:
        return {"schedule": [], "message": f"작업별 최소 1일이 되지 않습니다 (N={N}, 자료조사={research_days}, 발표 초안={draft_days}, PPT={ppt_days})."}

    tasks = [
        ("자료조사", research_days),
        ("발표 초안", draft_days),
        ("PPT 제작", ppt_days),
        ("발표 리허설", 1),
    ]

    schedule = []
    cursor = start
    # 마지막 작업(발표 리허설)은 rehearsal_day 고정
    for i, (task_name, days) in enumerate(tasks[:-1]):
        task_start = cursor
        task_end = cursor + timedelta(days=days - 1)
        schedule.append({
            "작업": task_name,
            "시작일": task_start.strftime("%Y-%m-%d"),
            "종료일": task_end.strftime("%Y-%m-%d"),
            "일수": days,
        })
        cursor = task_end + timedelta(days=1)

    # 발표 리허설
    schedule.append({
        "작업": "발표 리허설",
        "시작일": rehearsal_day.strftime("%Y-%m-%d"),
        "종료일": rehearsal_day.strftime("%Y-%m-%d"),
        "일수": 1,
    })

    # 모델이 날짜를 다시 계산하지 않고 그대로 옮기도록 완성된 마크다운 표도 함께 준다
    lines = ["| 작업 | 시작일 | 종료일 | 일수 |", "| --- | --- | --- | --- |"]
    for row in schedule:
        lines.append(f"| {row['작업']} | {row['시작일']} | {row['종료일']} | {row['일수']} |")
    return {"schedule": schedule, "table": "\n".join(lines), "message": ""}


@tool(permission=ToolPermission.READ_ONLY)
def backward_schedule(start_date: str, deadline: str, research_ratio: float = 0.4) -> dict:
    """시작일과 발표일로 팀플 작업별 일정표를 역산한다.

    Args:
        start_date (str): 시작일 (YYYY-MM-DD).
        deadline (str): 발표일 (YYYY-MM-DD).
        research_ratio (float): 자료조사 비율 (0.2~0.6, 기본 0.4).
    Returns:
        dict: schedule(작업별 시작일·종료일·일수 목록), table(그대로 보여줄 일정표 마크다운), message(오류/안내 메시지).
    """
    return compute_backward_schedule(start_date, deadline, research_ratio)
