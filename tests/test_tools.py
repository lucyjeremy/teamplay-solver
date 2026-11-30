"""
테스트: data/availability.json, data/availability.txt를 읽어 도구를 검증.
정답은 answers.md 기준.
실행: python -m unittest discover tests
"""
import sys
import os
import json
import unittest

# Orchestrate ADK가 없는 PC(예: GitHub에서 받은 경우)에서도 계산 로직을 테스트할 수 있게 가짜 @tool을 넣는다.
# ADK가 설치돼 있으면 진짜를 그대로 쓴다.
try:
    import ibm_watsonx_orchestrate.agent_builder.tools  # noqa: F401
except ImportError:
    import types
    _m = types.ModuleType("ibm_watsonx_orchestrate.agent_builder.tools")
    _m.tool = lambda func=None, **_kw: func if func else (lambda f: f)
    _m.ToolPermission = types.SimpleNamespace(READ_ONLY="read_only")
    for _name in ("ibm_watsonx_orchestrate", "ibm_watsonx_orchestrate.agent_builder"):
        sys.modules.setdefault(_name, types.ModuleType(_name))
    sys.modules["ibm_watsonx_orchestrate.agent_builder.tools"] = _m

# tools 폴더를 경로에 추가
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

from find_common_slots import compute_common_slots
from backward_schedule import compute_backward_schedule

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def load_json_avail():
    with open(os.path.join(DATA_DIR, "availability.json"), encoding="utf-8") as f:
        return f.read()


def load_txt_avail():
    with open(os.path.join(DATA_DIR, "availability.txt"), encoding="utf-8") as f:
        return f.read()


