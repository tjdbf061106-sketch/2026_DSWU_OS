---
name: ai-drug-synthesis-report
description: 물질 이름과 SMILES를 받아 합성 경로·반응 조건·수율 예측 모델 여섯 개를 실행하고, 그 출력만 근거로 구조 이미지가 들어간 한국어 합성 보고서(20쪽 이하)를 Solar Pro 4로 작성한다. 보고서를 쓰는 모델은 solar-pro4, reasoning_effort 는 보내지 않는다(추론 끔). 약물의 합성 경로 예측, 조건·수율 모델 결과 정리, 합성 보고서 작성에 사용한다.
---

# 보고서를 쓰는 모델과 설정 — 바꾸지 말 것

재현 실행을 하는 사람이 가장 먼저 읽어야 하는 부분이다. 아래가 제출본을 만든 설정이고,
**이 값을 그대로 쓰면 보고서 구성이 재현된다.** 자세한 설명은 문서 끝의 "Solar 호출 설정".

| 항목 | 값 |
| --- | --- |
| 모델 | **`solar-pro4`** (Upstage 응답은 `solar-pro4-260806` 으로 되돌려준다) |
| 추론 | **끈다.** `reasoning_effort` 필드를 **보내지 않는다** |
| temperature | `0.2` |
| max_tokens | `4096` |

```
.venv/Scripts/python.exe skill/scripts/generate_report.py \
    --dir results/<이름> --out results/<이름>/report \
    --endpoint https://api.upstage.ai/v1/chat/completions --api-key-env UPSTAGE_API_KEY
```

`--reasoning-effort` 의 기본값은 `off` 이고, `off` 는 "추론을 끈다"가 아니라 **"필드를 아예
보내지 않는다"** 는 뜻이다. 제출본의 `generation_log.json` 을 보면 열네 절 전부
`reasoning_tokens` 가 0 이다.

**추론을 켜서 돌리려는 경우 반드시 읽을 것.** Solar Pro 4 는 추론 토큰을 `max_tokens`
예산에서 쓴다. 이 보고서의 절들은 프롬프트가 3,000 토큰을 넘고 답도 길어서, 추론을 켜면
예산이 먼저 바닥나고 **본문이 비어서(`content: null`) 돌아온다.** 실제로 측정했다.

| 설정 | 결과 |
| --- | --- |
| `reasoning_effort` 없음, `max_tokens` 4,096 | 열네 절 전부 정상 (**제출본**) |
| `reasoning_effort=max`, `max_tokens` 4,096 | 첫 절부터 본문 없음 |
| `reasoning_effort=max`, `max_tokens` 16,384 | 여섯 절까지 되고 일곱째에서 본문 없음 |
| `reasoning_effort=max`, `max_tokens` 65,536 | 열네 절 전부 정상. 추론 69,999 토큰, 10.2 분 |

그래서 `--reasoning-effort` 를 켜면서 `--max-tokens` 를 따로 주지 않으면
`generate_report.py` 가 **예산을 65,536 으로 알아서 올리고** 그 사실을 알린다. 직접 낮은
값을 준 경우에는 말없이 바꾸지 않고 멈춘다. 본문이 비어 오면 그 자리에서 멈추므로 빈 절이
조용히 보고서에 들어가는 일은 없다.

한 절의 추론만으로 9,874 토큰까지 간 적이 있다. 예산은 그 추론과 답을 **함께** 담아야 한다.

**`solar-mini-4-5` 로 돌리는 경우** 모델 이름은 `--model solar-mini-4-5` 다
(`solar-mini4.5` 나 `solar-mini` 는 Upstage 가 받지 않는다). 같은 Skill 로 돌아가지만
제출본을 만든 모델은 `solar-pro4` 다.

# 입력

| 항목 | 필수 | 예 |
|---|---|---|
| 물질 이름(영문 소문자) | 필수 | `ibuprofen` |
| 물질 이름(한국어) | 필수 | 이부프로펜 |
| SMILES | 필수 | `CC(C)Cc1ccc(cc1)C(C)C(=O)O` |
| 선정 이유 | 필수 | 탐색 결과로 설명할 수 있는 내용만 쓴다 |

`results/<영문이름>/input.json`에 `name`, `name_ko`, `smiles`, `selection_rationale`로 적는다.
SMILES를 RDKit으로 읽지 못하거나 이름과 구조가 맞지 않으면 멈추고 사용자에게 알린다.

# 작업 폴더

```
results/<이름>/
  input.json              입력
  raw/                    모델 원본 출력. 만든 뒤에는 고치지 않는다
  synthex/                SynthEx 실행 산출물(manifest, strategies, routes, analyses)
  names.json              화합물·반응 유형 이름. 확인한 이름만 넣는다
  step_classes.json       단계별 반응 유형 배정과 예상 부산물. 사람이 쓴다
  step_notes.md           annotate_steps.py 가 만든다
  summary.json, tables/   collect_results.py 가 만든다
  synthex_summary.json    collect_synthex.py 가 만든다
  report/                 report.md, report.docx, report.pdf, figures/, generation_log.json
```

