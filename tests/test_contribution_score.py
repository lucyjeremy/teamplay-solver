"""데모 데이터(11/30, 12/2 기여도 리포트)로 정답 확인: python -m pytest tests/"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from contribution_score import contribution_score  # noqa: E402

DEMO = [
    {"date": "2026-11-30", "members": [
        {"name": "가은", "result": "진행 중", "attendance": "출석"},
        {"name": "나은", "result": "진행 중", "attendance": "출석"},
        {"name": "다은", "result": "진행 중", "attendance": "출석"},
        {"name": "라은", "result": "진행 중", "attendance": "출석"},
    ]},
    {"date": "2026-12-02", "members": [
        {"name": "가은", "result": "✅ 완료", "attendance": "참석"},
        {"name": "나은", "result": "✅ 완료", "attendance": "참석"},
        {"name": "다은", "result": "✅ 완료", "attendance": "참석"},
        {"name": "라은⚠️", "result": "❌ 미제출", "attendance": "불참"},
    ]},
]


def by_name(out):
    return {m["name"]: m for m in out["members"]}


def test_demo_answer():
    out = contribution_score(json.dumps(DEMO, ensure_ascii=False))
    m = by_name(out)
    assert out["total_score"] == 13
    for n in ("가은", "나은", "다은"):
        assert (m[n]["done"], m[n]["attended"], m[n]["score"], m[n]["percent"]) == (1, 2, 4, 30.8)
        assert m[n]["on_time"] == "1/1 (100%)"
    # 해커톤 때 모델이 틀렸던 부분: 라은은 11/30에는 참석했으므로 참석 1
    assert (m["라은"]["missed"], m["라은"]["attended"], m["라은"]["score"], m["라은"]["percent"]) == (1, 1, 1, 7.7)
    assert m["라은"]["on_time"] == "0/1 (0%)"
    assert "1×2 + 2×1 = 4" in out["table"]


def test_same_input_same_output():
    a = contribution_score(json.dumps(DEMO, ensure_ascii=False))
    b = contribution_score(json.dumps(DEMO, ensure_ascii=False))
    assert a == b


def test_bad_json():
    assert "error" in contribution_score("not json")


def test_pending_only():
    out = contribution_score(json.dumps(DEMO[:1], ensure_ascii=False))
    assert all(x["on_time"] == "해당 없음" and x["percent"] == 25.0 for x in out["members"])