class TestFindCommonSlots(unittest.TestCase):

    def _check_top3(self, result, label=""):
        self.assertEqual(result["message"], "", f"{label} message should be empty: {result['message']}")
        slots = result["slots"]
        self.assertEqual(len(slots), 3, f"{label} should return 3 slots, got {slots}")

        # 1위: 수 18:00-20:00 (120분, 4명)
        self.assertEqual(slots[0]["요일"], "수", f"{label} 1위 요일")
        self.assertEqual(slots[0]["시작"], "18:00", f"{label} 1위 시작")
        self.assertEqual(slots[0]["끝"], "20:00", f"{label} 1위 끝")
        self.assertEqual(slots[0]["분"], 120, f"{label} 1위 분")
        self.assertEqual(slots[0]["인원"], 4, f"{label} 1위 인원")
        self.assertEqual(slots[0]["빠지는 사람"], [], f"{label} 1위 빠지는 사람")

        # 2위: 월 16:00-17:00 (60분, 4명)
        self.assertEqual(slots[1]["요일"], "월", f"{label} 2위 요일")
        self.assertEqual(slots[1]["시작"], "16:00", f"{label} 2위 시작")
        self.assertEqual(slots[1]["끝"], "17:00", f"{label} 2위 끝")
        self.assertEqual(slots[1]["분"], 60, f"{label} 2위 분")
        self.assertEqual(slots[1]["인원"], 4, f"{label} 2위 인원")
        self.assertEqual(slots[1]["빠지는 사람"], [], f"{label} 2위 빠지는 사람")

        # 3위: 목 20:00-21:00 (60분, 4명)
        self.assertEqual(slots[2]["요일"], "목", f"{label} 3위 요일")
        self.assertEqual(slots[2]["시작"], "20:00", f"{label} 3위 시작")
        self.assertEqual(slots[2]["끝"], "21:00", f"{label} 3위 끝")
        self.assertEqual(slots[2]["분"], 60, f"{label} 3위 분")
        self.assertEqual(slots[2]["인원"], 4, f"{label} 3위 인원")
        self.assertEqual(slots[2]["빠지는 사람"], [], f"{label} 3위 빠지는 사람")

    def test_json_input(self):
        """데모 1-1: JSON 입력으로 Top 3 검증"""
        avail = load_json_avail()
        result = compute_common_slots(avail)
        self._check_top3(result, "JSON입력")

    def test_txt_input(self):
        """데모 1-1: TXT 입력으로 Top 3 검증"""
        avail = load_txt_avail()
        result = compute_common_slots(avail)
        self._check_top3(result, "TXT입력")

    def test_table_included(self):
        """table 필드가 있고 비어 있지 않음"""
        avail = load_json_avail()
        result = compute_common_slots(avail)
        self.assertIn("table", result, "table 키 없음")
        self.assertTrue(len(result["table"]) > 0, "table이 비어 있음")

    def test_table_header(self):
        """table 첫 줄에 요일과 시간 헤더가 있음"""
        avail = load_json_avail()
        result = compute_common_slots(avail)
        table = result["table"]
        first_line = table.splitlines()[0]
        self.assertIn("요일", first_line)
        self.assertIn("10시", first_line)

    def test_table_full_rows(self):
        """table에 월~금 5개 행이 있음"""
        avail = load_json_avail()
        result = compute_common_slots(avail)
        table = result["table"]
        for day in ["월", "화", "수", "목", "금"]:
            self.assertIn(f"| {day} |", table, f"{day} 행 없음")

    def _check_table_cell(self, table: str, day: str, hour: int, expected_prefix: str):
        """특정 요일·시간 칸이 expected_prefix(🟩/🟨/⬜)로 시작하는지 확인."""
        lines = table.splitlines()
        # 헤더 줄에서 시간 열 인덱스 파악
        header = lines[0]
        cols = [c.strip() for c in header.split("|")]
        hour_str = f"{hour}시"
        try:
            col_idx = cols.index(hour_str)
        except ValueError:
            self.fail(f"{hour_str} 열이 헤더에 없음. 헤더: {header}")

        # 해당 요일 행 찾기
        for line in lines:
            parts = [c.strip() for c in line.split("|")]
            if len(parts) > 1 and parts[1] == day:
                cell = parts[col_idx]
                self.assertTrue(
                    cell.startswith(expected_prefix),
                    f"{day} {hour}시 셀={cell!r}, 예상 prefix={expected_prefix!r}"
                )
                return
        self.fail(f"{day} 행을 table에서 찾지 못했음")

    def test_table_all_green_cells(self):
        """🟩 칸이 월16시, 수18시, 수19시, 목20시, 금14시 다섯 곳뿐 (answers.md 1-0)"""
        avail = load_json_avail()
        result = compute_common_slots(avail)
        table = result["table"]

        green_expected = [("월", 16), ("수", 18), ("수", 19), ("목", 20), ("금", 14)]
        for day, hour in green_expected:
            self._check_table_cell(table, day, hour, "🟩")

        # 🟩 칸이 정확히 5개인지 확인
        green_count = sum(1 for line in table.splitlines()
                          if any(c.strip().startswith("🟩") for c in line.split("|")))
        self.assertEqual(green_count, 5, f"🟩 칸이 5개여야 하는데 {green_count}개")

    def test_table_legend(self):
        """table 마지막 줄에 범례가 있음"""
        avail = load_json_avail()
        result = compute_common_slots(avail)
        table = result["table"]
        last_line = table.splitlines()[-1]
        self.assertIn("🟩 전원 가능", last_line)

    def test_partial_overlap_slot(self):
        """부분 겹침: 월 14:00-15:00 하나, 60분, 2명, 빠지는 사람 ["다은"]"""
        avail_json = json.dumps({
            "가은": {"월": ["13:00-15:00"]},
            "나은": {"월": ["14:00-16:00"]},
            "다은": {"월": ["17:00-18:00"]},
        }, ensure_ascii=False)
        result = compute_common_slots(avail_json, min_minutes=60)
        # 전원 가능 구간 없음 → message에 안내 포함
        self.assertIn("모두 되는 시간이 없습니다", result["message"])
        slots = result["slots"]
        self.assertEqual(len(slots), 1, f"슬롯 1개여야 함: {slots}")
        s = slots[0]
        self.assertEqual(s["요일"], "월")
        self.assertEqual(s["시작"], "14:00")
        self.assertEqual(s["끝"], "15:00")
        self.assertEqual(s["분"], 60)
        self.assertEqual(s["인원"], 2)
        self.assertEqual(s["빠지는 사람"], ["다은"])