`raw/`에 둘 파일과 이름은 `results/ibuprofen/raw/`를 따른다.

# 실행 환경

의존성이 서로 충돌해 모델마다 환경을 따로 둔다. 모든 환경은 conda-forge 채널만 쓴다.

| 환경 | 파이썬 | 쓰는 곳 | 핵심 패키지 |
|---|---|---|---|
| `aizynth` | 3.10 | AiZynthFinder | aizynthfinder 4.4.1, onnxruntime |
| `askcos` | 3.8.17 | ASKCOS 서버 | rdkit 2020.09.5, tensorflow-cpu 2.7.4, fastapi, uvicorn |
| `parrot` | 3.9 | Parrot | torch 1.13.1+cpu, transformers 4.18.0, rxnfp |
| `yieldbert` | 3.8 | Yield-BERT | torch 1.5.1+cpu, transformers 2.11.0, simpletransformers 0.34.4 |
| `synthex` | 3.12 | SynthEx | synthex 0.1.0, google-genai |
| `mopac` | — | MOPAC 양자화학 계산 | mopac 23.2.6 (conda-forge) |
| `.venv` | 3.10 | 후처리 전체 | rdkit, drfp, scikit-learn, matplotlib, python-docx, pymupdf |

모델 가중치와 외부 자료는 저장소에 넣지 않는다. 받는 방법과 버전만 적는다.

# 비밀 관리

API 키는 환경 변수에만 둔다. 설정 파일, 산출물, 로그, 보고서 어디에도 키 값을 쓰지 않는다.
`generate_report.py`와 SynthEx는 환경 변수 이름만 받고 값은 기록하지 않는다.
LLM 호출을 게이트웨이로 보냈다면 경유 사실은 `model_versions.json`에 적되 키는 적지 않는다.

# 절차

단계마다 결과를 파일로 저장한다. 어느 단계든 실패하면 "실패했을 때"를 따른다.

1. **입력 점검** `input.json`을 만든다.
2. **경로 탐색**
   `<aizynth>/python.exe skill/scripts/run_aizynth.py --smiles <SMILES> --out results/<이름>/raw`
   기본 설정 결과와 채택 경로를 모두 남긴다. 같은 시드로 두 번 돌려 `route_reactions.json`의
   해시가 같은지 확인한다.
3. **반응 유형 배정** `step_classes.json`을 손으로 쓴 뒤
   `.venv/Scripts/python.exe skill/scripts/annotate_steps.py --dir results/<이름>`
   원자 수지와 예상 부산물이 맞는지 확인하고 `step_notes.md`를 만든다.
4. **조건 예측**
   ASKCOS 서버를 먼저 띄운다(`<askcos>/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8901`).
   `.venv/Scripts/python.exe skill/scripts/run_askcos.py --raw-dir results/<이름>/raw`
   `.venv/Scripts/python.exe skill/scripts/run_parrot.py --raw-dir results/<이름>/raw --parrot-root _models/Parrot --python <parrot>/python.exe`
5. **수율 예측**
   `<yieldbert>/python.exe skill/scripts/run_yieldbert.py --raw-dir results/<이름>/raw --repo _models/rxn_yields`
   `<yieldbert>/python.exe skill/scripts/run_uspto_yield.py --raw-dir results/<이름>/raw --repo _models/rxn_yields`
   **두 번째 명령을 빠뜨리지 않는다.** 첫 명령은 Buchwald–Hartwig 체크포인트만 쓰므로 그
   반응 부류가 아닌 경로에서는 수율이 하나도 나오지 않는다. 같은 저장소의 USPTO 체크포인트는
   반응 부류에 묶여 있지 않아 쓸 수 있다. 보고하는 수율은 두 번째 명령에서 나온다.
   `.venv/Scripts/python.exe skill/scripts/run_drfp.py --raw-dir results/<이름>/raw --repo _models/drfp`
6. **두 번째 경로 모델**
   `PYTHONUTF8=1 GOOGLE_GEMINI_BASE_URL=<게이트웨이> GEMINI_API_KEY=$<키 변수> <synthex>/python.exe -m synthex.cli plan "<SMILES>" --config skill/references/synthex.manuscript.local.yml --output results/<이름>/synthex --target-id <이름>`
7. **버전 기록** 모델마다 저장소, 버전 또는 커밋, 체크포인트, 지역 수정, 실행 여부를
   `raw/model_versions.json`에 쓴다.
8. **취합**
   `.venv/Scripts/python.exe skill/scripts/collect_results.py --dir results/<이름>`
   `.venv/Scripts/python.exe skill/scripts/collect_synthex.py --dir results/<이름>`
   `names_missing`에 나온 화합물은 `names.json`에 이름을 넣는다. 이름을 지어내지 않는다.
