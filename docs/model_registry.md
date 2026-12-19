# 모델 선정 및 검증 기록

실제로 실행한 모델만 적는다. 기계가 읽을 원본은
[`results/ibuprofen/raw/model_versions.json`](../results/ibuprofen/raw/model_versions.json)이며,
이 문서는 그것을 사람이 읽기 좋게 옮긴 것이다.

분야마다 모델을 둘씩 돌렸다. 한 모델의 출력을 사실로 받아들이지 않고 서로 견주기 위해서다.

| 분야 | 모델 | 버전·커밋 | 실행 | 비고 |
|---|---|---|---|---|
| 합성 경로 | AiZynthFinder | 4.4.1 | ✅ | 최종 경로의 출처 |
| 합성 경로 | SynthEx | `e4ff392`+dirty | ✅ | 비교용. 보고서 3절 |
| 반응 조건 | ASKCOS v2 context_recommender | `d3422bf` | ✅ | 시약·용매·온도 |
| 반응 조건 | Parrot | `0fb2325` | ✅ | 촉매·용매·시약. 온도는 예측 안 함 |
| 수율 | Yield-BERT (rxn_yields) | `d9e6b87` | ✅ | **적용 불가 판정** |
| 수율 | DRFP + RandomForest | 0.3.7 / `f3b7134` | ✅ | **적용 불가 판정** |
| 양자화학 | MOPAC | 23.2.6 (PM7) | ✅ | NIST 실험값으로 검증 |
| 물성 | EPI Suite | 4.11 (EPA CTS REST) | ✅ | 내려받은 판은 GUI 전용이라 REST 사용 |
| 수율 | Yield-BERT USPTO | `trained_models/uspto` (gram·milligram 무작위 분할) | ✅ | 보고한 단계별 수율. 반응 부류에 묶이지 않아 이 경로에 적용 가능 |
| 보고서 | Solar Pro 4 | `solar-pro-4-260806` | ✅ | 본문 전체를 단독 작성 |

## 경로

**AiZynthFinder 4.4.1** — `pip install aizynthfinder==4.4.1`, conda 환경 `aizynth`(Python 3.10).
확장 정책 `uspto`(`uspto_model.onnx` + `uspto_templates.csv.gz`), 필터 정책
`uspto_filter_model.onnx`, 재고 `zinc_stock.hdf5`. 이 자산들은 용량 때문에 저장소에 넣지
않았고 공식 배포처에서 받아 `_models/` 아래에 둔다. 난수 고정 필드가 없어
`random.seed()`와 `np.random.seed()`를 전역으로 설정해 재현성을 확보했다.

**SynthEx** — `manuscript` 프로필. LLM은 `gemini-3.1-pro-preview`를 BAZE 게이트웨이로 호출했다.
SynthEx가 쓰는 `google-genai` SDK가 `GOOGLE_GEMINI_BASE_URL`을 읽으므로 **SynthEx의 LLM
호출 코드는 고치지 않고** 환경변수만 돌렸다. AiZynthFinder 보완 단계는 껐다. 경로 탐색은
AiZynthFinder로 따로 확보했고, SynthEx는 전략 우선 방식이 어떤 경로를 내는지 비교하는
용도였기 때문이다. 5단계 전부 완료, LLM 호출 18회.

> **로컬 수정 1건** — `src/synthex/artifacts.py` 4곳에 `encoding="utf-8"`과 `newline="\n"`을
> 지정했다. `write_checkpoint`가 digest를 LF 기준으로 계산하는데 Windows 텍스트 모드가 LF를
> CRLF로 바꿔 저장해, 같은 내용인데도 체크포인트를 다시 읽지 못했다. Windows 호환성 문제이며
> 예측 로직은 바꾸지 않았다.

## 조건

**ASKCOS v2** — 공식 배포는 Docker 이미지이지만 Dockerfile이 설치하는 것과 같은 스택
(Python 3.8.17 + rdkit 2020.09.5 + tensorflow-cpu 2.7.4)을 conda 환경으로 직접 만들어
`uvicorn app.main:app --host 127.0.0.1 --port 8901`로 띄웠다. `POST /api/v2/condition/FP`.

