# 이부프로펜 실행 결과

보고서가 인용하는 근거가 전부 이 폴더에 있다. 이 README 를 빼고 파일 143개다. 모델을 다시 돌리지 않아도
보고서의 어떤 수치든 여기까지 따라올 수 있도록 원본 출력을 그대로 남겼다.

보고서 본문 수치 270개가 모두 이 폴더의 파일에 있는 값임을 `check_numbers.py` 로 확인했다.
검사 기록은 [`raw/number_check.json`](raw/number_check.json) 에 있다.

## 어디부터 보나

| 알고 싶은 것 | 파일 |
|---|---|
| 한눈에 보는 전체 결과 | [`summary.json`](summary.json) |
| 추가 분석 네 가지 요약 | [`extra_summary.json`](extra_summary.json) |
| 완성된 보고서와 그 생성 기록 | [`report/`](report/) |
| 쓴 모델의 버전·커밋·체크포인트 | [`raw/model_versions.json`](raw/model_versions.json) |
| 보고서를 쓴 Solar 호출 설정 | [`raw/model_settings.json`](raw/model_settings.json) |

## 폴더

| 경로 | 내용 |
|---|---|
| [`raw/`](raw/) | 모델이 낸 **원본 출력과 오류**. 가공하지 않았다 |
| [`raw/mopac/`](raw/mopac/) | MOPAC 작업 파일 80개 — 구조 20개 × `.mop` 입력 / `.out` 출력 / `.arc` 요약 / `.sdf` 좌표 |
| [`tables/`](tables/) | 보고서가 인용하는 CSV 9개. `raw/` 에서 뽑아 만든다 |
| [`report/`](report/) | 보고서가 만들어진 자리 — 본문 `report.md`, `report.docx`, `report.pdf`, 그림 6장, 생성 기록 `generation_log.json` |
| [`synthex/`](synthex/) | SynthEx 실행 산출물 8개 (전략·경로·분석·매니페스트) |
| [`harness/`](harness/README.md) | 같은 Skill 을 OpenCode 로 돌린 결과와 비교 — [README 있음](harness/README.md) |

**`report/` 의 DOCX·PDF 는 저장소 루트의 [`report/`](../../report/) 와 같은 파일이다.**
바이트까지 같고 DOCX 의 SHA-256 은 양쪽 모두 `c7ae95b13ebf…` 다. **채점은 루트의
`report/` 를 보면 된다.** 이쪽을 함께 둔 것은 본문 마크다운과 생성 기록, 그림 원본이
옆에 있어야 보고서가 어느 근거에서 나왔는지 확인할 수 있기 때문이다.

## 바로 아래 파일

| 파일 | 내용 |
|---|---|
| `input.json` | 대상 물질 입력 — 이름, SMILES, 선정 이유 |
| `summary.json` | 경로·조건·수율·모델을 한 파일로 모은 종합 결과 |
| `extra_summary.json` | 추가 분석 — MOPAC, 입체, EPI Suite, 하네스 비교 |
| `synthex_summary.json` | SynthEx 실행 요약 (`run_id`, 단계별 소요 시간, 쓴 LLM) |
| `names.json` | SMILES → 한국어·영어 이름 대응표. 분자식은 RDKit 으로 확인 |
| `step_classes.json` | 네 단계의 반응 유형 분류 |
| `step_notes.md` | 그 분류의 근거를 단계마다 풀어 쓴 글 |
| `steric_sites.json` | 입체 지표를 잴 반응 중심 자리를 SMARTS 로 지정한 파일 |

## 모델이 낸 값과 사람이 붙인 해석의 구분

지침서가 요구하는 구분이라 폴더 수준에서 한 번 더 적는다.

**모델 출력은 `raw/` 와 `synthex/` 에만 있다.** `tables/` 는 그걸 옮겨 담은 것이고,
`report/` 는 그걸 읽은 Solar Pro 4 가 쓴 것이다.

**사람이 쓴 파일은 셋이다.** `step_classes.json`, `step_notes.md`, `steric_sites.json`.
AiZynthFinder 가 적용한 USPTO 템플릿의 라벨이 네 단계 모두 `0.0 Unrecognized` 로 나와
**모델이 반응 유형을 알려주지 않았다.** 그래서 각 단계의 구조 변화를 직접 검토해 분류를
붙였고, 그 분류에 따라 어느 원자가 반응 중심인지도 사람이 정해 SMARTS 로 적었다. 원자
수지는 RDKit 으로 확인했지만 **분류 자체는 해석이지 모델 출력이 아니다.** 세 파일 모두
`note` 필드에 같은 내용을 적어 두었다.

**SynthEx 의 경로는 `gemini-3.1-pro-preview` 가 세운 것이다.** SynthEx 가 내부 계획
LLM 으로 그 모델을 쓴다. 보고서를 쓴 모델(Solar Pro 4)과도, 경로 탐색 모델
(AiZynthFinder)과도 다르다. `synthex_summary.json` 의 `llm_model` 에 남아 있다.

**수율은 예측값이지 실험 측정값이 아니다.** `raw/uspto_yield_results.json` 에는 예측과
함께 `_randomized` 음성 대조의 예측도 같이 들어 있다. 둘을 비교해야 모델이 입력에
반응했는지 알 수 있다. 9절의 실험 생성 엔탈피만 문헌값이고, 출처를 표에 적었다.

## 다시 만들려면

이 폴더를 직접 고치지 않는다. [`skill/SKILL.md`](../../skill/SKILL.md) 의 절차를 따른다.
보고서만 다시 만드는 가장 가벼운 재현은 루트 [README 의 재현 방법](../../README.md#-재현-방법)
에 있다 — 여기 근거가 전부 들어 있어서 모델을 설치하지 않고도 된다.
