"""기여도 점수 계산 도구 (tp_report용).

해커톤 시연에서 tp_report가 기여도 %를 모델이 직접 계산해서 식과 숫자가 맞지 않았다.
이 도구는 같은 입력이면 항상 같은 값을 돌려준다.

점수 규칙
- 완료(✅) 1건 = 2점, 참석 1회 = 1점, 미제출(❌) = 0점
- "진행 중"(마감 전)은 세지 않는다
- 기여도(%) = 내 점수 ÷ 팀 전체 점수 × 100 (소수 첫째 자리 반올림)
- 마감 준수율 = 완료 ÷ (완료 + 미제출)  (마감이 지난 일만)

Orchestrate 등록:
    orchestrate tools import -k python -f tools/contribution_score.py
"""

import json

try:  # Orchestrate ADK가 있으면 도구로 등록, 없으면(테스트) 그냥 함수
    from ibm_watsonx_orchestrate.agent_builder.tools import tool
except ImportError:  # pragma: no cover
    def tool(func=None, **_kwargs):
        return func if func else (lambda f: f)

DONE = ("완료", "✅", "done")
MISSED = ("미제출", "미완료", "❌", "missed")
PRESENT = ("참석", "출석", "✅", "o", "yes", "true")
ABSENT = ("불참", "결석", "❌", "x", "no", "false")


def _result_kind(text):
    t = str(text or "").strip().lower()
    if any(k in t for k in MISSED):
        return "missed"
    if any(k in t for k in DONE):
        return "done"
    return "pending"  # 진행 중, 빈칸 등


def _attended(value):
    if isinstance(value, bool):
        return value
    t = str(value or "").strip().lower()
    if any(k in t for k in ABSENT):
        return False
    return any(k in t for k in PRESENT)


def score_reports(reports):
    """reports: [{"date": "2026-11-30", "members": [{"name", "result", "attendance"}]}]"""
    order, stats = [], {}
    for report in reports:
        for m in report.get("members", []):
            name = str(m.get("name", "")).replace("⚠️", "").strip()
            if not name:
                continue
            if name not in stats:
                order.append(name)
                stats[name] = {"done": 0, "missed": 0, "attended": 0, "meetings": 0}
            s = stats[name]
            kind = _result_kind(m.get("result"))
            if kind == "done":
                s["done"] += 1
            elif kind == "missed":
                s["missed"] += 1
            s["meetings"] += 1
            if _attended(m.get("attendance")):
                s["attended"] += 1

    for s in stats.values():
        s["score"] = s["done"] * 2 + s["attended"]
    total = sum(s["score"] for s in stats.values())
    for s in stats.values():
        s["percent"] = round(s["score"] * 100 / total, 1) if total else 0.0
        due = s["done"] + s["missed"]
        s["on_time"] = f"{s['done']}/{due} ({round(s['done'] * 100 / due)}%)" if due else "해당 없음"

    lines = [
        "| 팀원 | 완료 | 미제출 | 참석 | 점수(식) | 기여도(%) | 마감 준수율 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in order:
        s = stats[name]
        lines.append(
            f"| {name} | {s['done']} | {s['missed']} | {s['attended']}/{s['meetings']} "
            f"| {s['done']}×2 + {s['attended']}×1 = {s['score']} | {s['percent']}% | {s['on_time']} |"
        )
    table = "\n".join(lines) + (
        f"\n\n계산: 완료 2점, 참석 1점, 미제출 0점 / 기여도 = 내 점수 ÷ 팀 전체 점수({total}점)"
    )
    return {"members": [{"name": n, **stats[n]} for n in order], "total_score": total, "table": table}


@tool
def contribution_score(reports_json: str) -> dict:
    """팀원별 기여도 점수와 비율을 계산한다. 최종 보고서의 기여도 %는 반드시 이 도구 결과만 쓴다.

    Args:
        reports_json (str): 기여도 리포트 목록 JSON. 리포트마다 날짜와 팀원별 결과·출석.
            예: [{"date": "2026-11-30", "members": [{"name": "가은", "result": "진행 중", "attendance": "참석"}]},
                 {"date": "2026-12-02", "members": [{"name": "라은", "result": "❌ 미제출", "attendance": "불참"}]}]

    Returns:
        dict: members(팀원별 완료·미제출·참석·점수·기여도%·마감 준수율), total_score, table(그대로 보여줄 마크다운 표)
    """
    try:
        reports = json.loads(reports_json)
    except (TypeError, json.JSONDecodeError):
        return {"error": "reports_json이 올바른 JSON이 아니에요."}
    if isinstance(reports, dict):
        reports = reports.get("reports", [reports])
    return score_reports(reports)