9. **추가 분석 — 양자화학** 먼저 실험값을 받아 둔다.
   `.venv/Scripts/python.exe skill/scripts/fetch_nist_heats.py --out skill/references/nist_heats_of_formation.json`
   `.venv/Scripts/python.exe skill/scripts/run_mopac.py --results-dir results/<이름> --mopac <mopac>/Library/bin/mopac.exe --reference skill/references/nist_heats_of_formation.json`
   PM7 값을 실험값과 맞춰 보고, 오차가 큰 작은 분자는 실험값으로 바꾼 반응 엔탈피도 함께 낸다.
   **PM7 값만 쓴 반응 엔탈피를 결론의 근거로 삼지 않는다.** 이부프로펜 경로에서는 그렇게 하면
   3단계와 4단계의 발열·흡열이 반대로 나온다.
10. **추가 분석 — 입체** `steric_sites.json`을 손으로 쓴 뒤
    `.venv/Scripts/python.exe skill/scripts/run_sterics.py --results-dir results/<이름>`
    SMARTS가 적어 둔 개수만큼 맞지 않으면 멈춘다. 9번이 저장한 PM7 최적화 구조를 그대로 쓴다.
11. **추가 분석 — 물성**
    `.venv/Scripts/python.exe skill/scripts/run_episuite.py --results-dir results/<이름>`
    ASKCOS 온도와 두 조건 모델의 1순위 용매를 함께 보아 끓는 조합을 찾는다.
12. **그림**
    `.venv/Scripts/python.exe skill/scripts/make_figures.py --dir results/<이름> --out results/<이름>/report/figures`
    `.venv/Scripts/python.exe skill/scripts/make_extra_figures.py --results-dir results/<이름> --out-dir results/<이름>/report/figures`
13. **추가 분석 취합**
    `.venv/Scripts/python.exe skill/scripts/collect_extra.py --results-dir results/<이름>`
14. **참고문헌 준비** 쓴 모델·방법·소프트웨어의 서지정보를
    `skill/references/bibliography.json` 에 적는다. **사람이 찾아 확인한 것만 적는다.**
    저자·연도·DOI 를 기억으로 쓰지 않는다. 확인하지 못한 항목은 지어내지 말고 저장소 주소와
    커밋으로만 적는다. 각 항목에 보고서의 어느 대목에 썼는지(`used_for`)를 함께 적는다.
15. **보고서 작성** Solar Pro 4로만 쓴다. 호출 설정을 바꾸지 않는다.
    ```
    .venv/Scripts/python.exe skill/scripts/generate_report.py \
        --dir results/<이름> --out results/<이름>/report \
        --endpoint https://api.upstage.ai/v1/chat/completions --api-key-env UPSTAGE_API_KEY
    ```
    이 명령이 쓰는 값이 곧 제출본을 만든 값이다. 아래 "Solar 호출 설정"을 읽고,
    바꿀 이유가 생기면 그 표부터 고친 뒤 보고서를 통째로 다시 만든다.
    BAZE API Gateway 로 부르려면 두 인자를 빼면 된다(그쪽이 기본값이다).
16. **하네스 비교(선택)** 같은 `SKILL.md`와 같은 근거를 다른 하네스에 주고 보고서를 만들게 한 뒤
    `.venv/Scripts/python.exe skill/scripts/compare_harnesses.py --a <A>/report.md --a-label <이름> --b <B>/report.md --b-label <이름> --out results/<이름>/raw/harness_comparison.json`
    문장이 글자까지 같을 필요는 없다. 절 제목, 수치, 그림, 표 캡션이 같으면 재현된 것으로 본다.
    비교할 때는 결과 폴더를 복사해서 쓰고 원래 폴더를 건드리지 않는다.
17. **점검과 변환**
    `.venv/Scripts/python.exe skill/scripts/check_numbers.py --report results/<이름>/report/report.md --dir results/<이름>`
    검사 기록은 `results/<이름>/raw/number_check.json` 에 저절로 남는다. 근거를 찾을 때는
    보고서 자신, `report/` 와 `harness/` 아래 파일, 그리고 보고서에서 읽어 만든 파일
    (`raw/number_check.json`, `raw/harness_comparison.json`) 을 뺀다. 이 둘을 빼지 않으면
    보고서 수치가 보고서에서 뽑아낸 목록과 일치하는 것만으로 통과한다.
    근거를 찾지 못한 수치가 0이 될 때까지 10번을 다시 한다. 그 뒤
    `.venv/Scripts/python.exe skill/scripts/md_to_docx.py results/<이름>/report/report.md results/<이름>/report/report.docx`
    쪽수를 세고 PDF 를 내보내는 일은 아래 스크립트가 한 번에 한다. **직접 명령을 짜지 마라.**
    ```
    powershell -NoProfile -ExecutionPolicy Bypass -File skill/scripts/page_count.ps1 \
        -Docx <절대경로>\report.docx -Pdf <절대경로>\report.pdf
    ```
    쪽수 한 줄만 찍는다. 그 값이 20 이하인지 확인한다. 경로는 반드시 절대경로로 준다.
    `python -c "import pymupdf; pymupdf.open('report.docx').page_count"` 처럼 DOCX 를 PDF 처럼
    열어 세면 안 된다. DOCX 는 쪽 나눔을 담고 있지 않아 실제와 다른 수가 나온다. 실제로 다른
    하네스가 이 방법으로 18쪽짜리 보고서를 39쪽으로 읽고 고치려 든 적이 있다. 또 다른 실행에서는
    같은 일을 PowerShell 한 줄로 직접 짜다 따옴표에서 거듭 막혀 쪽수를 끝내 확인하지 못했다.
    스크립트를 쓰면 둘 다 일어나지 않는다.

    **20쪽을 넘었으면** 보고서 문장을 직접 지우지 마라. 모델이 내는 분량은 실행마다 조금씩
    달라서 같은 설정으로도 20쪽과 21쪽을 오간다. 넘쳤을 때는 다음 중 하나를 고치고 보고서를
    처음부터 다시 생성한다. ① 길어진 절의 지시에 문단 수나 문장 수 상한을 적는다.
    ② 표의 줄이나 열을 줄인다. 뺀 값은 본문이 근거 자료에서 읽어 쓰게 한다. CSV 는 그대로 둔다.
    ③ 그림의 `{width=...}` 를 한 단계 줄인다. 고친 뒤에는 `check_numbers.py` 와 쪽수 검사를
    모두 다시 한다.