class TestBackwardSchedule(unittest.TestCase):

    def test_default_ratio(self):
        """데모 1-3: 2026-11-27 ~ 2026-12-10, research_ratio=0.4"""
        result = compute_backward_schedule("2026-11-27", "2026-12-10")
        self.assertEqual(result["message"], "", f"message: {result['message']}")
        sched = result["schedule"]
        self.assertEqual(len(sched), 4)

        self.assertEqual(sched[0]["작업"], "자료조사")
        self.assertEqual(sched[0]["시작일"], "2026-11-27")
        self.assertEqual(sched[0]["종료일"], "2026-12-01")
        self.assertEqual(sched[0]["일수"], 5)

        self.assertEqual(sched[1]["작업"], "발표 초안")
        self.assertEqual(sched[1]["시작일"], "2026-12-02")
        self.assertEqual(sched[1]["종료일"], "2026-12-04")
        self.assertEqual(sched[1]["일수"], 3)

        self.assertEqual(sched[2]["작업"], "PPT 제작")
        self.assertEqual(sched[2]["시작일"], "2026-12-05")
        self.assertEqual(sched[2]["종료일"], "2026-12-08")
        self.assertEqual(sched[2]["일수"], 4)

        self.assertEqual(sched[3]["작업"], "발표 리허설")
        self.assertEqual(sched[3]["시작일"], "2026-12-09")
        self.assertEqual(sched[3]["종료일"], "2026-12-09")
        self.assertEqual(sched[3]["일수"], 1)

    def test_table_matches_schedule(self):
        """table이 schedule과 같은 값을 그대로 담고 있음 (모델이 그대로 옮기게)"""
        result = compute_backward_schedule("2026-11-27", "2026-12-10")
        table = result["table"].splitlines()
        self.assertEqual(table[0], "| 작업 | 시작일 | 종료일 | 일수 |")
        self.assertEqual(table[2], "| 자료조사 | 2026-11-27 | 2026-12-01 | 5 |")
        self.assertEqual(table[-1], "| 발표 리허설 | 2026-12-09 | 2026-12-09 | 1 |")

    def test_rehearsal_always_one_day_before(self):
        """비율과 상관없이 리허설은 발표 전날 하루 (녹화본의 '리허설 2일'은 도구 결과가 아님)"""
        for r in (0.2, 0.3, 0.4, 0.5, 0.6):
            last = compute_backward_schedule("2026-11-27", "2026-12-10", research_ratio=r)["schedule"][-1]
            self.assertEqual((last["시작일"], last["종료일"], last["일수"]), ("2026-12-09", "2026-12-09", 1))

    def test_ratio_0_5(self):
        """데모 1-3: research_ratio=0.5 재호출"""
        result = compute_backward_schedule("2026-11-27", "2026-12-10", research_ratio=0.5)
        self.assertEqual(result["message"], "", f"message: {result['message']}")
        sched = result["schedule"]
        self.assertEqual(len(sched), 4)

        self.assertEqual(sched[0]["작업"], "자료조사")
        self.assertEqual(sched[0]["시작일"], "2026-11-27")
        self.assertEqual(sched[0]["종료일"], "2026-12-02")
        self.assertEqual(sched[0]["일수"], 6)

        self.assertEqual(sched[1]["작업"], "발표 초안")
        self.assertEqual(sched[1]["시작일"], "2026-12-03")
        self.assertEqual(sched[1]["종료일"], "2026-12-05")
        self.assertEqual(sched[1]["일수"], 3)

        self.assertEqual(sched[2]["작업"], "PPT 제작")
        self.assertEqual(sched[2]["시작일"], "2026-12-06")
        self.assertEqual(sched[2]["종료일"], "2026-12-08")
        self.assertEqual(sched[2]["일수"], 3)

        self.assertEqual(sched[3]["작업"], "발표 리허설")
        self.assertEqual(sched[3]["시작일"], "2026-12-09")
        self.assertEqual(sched[3]["종료일"], "2026-12-09")
        self.assertEqual(sched[3]["일수"], 1)

    def test_invalid_ratio(self):
        """research_ratio 범위 밖이면 schedule=[] + message"""
        result = compute_backward_schedule("2026-11-27", "2026-12-10", research_ratio=0.7)
        self.assertEqual(result["schedule"], [])
        self.assertIn("0.2~0.6", result["message"])

    def test_invalid_date(self):
        """날짜 형식 오류"""
        result = compute_backward_schedule("2026/11/27", "2026-12-10")
        self.assertEqual(result["schedule"], [])
        self.assertIn("형식", result["message"])


if __name__ == "__main__":
    unittest.main()
