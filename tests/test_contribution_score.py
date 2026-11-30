"""데모 데이터(11/30, 12/2 기여도 리포트)로 정답 확인: python -m unittest discover tests"""
import json
import sys
import unittest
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


def run(reports):
    return contribution_score(json.dumps(reports, ensure_ascii=False))


class ContributionScoreTest(unittest.TestCase):
    def test_demo_answer(self):
        out = run(DEMO)
        m = {x["name"]: x for x in out["members"]}
        self.assertEqual(out["total_score"], 13)
        for n in ("가은", "나은", "다은"):
            self.assertEqual((m[n]["done"], m[n]["attended"], m[n]["score"], m[n]["percent"]), (1, 2, 4, 30.8))
            self.assertEqual(m[n]["on_time"], "1/1 (100%)")
        # 해커톤 때 모델이 틀렸던 부분: 라은은 11/30에는 참석했으므로 참석 1
        self.assertEqual((m["라은"]["missed"], m["라은"]["attended"], m["라은"]["score"], m["라은"]["percent"]), (1, 1, 1, 7.7))
        self.assertEqual(m["라은"]["on_time"], "0/1 (0%)")
        self.assertIn("1×2 + 2×1 = 4", out["table"])

    def test_same_input_same_output(self):
        self.assertEqual(run(DEMO), run(DEMO))

    def test_bad_json(self):
        self.assertIn("error", contribution_score("not json"))

    def test_pending_only(self):
        out = run(DEMO[:1])
        for x in out["members"]:
            self.assertEqual((x["on_time"], x["percent"]), ("해당 없음", 25.0))


if __name__ == "__main__":
    unittest.main()