# 사용하는 모델

| 역할 | 모델 | 저장소 |
|---|---|---|
| 합성 경로 | AiZynthFinder | https://github.com/MolecularAI/aizynthfinder |
| 합성 경로 | SynthEx | https://github.com/schwallergroup/synthex/tree/submission |
| 합성 조건 | ASKCOS context_recommender | https://gitlab.com/mlpds_mit/askcosv2/context_recommender |
| 합성 조건 | Parrot | https://github.com/wangxr0526/Parrot |
| 산출율(수율) | Yield-BERT (rxn_yields) | https://github.com/rxn4chemistry/rxn_yields |
| 산출율(수율) | DRFP | https://github.com/reymond-group/drfp |
| 추가 분석(양자화학) | MOPAC 23.2.6 | https://github.com/openmopac/mopac |
| 추가 분석(물성) | EPI Suite 4.11 | https://qed.epa.gov/cts/rest/epi/run |
| 추가 분석(실험 기준값) | NIST Chemistry WebBook | https://webbook.nist.gov/chemistry/ |

보고서 8절 표에는 여섯 모델을 모두 쓰고, 실행하지 않은 모델은 "실행하지 않음"과 이유를 쓴다.

# 모델별 해석 주의

## AiZynthFinder

- **입력** 목표 SMILES와 `config.yml`(확장 정책 `uspto`, 재고 `zinc`)
- **출력** 탐색 통계, 경로 트리, 정방향 단계 목록
- **주의** 경로 점수와 정책 확률은 수율이 아니다. 템플릿 라벨이 `0.0 Unrecognized`로 나오는 일이
  흔하며, 그때 반응 유형은 모델이 알려준 것이 아니다. 재고 등재는 구매 가능을 뜻하지 않는다.
  설정에 시드 항목이 없으므로 `random.seed()`와 `numpy.random.seed()`를 직접 맞춰야 재현된다.

## SynthEx

- **입력** 목표 SMILES와 매뉴스크립트 프로필 설정
- **출력** 전략 목록, 경로(RouteJSON), 비평, 분석(실행 가능성·비대칭 촉매·수렴성)
- **주의** LLM 호출이 필요하다. `google-genai` SDK가 `GOOGLE_GEMINI_BASE_URL`을 읽으므로 SynthEx
  소스를 고치지 않고 게이트웨이를 경유할 수 있다. 보완 단계를 끄면 경로가 재고로 완결되지 않는다.
  경로는 LLM이 제안한 것이며 템플릿 근거가 없으므로 AiZynthFinder 경로와 같은 성격으로 다루지 않는다.
- **Windows** 체크포인트 digest를 LF 기준으로 계산하면서 텍스트 모드로 저장해 CRLF가 되면
  `checkpoint digest mismatch`가 난다. `artifacts.py`의 읽기·쓰기에 `encoding`과 `newline`을
  명시한다. 설정 파일을 읽을 때 cp949로 열리므로 `PYTHONUTF8=1`을 준다.

## ASKCOS context_recommender

- **입력** `{"smiles": "<반응 SMILES>", "reagents": [], "n_conditions": 3}`
- **출력** 후보마다 `agents`(성분), `temperature`(켈빈), `score`
- **주의** 온도는 켈빈이다(°C = K − 273.15). `amt`는 단위가 정의되지 않아 쓰지 않는다. 반응물만
  `role`이 `REACTANT`다. `score`는 시약 점수의 곱이며 수율이 아니다. 한 후보 안의 성분끼리
  반응하는지 확인한다(수소화물과 물 등).
- **Windows** 포트 9901이 예약 구간(9812–9911)에 들어가면 바인딩되지 않는다.
  `netsh interface ipv4 show excludedportrange protocol=tcp`로 확인하고 다른 포트를 쓴다.

