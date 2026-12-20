# 계산 증거는 여기가 아니라 `results/ibuprofen/` 에 있다

이 폴더에는 이 안내문뿐이다. 찾으시는 계산 증거는 전부
**[`results/ibuprofen/`](../results/ibuprofen/README.md)** 에 있다. 파일 143개다.

| 찾는 것 | 가는 곳 |
|---|---|
| 모델이 낸 원본 출력과 오류 | [`results/ibuprofen/raw/`](../results/ibuprofen/raw/) |
| 단계별 개수·판정이 든 표 | [`results/ibuprofen/tables/`](../results/ibuprofen/tables/) |
| 그림 원자료 | [`results/ibuprofen/report/figures/`](../results/ibuprofen/report/figures/) |
| 보고서 생성 기록 | [`results/ibuprofen/report/generation_log.json`](../results/ibuprofen/report/generation_log.json) |
| 수치 검증 기록 | [`results/ibuprofen/raw/number_check.json`](../results/ibuprofen/raw/number_check.json) |
| 실패하거나 적용 범위 밖이던 모델 | [`results/ibuprofen/tables/model_checks.csv`](../results/ibuprofen/tables/model_checks.csv) |

## 왜 이름이 다른가

작업지침서 2절이 요구하는 최종 제출물은 `skill/` 과 `report/` 두 개이고, 9절의
디렉터리 트리는 제목부터 `[구현 제안 — 필수 구조 아님]` 이다. 계산 증거 폴더의
이름은 정해 주지 않았다.

대상 물질이 늘어날 때 `results/<물질>/` 로 나란히 놓을 수 있도록 지었다. 지금은
이부프로펜 하나다.

수업 실습 자료의 `experiment/` 에 해당하는 것이 `results/ibuprofen/` 이다.
빈손으로 돌아가지 않도록 이 안내문만 둔다.
