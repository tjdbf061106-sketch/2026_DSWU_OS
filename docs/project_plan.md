# 계획과 실제

초기 계획에서 미정이던 항목이 실제로 무엇으로 정해졌는지 기록한다. 완료 기준은 루트
[`README.md`](../README.md)의 체크리스트에서 추적한다.

## 결정된 항목

| 계획 단계의 미확정 사항 | 실제 결정 |
|---|---|
| 최종 대상 물질 및 선정 이유 | 이부프로펜. AiZynthFinder 기본 설정에서 재고로 완결되는 4단계 경로가 최상위로 나왔고, 목표 분자가 ZINC 재고에 없어 설정 변경 없이 다단계 경로를 얻을 수 있었다 |
| 경로 예측 모델 조합 | AiZynthFinder 4.4.1 + SynthEx |
| 조건 예측 모델 조합 | ASKCOS v2 context_recommender + Parrot |
| 수율 예측 모델과 학습 데이터 | Yield-BERT(Buchwald–Hartwig) + DRFP/RandomForest(AstraZeneca ELN). **둘 다 이 경로에 적용 불가로 판정** |
| 외부 자산의 라이선스·다운로드 방법 | [`docs/model_registry.md`](model_registry.md)에 저장소·커밋·설치 명령을 기록. 가중치와 재고 파일은 저장소에 넣지 않음 |
| 최종 보고서 형식 | DOCX(제출본)와 PDF를 함께 생성. 19쪽 |
| 선택 추가 분석 | **네 가지 전부 수행** — MOPAC, 3D 입체, EPI Suite, 하네스 비교 |

## 실행 환경

모델마다 의존성이 충돌해 conda 환경을 일곱 개로 나눴다. 목록과 버전은
[`skill/SKILL.md`](../skill/SKILL.md)의 환경 표에 있다. 후처리 환경의 패키지는
[`requirements.txt`](../requirements.txt)에 고정했다.

## 결과 보존 위치

계획 단계에서는 `runs/<run-id>/`를 쓰기로 했으나, 실제로는 물질 이름을 쓰는
`results/<물질>/`로 정리했다. 실행이 한 물질에 대한 하나의 완결된 산출물이었기 때문이다.

| 경로 | 내용 |
|---|---|
| `results/<물질>/raw/` | 모델이 낸 원본 출력과 오류, 모델 버전 기록 |
| `results/<물질>/tables/` | 보고서가 인용하는 CSV |
| `results/<물질>/report/` | 생성된 보고서와 절별 생성 기록 |
| `results/<물질>/harness/` | 다른 하네스로 재실행한 결과 |

실패한 실행도 오류 메시지와 표준 출력을 함께 보존하며, 없는 결과를 지어내지 않는다.