## Parrot

- **입력** 반응 SMILES를 한 줄씩 적은 텍스트 파일
- **출력** CSV(`rxn_smiles, top-k, catalyst1, solvent1, solvent2, reagent1, reagent2, scores`)
- **주의** 공개 USPTO 설정은 온도를 예측하지 않는다. 빈 칸은 빈 슬롯이다. `scores`는 빔 서치
  순위 점수이며 수율이 아니다. ASKCOS와 표기가 다를 수 있으므로(`O[Na]` 대 `[Na+].[OH-]`)
  이름으로 맞춰 비교한다.
- **Windows** `pandarallel`이 spawn 환경에서 함수를 넘기지 못해 `parallel_apply`가 실패한다.
  `apply`로 바꾼다. pandas 2.x에서 `DataFrame.append`가 없으므로 `pd.concat`으로 바꾼다.

## Yield-BERT

- **입력** 성분을 모두 넣은 반응 SMILES(반응물, 촉매, 리간드, 염기, 첨가제 >> 생성물)
- **출력** 반응마다 예측 수율 한 개
- **주의** Buchwald–Hartwig 커플링으로 학습했다. 범위 밖 반응에도 숫자는 나온다. 학습 구간의
  평균·표준편차로 역변환하고 0–100으로 자른다. 학습 범위 안 대조군을 함께 돌려 오차를 보고한다.
- **Windows** simpletransformers가 멀티프로세싱으로 토큰화하므로 `__main__` 가드와
  `use_multiprocessing: False`가 둘 다 있어야 교착되지 않는다.

## Yield-BERT USPTO 체크포인트

- **입력** 정방향 반응 SMILES(전구체 >> 생성물). 조건 성분이 없어도 된다.
- **출력** 저울(gram·milligram)마다 단계별 예측 수율, 그리고 무작위 대조 체크포인트의 예측
- **왜 이것을 쓰나** `trained_models/uspto` 는 Lowe 의 USPTO 반응 수율로 학습해 특정 반응
  부류에 묶여 있지 않다. AiZynthFinder 가 USPTO 템플릿 정책으로 경로를 찾으므로 입력이 같은
  출처에서 나온다. Buchwald–Hartwig 와 Suzuki 체크포인트는 반응 부류가 맞을 때만 쓴다.
- **역변환** 학습 때 수율을 (y − 평균) / 표준편차 로 정규화했다. USPTO 수율 원자료는 저장소에
  없고(`data/uspto/README.md` 가 Box 링크만 준다) 대신 `nbs/02_uspto_data_exploration.ipynb`
  에 저장된 `calc_yield.describe()` 출력에서 전체 집합 통계를 읽는다. gram 평균 73.232436 /
  표준편차 20.942848, milligram 평균 56.841559 / 표준편차 26.642160. 학습 split 은 전체의
  80% 무작위 표본이므로(체크포인트 스텝 수 ÷ 에포크 × 배치 크기로 확인) 차이는 표준오차
  수준이지만, **원자료로 확인한 값이 아니라는 점을 결과에 적는다.**
- **음성 대조** 같은 폴더의 `_randomized` 체크포인트를 같은 입력에 돌린다. 반응식을 뒤섞어
  학습해 R² 가 0 언저리다. 진짜 모델과 출력이 비슷하면 그 예측에는 신호가 없다는 뜻이므로
  수율로 쓰지 않는다.
- **성능** 체크포인트마다 `eval_results.txt` 에 R² 가 들어 있다. 그대로 읽어 보고한다.
  우리가 재현한 값이 아니다. 0.1~0.4 로 낮으므로 단일 값이 아니라 범위로 읽고, 단계를 곱한
  전체 수율은 불확실성이 더 크다는 것을 함께 적는다.

## DRFP + 회귀 모델

- **입력** 반응 SMILES(반응물, 용매, 염기 >> 생성물)
- **출력** 예측 수율, 나무 간 표준편차, 시험 MAE와 R²
- **주의** DRFP는 지문이며 수율은 회귀 모델이 낸다. 회귀 모델을 직접 학습해야 수치가 나온다.
  학습 반응과의 최근접 유사도와 나무 간 표준편차를 함께 기록하면 분포 밖 여부를 수치로 보일 수 있다.

## MOPAC

- PM7은 작은 분자에서 오차가 크다. 특히 수소 분자의 생성 엔탈피를 −32 kcal/mol로 내는데
  홑원소 기준 물질이므로 실제로는 0이다. 이 값을 그대로 쓰면 수소가 들어가는 단계의
  발열·흡열이 뒤집힌다. 그래서 `run_mopac.py`는 NIST 실험값과 맞춰 보고, 실험값이 있는
  화학종은 실험값으로 바꾼 반응 엔탈피를 함께 낸다. **결론은 보정한 값으로 쓴다.**