> **온도 단위는 켈빈이다.** 그리고 `score`는 **반응물별 점수의 곱이지 수율이 아니다.**
> 보고서에서 수율처럼 읽히지 않도록 4절에 명시했다.

**Parrot** — 체크포인트 `Parrot_train_in_USPTO_Condition_enhance`, 설정
`config_inference_use_uspto.yaml`. **공개 USPTO 설정은 온도를 예측하지 않는다.** 점수는 빔 서치
로그 확률 순위이며 수율이 아니다. 출력 CSV는 블록의 첫 줄에만 `rxn_smiles`가 있어 전방 채움이
필요하다.

> **로컬 수정 2건** — `inference.py`의 `parallel_apply`를 `apply`로 바꿨다(pandarallel이 Windows
> spawn에서 작업자 프로세스로 함수를 넘기지 못한다). 원본은 같은 위치에 `*.orig`로 보존했다.
> 둘 다 Windows 호환성·라이브러리 버전 문제이며 예측 로직은 건드리지 않았다.

## 수율 — 두 모델 모두 적용 불가

| 모델 | 학습 데이터 | 이 경로에 적용 가능한가 |
|---|---|---|
| Yield-BERT | Buchwald–Hartwig C–N 짝지음 | ❌ |
| DRFP + RandomForest | AstraZeneca ELN | ❌ |

두 모델 모두 Buchwald–Hartwig 계열로 학습됐다. 이 경로의 4개 단계는 거기에 속하지 않는다.
입력을 넣으면 숫자가 나오지만 그 숫자는 수율이 아니다. 그래서

- 수율로 보고하지 않고 **진단값으로만** 기록했다
- 단계 수율을 **곱해 전체 수율을 만들지 않았다**
- 수율로 **경로를 고르거나 순위를 매기지 않았다**

판정 근거는 보고서 5절에 있다. 값이 없는 칸은 비워 두지 않고 "예측하지 못함" 또는
"판정하지 않음"으로 적었다.

## 추가 분석 도구

**MOPAC 23.2.6** — conda-forge. PM7, 키워드 `PM7 EF PRECISE GNORM=0.5`. 구조는 RDKit
ETKDGv3(seed 42, 20개 구조)로 만들고 MMFF94s로 추린 뒤 최저 에너지 구조를 넘겼다. 20종 전부 수렴.

> **PM7을 그대로 믿지 않았다.** NIST Chemistry WebBook의 기체상 생성 엔탈피 14종과 먼저
> 대조했더니 평균 절대 오차 4.74 kcal/mol, 그 중 수소 분자가 −32.01 kcal/mol로 유독 컸다
> (정의상 0이어야 한다). 이 때문에 3·4단계의 발열/흡열 **부호가 뒤집혔다.** PM7만 쓴 값과
> 실험값으로 보정한 값을 **둘 다** 보고한다.

**EPI Suite 4.11** — 공식 설치본은 GUI 전용이라 자동 실행이 불가능했다. 같은 4.11판을 제공하는
EPA CTS REST(`https://qed.epa.gov/cts/rest/epi/run`)를 썼다. 무기물·강염기 등 적용 범위를 벗어난
6종은 질의하지 않고 범위 밖으로 표시했고, 서비스가 값을 주지 않은 종은 "추정값 없음"으로 남겼다.

## 보고서

**Solar Pro 4** (Upstage 공개 id `solar-pro-4-260806`, 2026-08-06) — BAZE 게이트웨이의 OpenAI 호환 엔드포인트에 `solar-pro4` 로 요청, 온도 0.2. 게이트웨이는 날짜 없는 별칭만 돌려주므로 어느 스냅숏이 응답했는지는 확인하지 못했다.
13개 절을 각각 호출해 작성했고 절마다 모델·토큰·근거 해시를
[`generation_log.json`](../results/ibuprofen/report/generation_log.json)에 남겼다.

**본문은 사람이 고치지 않았다.** 문장이 어색할 때는 Skill의 지시문을 고치고 다시 생성했으며
실제로 세 번 그렇게 했다. 보고서 작성에 다른 LLM을 쓰지 않았다.
