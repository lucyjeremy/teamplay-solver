# 팀플 해결사 (Teamplay Solver)

숙명여대 AI센터 x IBM Campus Agent Hackathon (2026-11-27) · 팀 숙련자들

팀 프로젝트를 하는 사람과 팀을 지도·평가하는 사람(교수, 팀장 등) 누구나 쓰는 watsonx Orchestrate 멀티 에이전트. 주제 추천부터 회의 시간·역할·일정, 회의록·카톡 기반 현재 팀 기여도 리포트, 독촉 메시지까지 만든다.

## 구조 (총괄 1 + 협력 에이전트 5, 11/27 시연 기준)
- tp_supervisor (총괄): 요청을 보고 아래 5개에게 맡기고, 받은 답을 고치지 않고 보여줌
- topic_helper_1: 팀플 주제 추천
- tp_plan: 회의 시간·역할·일정 (도구 find_common_slots, backward_schedule, Bob으로 Python 제작)
- tp_track: 회의 정리 + 현재 팀 기여도 리포트 (Knowledge: data/course_guide.txt)
- kakao_nudge: 일을 안 한 팀원에게 보낼 메시지 (agents/message_agent.md는 해커톤 전 초안)
- tp_report: 기여도 리포트를 모은 최종 보고서

## 해커톤 후 개선
- tools/contribution_score.py: 기여도 점수 계산 도구 (완료 2점 + 참석 1점, 기여도 = 내 점수 ÷ 팀 전체). 시연 때 모델이 직접 계산해 숫자가 틀리던 문제 해결. 테스트: `python -m unittest discover tests`
- agents/report_agent_addon.md: tp_report에 도구를 연결하는 추가 지시문
- tools/backward_schedule.py: 결과에 완성된 일정표 table 추가 (모델이 날짜를 지어내지 않게)
- agents/plan_agent.md: 일정표는 도구 table 그대로, research_ratio 0.4 고정, 강점 겹침·없음 규칙 추가
- agents/supervisor.md: 원본 JSON 출력 방지, tp_report에 리포트 전달 규칙 추가

## 실행 방법
1. Orchestrate ADK 연결: `orchestrate env activate <환경 이름>` (API 키는 `.env.example`을 복사한 `.env`나 ADK 설정에만 둔다. 저장소에 올리지 않는다)
2. 도구 등록: `orchestrate tools import -k python -f tools/<도구>.py -r requirements.txt`
3. 에이전트: Orchestrate 화면에서 만들고 `agents/*.md`의 Description·Instructions를 그대로 붙여 넣는다. tp_supervisor의 Agents 탭에 협력 에이전트 5개를 연결
4. 고칠 때마다 Create version(1.0.0 → 1.0.1 …) → Deploy 해야 Chat에 반영된다
5. 시연: `final_demo_flow.txt`의 Demo 1~6을 tp_supervisor 새 대화에 차례로 붙여 넣는다. 기대 결과는 같은 파일 맨 아래 메모와 `answers.md`
6. 테스트: `python -m unittest discover tests` (표준 라이브러리만 사용)

## 알려진 한계 (11/27 시연 기준)
- 같은 입력이라도 실행마다 출력이 조금씩 달라진다 (모델: GPT-OSS 120B). 숫자 계산은 도구에 맡겨야 안정적이다
- 녹화본 일정표(자료조사 4일·리허설 2일 등)는 backward_schedule이 낼 수 없는 값이었다. 리허설은 항상 1일이므로 모델이 도구 결과를 옮기지 않고 직접 쓴 것 → 도구가 완성된 table을 돌려주고 지시문에서 "table을 그대로" 보여주게 수정 (시간표 문제를 고친 방식과 같음), research_ratio 0.4 고정
- tp_report의 기여도 %를 모델이 직접 계산해 틀렸다 → `tools/contribution_score.py` 추가
- 카톡 캡처(이미지 PDF)는 읽지 못할 수 있어 최종 시연에서 제외했다

## 폴더
- data/ : 가상 팀원 4명(가은·나은·다은·라은) 자료, 과제 안내(course_guide.txt)
- agents/ : 각 에이전트의 description·instructions (Orchestrate 화면에 그대로 붙여 넣기)
- demo_inputs.txt : 해커톤 전 데모 입력 문장
- final_demo_flow.txt : 최종 시연 입력(Demo 1~6, 그대로 복사해 쓰는 녹화용) / final_demo_inputs.txt : 아연 님 시연 입력
- .bob/ : Bob용 프로젝트 규칙과 도구 제작 지침(SKILL.md)
- answers.md : 테스트 정답표
- tools/ : Orchestrate에 등록한 Python 도구 (find_common_slots, backward_schedule = Bob 제작·11/27 배포본 / contribution_score = 해커톤 후 추가)
- tests/ : 도구 테스트 18개 (`python -m unittest discover tests`, ADK 없이도 실행됨)