- 반응 엔탈피는 양변의 원자 수가 같아야 계산할 수 있다. 역합성 반응식은 부산물을 적지
  않으므로 `annotate_steps.py`가 기록한 예상 부산물을 오른쪽에 놓고, 왼쪽에 물과 수소를
  몇 개 더하면 맞는지 정수로 찾는다. 맞지 않는 단계는 계산하지 않는다.
- 기체 상태 298 K 기준이고 자유 에너지가 아니라 엔탈피만 본다. 반응이 진행되는지는
  이 값으로 판정하지 않는다.

## EPI Suite

- 내려받는 EPI Suite 4.11은 화면 전용 윈도우 프로그램이라 명령줄에서 돌지 않는다.
  설치 파일은 WinZip 자동 압축 해제 형식이고 안에 MSI가 들어 있어 `msiexec /a`로 파일만
  꺼낼 수 있지만, 꺼낸 `MPBPNT.exe`도 창을 띄우고 멈춘다.
- 그래서 환경보호청이 같은 4.11판을 제공하는 CTS REST 서비스를 쓴다. 응답에 판 번호가
  들어 있으므로 그대로 기록한다.
- 물, 플루오린화수소, 수산화물, 금속처럼 무기 화학종은 추정값이 나오지 않거나 범위 밖이다.
  값이 없으면 상태를 판정하지 않고 그렇게 적는다.
- 같은 물질을 모델마다 다르게 적는다. ASKCOS는 수소화나트륨을 `[NaH]`, Parrot은
  `[H-].[Na+]`로 적고 이 둘은 RDKit 표준형으로도 하나가 되지 않는다. `names.json`이 두 표기를
  같은 이름에 이어 두었으므로 이름을 열쇠로 묶는다.

# 수율 적용 판정

단계마다 두 모델에 대해 다음 둘을 확인하고 `applicable_as_yield_prediction`과 이유를 기록한다.

1. 반응 유형이 모델의 학습 범위 안에 있는가
2. 입력 구성(조건 성분 포함 여부)이 학습 입력과 같은가

둘 다 "예"일 때만 수율로 보고한다. 하나라도 "아니오"이면 원시 수치는 표에 진단값으로만 두고
보고 수율은 "예측하지 못함"으로 쓴다. **단계 수율을 곱한 전체 수율을 만들지 않는다. 수율로
경로 순위를 매기지 않는다.**

# 내려받아야 하는 자산

모델 가중치와 재고 파일은 저장소에 없다. 받는 곳, 놓을 경로, 체크섬, 윈도우에서 손봐야 하는
곳은 `skill/references/assets.md` 에 있다. 모델을 다시 돌리지 않고 보고서만 만드는 절차도
거기 적어 두었다.

# 보고서 구성

20쪽 이하로 쓴다. 표와 그림을 먼저 두고 문장은 해석만 쓴다.

| 절 | 내용 | 표·그림 |
|---|---|---|
| 요약 | 경로, 조건, 수율, 경로 모델 비교를 한 문장씩 | |
| 1. 선택한 물질과 이유 | 탐색 결과로 설명되는 선정 이유 | |
| 2. 합성 경로 | 단계별 반응과 반응 유형, 템플릿 라벨의 한계 | 그림 1, 표 1 |
| 3. 두 번째 경로 모델과의 비교 | SynthEx 경로와 차이의 원인, 비대칭 촉매 가능성 | 표 2 |
| 4. 합성 조건 | 두 모델의 상위 3개 후보와 공통 성분, 검토 필요 조합 | 표 3, 그림 2 |
| 5. 산출율(수율) | 원시 출력, 적용 판정, 분포 밖 진단값 | 표 4 |
| 6. 합성 실험에 대한 결론 | 정해진 것과 정해지지 않은 것 | 표 5 |
| 7. 모델의 성능과 한계 | 대조군 성능, 실행 중 막힌 일 | 표 6, 그림 3 |
| 8. 사용한 모델과 설정 | 여섯 모델의 버전·설정·실행 여부, 재현 사항 | 표 7 |
| 9. 추가 분석 1 — 양자화학 | PM7 검증을 먼저, 그 다음 단계별 반응 엔탈피 | 표 8, 표 9, 그림 5 |
| 10. 추가 분석 2 — 입체 | 반응 자리의 묻힌 부피와 용매 접근 넓이 | 표 10, 그림 4, 그림 6 |
| 11. 추가 분석 3 — 물성 | 단계 온도에서의 상태, 끓는 용매 조합 | 표 11 |
| 12. 추가 분석 4 — 하네스 | 같은 Skill 을 다른 하네스에서 돌린 결과와 드러난 차이 | 표 12 |
| 13. 참고문헌 | 안내 문단만 모델이 쓰고 목록은 프로그램이 붙인다 | |

추가 분석을 했다면 9절부터 차례로 쓰고 수치는 `results/<이름>/extra_summary.json`에 저장해
`check_numbers.py`가 확인하게 한다. 하지 않은 분석은 쓰지 않는다.

