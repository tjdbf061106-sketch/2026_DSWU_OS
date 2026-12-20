# AI 신약 유기합성 기말 프로젝트

물질명과 SMILES를 입력하면 합성 경로·반응 조건·수율을 실제 모델로 예측하고, 그 근거만 읽은
Solar Pro 4가 한국어 보고서를 쓰는 재사용 가능한 Skill이다. 이부프로펜으로 전 과정을 실행했다.

| | |
|---|---|
| 대상 물질 | 이부프로펜 `CC(C)Cc1ccc(cc1)C(C)C(=O)O` |
| 최종 보고서 | [`report/final_report.docx`](report/final_report.docx) · [`report/final_report.pdf`](report/final_report.pdf) |
| 분량 | 20쪽 (제한 20쪽), 14개 절, 그림 6장, 표 13개 |
| 보고서 작성 | Solar Pro 4 단독. 사람이 본문을 고치지 않았다 |
| 호출 설정 | 모델 `solar-pro4` · `temperature 0.2` · `max_tokens 4096` · **`reasoning_effort` 미전송(추론 끔)** — 14개 절 전부 `reasoning_tokens=0`. [`model_settings.json`](results/ibuprofen/raw/model_settings.json) |
| 재현 실행 | 위 설정을 그대로 쓴다. 추론을 켜면 본문이 비어서 돌아온다 — [재현 방법](#-재현-방법) |
| 참고문헌 | 13절. 사람이 확인한 서지정보만, DOI 10건 |
| 수치 검증 | 본문 수치 **270개 전부**가 모델 원자료에 있는 값. 미확인 0개 |

## 📋 무엇을 했는가

경로·조건·수율마다 서로 다른 모델을 둘씩 돌려 결과를 비교했다. 한 모델만 믿지 않기 위해서다.

| 분야 | 모델 | 결과 |
|---|---|---|
| 합성 경로 | **AiZynthFinder 4.4.1** (USPTO 정책, ZINC 재고) | 4단계 경로, 재고로 완결 |
| 합성 경로 | **SynthEx 0.1.0** | 전략 우선 경로. AiZynthFinder와 비교해 3절에 기록 |
| 반응 조건 | **ASKCOS v2** context_recommender | 단계별 시약·용매·온도 |
| 반응 조건 | **Parrot** | 단계별 촉매·용매·시약. 온도는 예측하지 않음 |
| 수율 | **Yield-BERT USPTO 체크포인트** | **단계별 예측 수율**, 전체 수율 15~32% |
| 수율 | Yield-BERT Buchwald–Hartwig 체크포인트 | 실행함. 반응 부류가 달라 적용 범위 밖 |
| 수율 | DRFP + RandomForest | 실행함. 분포 밖 진단값 |
| 보고서 | **Solar Pro 4** (`solar-pro4`) | 14개 절 전부 작성 |

### 수율: 어느 체크포인트를 쓰느냐가 갈랐다

같은 저장소(`rxn4chemistry/rxn_yields`)가 체크포인트를 세 벌 배포한다. 어느 것을
쓰느냐로 결과가 완전히 달라졌다.

**Buchwald–Hartwig 체크포인트는 이 경로에 쓸 수 없다.** 그 반응 부류로만 학습됐고,
이 경로 네 단계는 다른 부류다. 숫자는 나오지만 수율이 아니다. DRFP 회귀도 같다 —
학습 반응과의 최근접 유사도가 0.0403~0.0809로 낮고 나무 간 표준편차가
27.86~31.84%p로 크다.

**USPTO 체크포인트는 쓸 수 있다.** 반응 부류에 묶여 있지 않고, AiZynthFinder가
USPTO 템플릿 정책으로 이 경로를 찾았으므로 입력이 같은 출처에서 나온다. gram과
milligram 두 저울 모델을 따로 돌렸다.

| 단계 | gram 모델 | milligram 모델 | 보고 수율(평균) |
|---|---|---|---|
| 1 | 67.57% | 40.17% | 53.87% |
| 2 | 77.98% | 74.15% | 76.06% |
| 3 | 76.14% | 66.08% | 71.11% |
| 4 | 80.07% | 77.02% | 78.54% |
| **전체(곱)** | **32.12%** | **15.16%** | **22.88%** |

**예측에 신호가 있다는 근거.** 저장소가 함께 주는 `_randomized` 체크포인트는
반응식을 뒤섞어 학습해 R²가 0 언저리다(gram −0.0004, milligram 0.0002). 같은
입력에 돌렸더니 네 단계 모두 **57.01~57.09%**로 폭이 0.08%p였다. 학습 평균만
되뇌는 것이다. 진짜 모델은 **40.17~77.02%**, 폭 36.85%p로 움직인다. 입력에
반응하는 쪽과 아닌 쪽이 분명히 갈린다.

**그래도 정밀하지는 않다.** 배포된 R²가 gram 0.117, milligram 0.195다. 단일 값이
아니라 범위로 읽어야 하고, 네 단계를 곱한 전체 수율은 불확실성이 더 크다. 실험
측정값이 아니라 예측값이다. 이 R²는 체크포인트와 함께 배포된 평가 기록이고 우리가
재현한 값이 아니다 — USPTO 수율 원자료가 저장소에 들어 있지 않다.

출력을 퍼센트로 되돌리는 평균·표준편차는 저장소 노트북
`nbs/02_uspto_data_exploration.ipynb`의 저장된 출력에서 읽었다. 학습 split 자체의
통계가 아니라 전체 집합 통계이며, 학습 split은 그 80% 무작위 표본이라 차이는
표준오차 수준이지만 원자료로 확인하지는 못했다.

## 🔄 파이프라인

```mermaid
flowchart TB
    accTitle: 실행한 합성 예측 파이프라인
    accDescr: 물질명과 SMILES 입력에서 경로, 조건, 수율 예측과 추가 분석을 거쳐 Solar Pro 4가 보고서를 작성하기까지 실제로 실행한 흐름입니다.

    target_input([📥 물질명과 SMILES]) --> preflight[⚙️ 환경과 입력 검증]
    preflight --> route[🧠 경로: AiZynthFinder · SynthEx]
    route --> cond[🧠 조건: ASKCOS · Parrot]
    cond --> yield_model[🧠 수율: Yield-BERT 체크포인트 2종 · DRFP]
    yield_model --> applicability{🔍 학습 범위에 맞나?}
    applicability -->|벗어남: B-H · DRFP| diagnostic[⚠️ 수율로 쓰지 않고 진단값으로 기록]
    applicability -->|맞음: USPTO| usable[✅ 수율로 사용]

    diagnostic --> extra[🔬 추가 분석]
    usable --> extra
    extra --> mopac[⚛️ MOPAC PM7 + NIST 대조]
    extra --> steric[🧊 3D 입체 접근성]
    extra --> epi[🌡️ EPI Suite 물성]

    mopac --> evidence[(💾 근거 자료 보존)]
    steric --> evidence
    epi --> evidence

    evidence --> report_model[🧠 Solar Pro 4 보고서 작성]
    report_model --> numcheck{🔍 모든 수치에 근거가 있나?}
    numcheck -->|미확인 있음| fix[🔁 지시문을 고쳐 다시 생성]
    fix --> report_model
    numcheck -->|전부 확인| final([✅ DOCX · PDF 20쪽])
    final --> harness[🔀 하네스 비교: OpenCode 재실행]

    classDef process fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a5f
    classDef decision fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12
    classDef storage fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#3b0764
    classDef success fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
    classDef warn fill:#fee2e2,stroke:#dc2626,stroke-width:2px,color:#7f1d1d

    class preflight,route,cond,yield_model,report_model,mopac,steric,epi,extra,harness,fix process
    class applicability,numcheck decision
    class evidence storage
    class final,usable success
    class diagnostic warn
```

## 🔬 추가 분석

지침서가 제시한 네 가지를 모두 넣었다.

| 절 | 분석 | 핵심 결과 |
|---|---|---|
| 9 | **MOPAC 23.2.6 / PM7** 양자화학 | 20종 전부 수렴. **NIST 실험값 14종과 먼저 대조**했더니 PM7이 수소 분자를 −32.01 kcal/mol로 내놓아(정의상 0) 3·4단계의 발열/흡열 부호가 뒤집혔다. 실험값으로 보정한 값을 함께 보고했다 |
| 10 | **3차원 입체 접근성** | PM7 최적화 구조로 묻힌 부피(%V<sub>bur</sub>)와 용매 접근 넓이를 계산. 1단계 친핵체 자리는 1.00 Å²로 거의 파묻혀 있다 |
| 11 | **EPI Suite 4.11** 물성 | 17종의 끓는점·녹는점으로 반응 온도에서의 상태를 점검. **4단계에서 Parrot의 용매(에탄올 65.1 °C)가 ASKCOS의 온도(86.4 °C)에서 끓는다** — 한 모델만 봤다면 못 봤을 충돌 |
| 12 | **하네스 비교** | 같은 Skill을 **OpenCode 1.19.6**에서 두 번 실행. 2차에서 절 14개·표 131줄·그림 6개가 모두 일치하고 수치 **98.7%** 일치. 두 번 다 같은 곳에서 갈렸다 — **Skill 문서의 빈 곳**(아래) |

### 하네스 비교가 찾아낸 것

OpenCode는 `SKILL.md`만 읽고 보고서 생성·그림·검증·변환을 스스로 해냈다. 두 번 돌렸고
**두 번 다 쪽수를 세는 대목에서 갈렸다.**

**1차** — DOCX를 PDF 읽는 도구로 열어 **39쪽**이라는 값을 얻고 20쪽 제한을 넘었다고 보아
생성 스크립트를 고치려 했다. 실제 쪽수는 두 보고서 모두 18쪽이었다. `SKILL.md`에
*쪽수는 Word로 센다*고 적어 고쳤다.

**2차** — 같은 하네스가 그 Word 호출을 PowerShell 한 줄로 직접 짜다 따옴표에서 거듭 막혔고,
결국 쪽수를 확인하지 못한 채 끝냈다. 세는 **방법**만 적었을 뿐 실행할 **명령**을 적어 두지
않은 것이 원인이었다. 지금은 `skill/scripts/page_count.ps1` 한 줄 호출로 바꿔 두었다.

둘 다 하네스의 성능 문제가 아니라 문서가 비워 둔 자리였다. 비교의 쓸모는 결과가 같다는
확인보다 그 빈 곳을 두 번 다 같은 자리에서 찾아낸 데 있었다.

증거는 [`results/ibuprofen/harness/`](results/ibuprofen/harness/)에 있다.

## 📦 저장소 구조

| 경로 | 내용 |
|---|---|
| [`skill/`](skill/README.md) | **제출용 Skill.** `SKILL.md`(16단계 절차), `scripts/`(20개), `references/`, `templates/` |
| [`report/`](report/README.md) | **채점용 최종 보고서.** `final_report.docx` · `final_report.pdf` |
| [`results/ibuprofen/`](results/ibuprofen/README.md) | 실행 결과 전부 — 원본 모델 출력, 표, 그림, 생성 기록, 하네스 비교 |
| [`inputs/`](inputs/README.md) | 재현용 입력 JSON |
| [`docs/`](docs/README.md) | 요구사항 추적, 모델 선정 기록 |
| [`config/`](config/README.md) | 로컬 경로·한도 설정 템플릿 |
| [`experiment/`](experiment/README.md) | 안내문 한 장. 계산 증거는 `results/ibuprofen/` 에 있다 |

`results/ibuprofen/` 안에서 `raw/`는 모델이 낸 원본 출력과 오류, `tables/`는 보고서가 인용하는
CSV, `report/`는 보고서가 만들어진 자리다.

**보고서 파일은 두 곳에 있지만 같은 파일이다.** `results/ibuprofen/report/report.docx` 와
`report/final_report.docx` 는 SHA-256 이 `c7ae95b13ebf…` 로 같고, PDF 도 마찬가지다.
채점은 `report/` 쪽을 보면 된다. `results/` 쪽을 함께 둔 것은 그 옆에 본문 마크다운과
생성 기록(`generation_log.json`), 그림 원본이 같이 있어야 이 보고서가 어느 근거에서
나왔는지 확인할 수 있기 때문이다.

## ⚙️ 재현 방법

### 1. 환경

모델마다 의존성이 충돌해 conda 환경을 나눴다. 전부 `conda create -c conda-forge --override-channels`로 만들었다.

| 환경 | Python | 용도 |
|---|---|---|
| `aizynth` | 3.10 | AiZynthFinder 4.4.1 |
| `askcos` | 3.8 | ASKCOS 서버 (tensorflow-cpu 2.7.4) |
| `parrot` | 3.9 | Parrot (torch 1.13.1+cpu) |
| `yieldbert` | 3.8 | Yield-BERT (torch 1.5.1+cpu, transformers 2.11.0) |
| `synthex` | 3.12 | SynthEx 0.1.0 |
| `mopac` | — | MOPAC 23.2.6 |
| `.venv` | 3.10 | 후처리·그림·보고서 (rdkit, drfp, python-docx) |

정확한 버전과 설치 명령은 [`skill/SKILL.md`](skill/SKILL.md)의 환경 표와
[`docs/model_registry.md`](docs/model_registry.md)에 있다. **내려받아야 하는 자산**(배포처,
놓을 경로, 체크섬, 윈도우 호환 수정)은 [`skill/references/assets.md`](skill/references/assets.md)에
따로 정리했다. 모델을 다시 돌리지 않고 보고서만 만드는 절차도 거기 있다. 모델 가중치와 재고 파일은 용량과
라이선스 때문에 저장소에 넣지 않았고, 받는 방법·버전·놓을 경로만 적어 두었다.

### 2. 보고서만 다시 만들기 (가장 가벼운 재현)

**모델을 다시 돌릴 필요가 없다.** 근거 자료 109개와 그림 6장이 저장소에 들어 있고,
`generate_report.py` 와 `check_numbers.py` 는 **파이썬 표준 라이브러리만 쓴다.**
설치할 것이 없다.

```bash
export UPSTAGE_API_KEY=...        # 키는 환경변수로만 전달한다
python skill/scripts/generate_report.py --dir results/ibuprofen --out /tmp/out \
    --endpoint https://api.upstage.ai/v1/chat/completions --api-key-env UPSTAGE_API_KEY
python skill/scripts/check_numbers.py --report /tmp/out/report.md --dir results/ibuprofen
```

DOCX·PDF 까지 만들려면 `python-docx` 와 Word 가 필요하다(아래 3번).

**호출 설정을 바꾸지 않는다.** 모델은 `solar-pro4`, `reasoning_effort` 는 보내지 않는다.
이 두 가지가 제출본을 만든 조건이고, 그대로 두면 보고서 구성이 재현된다.

> **추론(reasoning)을 켜려는 경우** Solar Pro 4 는 추론 토큰을 `max_tokens` 예산에서 쓴다.
> 이 보고서의 절들은 프롬프트가 길어서 추론을 켜면 예산이 먼저 바닥나고 본문이
> 비어서(`content: null`) 돌아온다. 실측 결과는 아래와 같다.
>
> | 설정 | 결과 |
> |---|---|
> | 추론 끔, `max_tokens` 4,096 | 14개 절 전부 정상 (**제출본**) |
> | `reasoning_effort=max`, 4,096 | 첫 절부터 본문 없음 |
> | `reasoning_effort=max`, 16,384 | 6개 절까지 되고 7번째에서 본문 없음 |
> | `reasoning_effort=max`, 65,536 | 14개 절 전부 정상. 추론 69,999 토큰, 10.2분 |
>
> `--max-tokens` 를 따로 주지 않고 추론만 켜면 스크립트가 예산을 65,536으로 **알아서
> 올린다.** 직접 낮은 값을 준 경우에는 말없이 바꾸지 않고 멈춘다. 본문이 비어 오면 그
> 자리에서 멈추므로 빈 절이 조용히 들어가지 않는다.
>
> 추론을 켜도 **보고서 구성은 그대로 재현된다** — 절 14개, 그림 6장, 표 줄 131개가 같고
> 수치는 97.9% 일치했다.
>
> `solar-mini-4-5` 로 돌리려면 `--model solar-mini-4-5` 를 쓴다
> (`solar-mini4.5`, `solar-mini` 는 Upstage 가 받지 않는다).

### 3. 전체 실행

```bash
# 1) 입력 준비
cp inputs/ibuprofen.json results/<이름>/input.json

# 2) Skill 절차를 따른다 (16단계)
#    Solar Pro 4를 읽을 수 있는 하네스에서 skill/SKILL.md 를 실행한다
```

2번으로 만든 `report.md` 를 DOCX·PDF 로 내보내려면:

```bash
.venv/Scripts/python skill/scripts/md_to_docx.py results/ibuprofen/report/report.md results/ibuprofen/report/report.docx
powershell -NoProfile -ExecutionPolicy Bypass -File skill/scripts/page_count.ps1 \
    -Docx <절대경로>\report.docx -Pdf <절대경로>\report.pdf
```

이 두 단계는 `python-docx` 와 Word 가 필요하다. 쪽수는 `page_count.ps1` 이 찍어 준다.

제출본은 Upstage 직접 호출로 만들었다. BAZE API Gateway 로도 같은 모델을 부를 수 있고
(`--endpoint`·`--api-key-env` 를 빼면 그쪽이 기본값이다) 보고서 내용에는 차이가 없다.
쪽수는 실행마다 조금씩 달라져 20쪽과 21쪽을 오간다. 넘치면 본문을 손대지 말고
`SKILL.md` 가 적은 세 가지 방법(절 지시의 분량 상한, 표 줄·열, 그림 폭) 중 하나를 고쳐
다시 생성한다.

`check_numbers.py` 는 보고서의 수치가 `raw/` 와 `tables/` 의 값인지 본다. 근거를 찾을 때
보고서 자신과 `report/` · `harness/` 아래 파일은 뺀다. 그러지 않으면 보고서가 자기 자신과
일치하는 것만으로 통과해 순환 논증이 된다. 실제로 예전 판이 그랬고, 정수 119종이 보고서에서만
오던 값이었다. 보고서에서 읽어 만든 `raw/number_check.json` 과
`raw/harness_comparison.json` 도 같은 이유로 뺀다. 검사기가 작동하는지는 보고서 사본에 그럴듯한 가짜 값 다섯 개를 넣어 확인했고
다섯 개 모두 잡혔다.

이 검사가 보이는 것은 **모든 수치가 원자료에서 왔다**는 것까지다. 그 값이 올바른 문맥에
쓰였는지(단위, 단계 번호, 점수와 수율의 구분)는 숫자 일치만으로는 알 수 없다. 그 부분은
보고서 4·5절의 해석 규칙과 사람의 검토로 다룬다. 참고문헌 절의 DOI·권·쪽 번호는 화학 결과가
아니므로 검사에서 뺀다.

> **보고서 본문을 손으로 고치지 않는다.** 문장이 어색하면 `skill/templates/report_prompt.md`나
> `generate_report.py`의 지시문을 고치고 다시 생성한다. 이 프로젝트에서 실제로 세 번 그렇게 했다.

## 🔐 보안

API 키·토큰은 저장소에 없다. 환경변수 이름만 적혀 있고(`BAZE_API_KEY`), 커밋 이력 전체를
검사해도 키 형태 문자열은 0건이다. `config/project.local.yaml`과 `.env`는 `.gitignore`에 있다.
모델 가중치·대용량 자산도 넣지 않았다.

## 🎯 제출 전 확인

- [x] 대상 물질의 이름, SMILES, 선정 이유를 기록했다 — [`inputs/ibuprofen.json`](inputs/ibuprofen.json), 보고서 1절
- [x] 경로·조건·수율 각 분야의 실제 모델 결과 또는 실패 사유를 기록했다 — 분야마다 모델 둘, 수율은 USPTO 체크포인트의 단계별 예측과 무작위 대조, 적용 범위 밖 두 모델의 판정 근거
- [x] 구조식 이미지와 단계별 반응물을 보고서에 포함했다 — 그림 1·2·4
- [x] 모델 버전, 입력, 설정, 원본 출력 및 오류 로그를 보존했다 — [`results/ibuprofen/raw/`](results/ibuprofen/raw/), `model_versions.json`
- [x] Solar Pro 4가 Skill을 읽고 최종 DOCX를 작성했다 — [`generation_log.json`](results/ibuprofen/report/generation_log.json)에 절별 호출 기록
- [x] 보고서가 20페이지 이하이며 AI 예측과 실험값을 명확히 구분한다 — 20쪽. 실험값은 출처를 표에 병기