참고문헌 목록은 모델에게 옮겨 적게 하지 않는다. DOI 는 한 글자만 어긋나도 다른 논문을
가리키는데 `check_numbers.py` 는 DOI 를 수치로 보지 않아 그 오류를 잡지 못한다.
`skill/references/bibliography.json` 에 적어 두면 `generate_report.py` 가 목록을 그대로
붙이고, 모델은 머리글과 안내 문단만 쓴다.

# 문체와 근거

## Solar 호출 설정

`generate_report.py` 가 보내는 값. 절 열네 개 모두 같은 설정으로 부른다.

| 항목 | 값 | 왜 이 값인가 |
| --- | --- | --- |
| `--model` | `solar-pro4` | 과제가 지정한 모델. 보고서를 쓰는 유일한 모델이다. |
| `--temperature` | `0.2` | 같은 근거에서 같은 문장이 나오도록 낮게 둔다. 0 은 아니다. |
| `--max-tokens` | `4096` | 가장 긴 절이 1,185 토큰이었다. 상한의 29% 로 여유가 있다. |
| `--reasoning-effort` | `off` | **제출본을 만든 조건.** 요청에 reasoning 필드를 넣지 않는다. |

`off` 는 "추론을 끈다"가 아니라 "필드를 보내지 않는다"는 뜻이다. 제출한 보고서의
`generation_log.json` 을 보면 열네 절 전부 `reasoning_tokens` 가 0 이다. 이 보고서는
추론 없이 만든 것이므로, 재현하려면 이 값을 `off` 로 두어야 한다.

### 어느 엔드포인트로 부르나

둘 다 같은 Solar Pro 4 를 부른다. 바뀌는 것은 경유 경로뿐이고 보고서 내용에는 영향이 없다.

| 경로 | `--endpoint` | `--api-key-env` |
| --- | --- | --- |
| Upstage 직접 | `https://api.upstage.ai/v1/chat/completions` | `UPSTAGE_API_KEY` |
| BAZE API Gateway | `https://factchat-cloud.mindlogic.ai/v1/gateway/chat/completions` | `BAZE_API_KEY` (기본값) |

**제출한 보고서는 Upstage 직접 호출로 만들었다.** 게이트웨이로 먼저 만들었으나 이번 달
크레딧이 소진돼(12,000 중 12,019.71 사용, 2027-01-01 갱신) 경로를 바꿨다. 게이트웨이는
`/v1/gateway/models` 로 모델 한계를 알려 주지만 Upstage 직접 호출은 그 목록을 주지 않아
`generation_log.json` 의 `model_limits` 가 `null` 로 남는다. 한계값은
`results/<이름>/raw/model_settings.json` 에 적어 두었다.

어느 쪽이든 **키는 환경 변수에만 둔다.** 명령줄이나 설정 파일이나 산출물에 키 값을 적지
않는다.

### reasoning_effort 로 줄 수 있는 값

Upstage Chat Completions 문서(`console.upstage.ai/api/chat`,
`console.upstage.ai/docs/capabilities/generate/reasoning`, 2026-12-19 확인)가 정한 값이다.
스크립트가 이 목록에 없는 값을 거절하므로, 오타를 열네 번 결제한 뒤에 알게 되지 않는다.

| 값 | Solar Pro 4 에서 | |
| --- | --- | --- |
| 필드 없음 · `null` | 추론 **꺼짐** | 제출본이 이 조건이다 |
| `none` · `minimal` | 추론 **꺼짐** | 명시적으로 끄는 값 |
| `low` · `medium` · `high` · `xhigh` · `max` | 추론 **켜짐** | |

Solar Pro 4 는 켜 주기 전에는 추론하지 않는다. 그래서 필드를 안 보낸 제출본에서
`reasoning_tokens` 가 0 으로 나온 것이고, 문서와 우리 로그가 서로 들어맞는다.

**추론을 켜면 `--max-tokens` 를 함께 올려야 한다.** 추론 토큰은 출력 예산에서 깎인다.
예산이 모자라면 추론이 그것을 다 쓰고 답이 시작되지도 못한 채 `content` 가 `null`,
`finish_reason` 이 `length` 로 돌아온다. 보고서가 짧게 나오는 게 아니라 아예 안 나온다.
그래서 `low` 이상을 주면서 `--max-tokens` 가 16384 보다 작으면 스크립트가 한 번도
부르지 않고 멈춘다. 끄고 돌릴 때의 4096 은 가장 긴 절이 1,185 토큰이라 충분하지만,
켜면 같은 숫자가 위험해진다.

### 확인한 것과 확인하지 못한 것

받아들여지는 값과 Solar Pro 4 의 기본 동작은 **Upstage 문서로 확인했다.** 확인하지 못한
것은 하나다. **이 BAZE 게이트웨이가 `reasoning_effort` 를 Upstage 로 그대로 넘기는지**는
실행으로 보지 못했다. 게이트웨이는 Upstage 가 아니라 중간 프록시이고, 확인을 시도한 날
계정 한도가 소진되어 모든 호출이 HTTP 402 로 돌아왔다
(`results/<이름>/raw/model_settings.json`).

그래서 값을 바꿔 돌릴 때는 `generation_log.json` 의 `reasoning_honoured` 를 반드시 본다.
요청은 받아들여졌는데 `reasoning_tokens` 가 0 이면 게이트웨이가 필드를 흘린 것이고,
그 보고서는 추론 실행이 아니다. 스크립트가 경고를 찍지만 실행을 멈추지는 않으므로
사람이 로그를 봐야 한다.

설정을 바꾸면 보고서 문장이 달라진다. 절 하나만 다시 만들지 말고 열네 절을 모두 다시
만든 뒤 `check_numbers.py` 와 쪽수 검사를 처음부터 다시 한다.

### 모델 한계

`/v1/gateway/models` 가 알려 주는 값이다(2026-12-19 확인). 벤더 웹페이지를 옮겨 적지
말고 이 응답을 쓴다. `generate_report.py` 가 실행할 때마다 다시 읽어
`generation_log.json` 에 남긴다.

| 모델 | 문맥 한계 | 최대 출력 | 상태 | 출처 |
| --- | --- | --- | --- | --- |
| `solar-pro4` | 512,000 | 131,072 | current | 게이트웨이 |
| `solar-pro3` | 128,000 | 8,192 | legacy, 2026-08-18 폐기 | 게이트웨이 |
| `solar-mini4.5` | 512K | 128K | 이 게이트웨이에 **없음** | Upstage 문서 |

문맥 길이는 이 작업에서 제약이 아니다. 가장 긴 프롬프트가 3,534 토큰으로 한계의 1% 에
못 미친다. 근거를 절별로 쪼개 주기 때문이다. 한 번에 다 넣으면 달라지겠지만 그러면
어느 절이 어느 근거를 봤는지 알 수 없게 된다.

`solar-mini4.5` 행만 출처가 다르다. 게이트웨이 목록에 없어 응답으로 확인할 수 없었고,
Upstage 문서(`console.upstage.ai/docs/models/solar-mini-4-5`)에서 읽은 값이다. reasoning
규칙은 Solar Pro 4 와 같다 — 기본 꺼짐, `none`·`minimal` 은 끈 채로, `low` 이상이 켠다.
이 경로로는 쓸 수 없고 쓰려면 Upstage 콘솔 키로 다른 엔드포인트를 불러야 한다. 과제가
Solar Pro 4 로 쓰라고 했으므로 이 프로젝트는 쓰지 않았다.

### 설정이 어긋났는지 보는 법

API 없이 도는 검사가 있다. 키도 잔액도 필요 없다.

`.venv/Scripts/python.exe skill/scripts/test_generation_settings.py`

기본값이 reasoning 필드를 보내지 않는지, 지정한 값이 그대로 전달되는지, 서버가 무시했을
때 거짓으로 기록되는지, 문서에 없는 값과 예산이 모자란 조합을 부르기 전에 거절하는지,
절이 잘리거나 답이 비어 오면 멈추는지, 프롬프트가 문맥 한계에 가까우면 기록되는지를
본다. 여덟 가지 모두 통과해야 한다.

보고서 문장 규칙은 `templates/report_prompt.md`에 있다. 이 파일이 Solar Pro 4에게 주는
시스템 지시이며, 문체를 바꾸려면 이 파일을 고친다.

핵심은 세 가지다. 근거 자료에 있는 사실만 쓴다. 표에 있는 수치를 문장으로 다시 나열하지 않는다.
작성 지시문을 보고서 본문에 옮겨 쓰지 않는다.

# 실패했을 때

한 단계가 실패하면 중단한 단계와 오류 메시지를 `results/<이름>/failures.md`에 쓰고 보고서 7절에
같은 내용을 쓴다. 대체 값을 만들지 않는다. 모델이 숫자를 냈더라도 적용 판정이 "아니오"이면
실패 사례로 7절에 넣는다. 제3자 저장소를 고쳐야 했다면 원본을 `*.orig`로 보존하고 수정 내용과
사유를 `model_versions.json`에 적는다.

# 재현과 개선

같은 입력으로 다시 돌리면 채택 경로, 조건 후보, 수율 판정, 결론이 같아야 한다.

**`report.md`를 직접 고치지 않는다.** 다음 실행이 덮어써서 편집이 사라지고, 보고서가 근거와
어긋나게 된다. 문체나 구성이 마음에 들지 않으면 `templates/report_prompt.md`의 규칙이나
`scripts/generate_report.py`의 절별 지시를 고치고 다시 생성한다.

표가 좁아 값이 끊기면 `generate_report.py`의 `drop_columns`로 보고서에 싣는 열을 줄인다.
전체 열은 `tables/`의 CSV에 그대로 남는다.

# 완료 점검

최종 답변에 다음을 쓴다.

- 필수 내용 세 가지(물질 선택 이유, 경로·조건·수율 결과, 모델 성능과 한계)가 각각 몇 절에 있는지
- 실행하지 않은 모델과 이유
- `check_numbers.py` 결과(확인한 수치 수, 근거를 찾지 못한 수치 수)
- 쪽수가 20 이하인지
