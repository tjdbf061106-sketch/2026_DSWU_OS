# AI 신약 유기합성 기말 프로젝트

물질명과 SMILES를 입력하면 합성 경로·반응 조건·수율을 실제 모델로 예측하고, 그 근거만 읽은
Solar Pro 4가 한국어 보고서를 쓰는 재사용 가능한 Skill이다. 이부프로펜으로 전 과정을 실행했다.

| | |
|---|---|
| 대상 물질 | 이부프로펜 `CC(C)Cc1ccc(cc1)C(C)C(=O)O` |
| 최종 보고서 | [`report/final_report.docx`](report/final_report.docx) · [`report/final_report.pdf`](report/final_report.pdf) |
| 분량 | 20쪽 (제한 20쪽), 14개 절, 그림 6장, 표 12개 |
| 보고서 작성 | Solar Pro 4 단독. 사람이 본문을 고치지 않았다 |
| 호출 설정 | `temperature 0.2` · `max_tokens 4096` · `reasoning_effort` 미전송 (14개 절 전부 `reasoning_tokens=0`) — [`model_settings.json`](results/ibuprofen/raw/model_settings.json) |
| 참고문헌 | 13절. 사람이 확인한 서지정보만, DOI 10건 |
| 수치 검증 | 본문 수치 220개가 모델 원자료에 있는 값. 나머지 1개는 두 원자료 값의 뺄셈(26.36 − 20.81 = 5.55) |

## 📋 무엇을 했는가

경로·조건·수율마다 서로 다른 모델을 둘씩 돌려 결과를 비교했다. 한 모델만 믿지 않기 위해서다.

| 분야 | 모델 | 결과 |
|---|---|---|
| 합성 경로 | **AiZynthFinder 4.4.1** (USPTO 정책, ZINC 재고) | 4단계 경로, 재고로 완결 |
| 합성 경로 | **SynthEx 0.1.0** | 전략 우선 경로. AiZynthFinder와 비교해 3절에 기록 |
| 반응 조건 | **ASKCOS v2** context_recommender | 단계별 시약·용매·온도 |
| 반응 조건 | **Parrot** | 단계별 촉매·용매·시약. 온도는 예측하지 않음 |
| 수율 | **Yield-BERT** (rxn_yields) | 4단계 실행, 범위 안 검증 통과, **이 경로엔 적용 불가** |
| 수율 | **DRFP + RandomForest** | 4단계 실행, 분포 밖 진단, **이 경로엔 적용 불가** |
| 보고서 | **Solar Pro 4** | 13개 절 전부 작성 |

### 수율: 숫자가 나왔는데 쓰지 않은 이유

이 항목은 비어 있지 않다. 수율 모델을 **돌리고, 범위 안에서 검증하고, 이 경로에
쓸 수 있는지 판정한** 과정이 전부 들어 있다. 순서대로 보면 이렇다.

**1. 두 모델을 네 단계 모두에 돌렸다.** 숫자는 나온다 — Yield-BERT 23.80 · 32.29 ·
29.81 · 35.97%, DRFP 39.47 · 37.47 · 41.70 · 28.82%. (보고서 5절 표 4)

**2. 학습 범위 안에서는 잘 맞는다.** Yield-BERT를 학습 분포 안의 대조 반응에
돌리면 절대 오차가 1.22%p와 6.51%p였고 순위가 뒤바뀐 쌍은 없었다. DRFP 회귀는
시험 반응 225개에서 MAE 20.81%p로, 평균만 내놓는 기준선(26.36%p)보다 낫다.
**모델이 망가진 게 아니다.** (7절, 그림 3)

**3. 그런데 이 경로의 입력은 학습 분포 밖이다.** 두 모델 다 Buchwald–Hartwig C–N
짝지음으로 학습됐는데 이 경로 네 단계는 다른 반응 부류다. DRFP 진단값이 이를
뒷받침한다 — 학습 반응과의 최근접 유사도가 0.0403 ~ 0.0809로 낮고, 나무 간
표준편차는 27.86 ~ 31.84%p로 크다. 입력이 멀리 떨어져 있다는 뜻이다.

**4. 그래서 수율로 쓰지 않았다.** 단계 수율을 곱해 전체 수율을 만들지 않았고,
수율로 경로 순위를 매기지 않았다. 숫자는 지우지 않고 "원시 출력"과 "적용 여부"를
나눠 적었다.

이것은 지침서의 요구를 따른 것이다 — "예측 실패나 데이터 부족을 숨기거나 허구의
결과를 만들어내지 말 것", "모델의 예측값·문헌 측정값·임의 예시는 출처와 함께
구별한다". 적용 범위 밖의 출력을 수율로 적으면 표는 채워지지만 그 값은 틀린 값이다.

## 🔄 파이프라인

```mermaid
flowchart TB
    accTitle: 실행한 합성 예측 파이프라인
    accDescr: 물질명과 SMILES 입력에서 경로, 조건, 수율 예측과 추가 분석을 거쳐 Solar Pro 4가 보고서를 작성하기까지 실제로 실행한 흐름입니다.

    target_input([📥 물질명과 SMILES]) --> preflight[⚙️ 환경과 입력 검증]
    preflight --> route[🧠 경로: AiZynthFinder · SynthEx]
    route --> cond[🧠 조건: ASKCOS · Parrot]
    cond --> yield_model[🧠 수율: Yield-BERT · DRFP]
    yield_model --> applicability{🔍 학습 범위에 맞나?}
    applicability -->|벗어남| diagnostic[⚠️ 수율로 쓰지 않고 진단값으로 기록]
    applicability -->|맞음| usable[✅ 수율로 사용]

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
| 12 | **하네스 비교** | 같은 Skill을 **OpenCode 1.19.6**에서 실행. 절·그림·표가 모두 일치하고 수치 95.2% 일치. 다만 OpenCode가 쪽수를 잘못 세어 **Skill 문서의 빈 곳을 찾아냈다**(아래) |

### 하네스 비교가 찾아낸 것

OpenCode는 `SKILL.md`만 읽고 보고서 생성·그림·검증·변환을 스스로 해냈다. 한 군데에서 갈렸다.
쪽수를 셀 때 DOCX를 PDF 읽는 도구로 열어 **39쪽**이라는 값을 얻었고, 20쪽 제한을 넘었다고 보고
생성 스크립트를 고치려 했다. 실제 쪽수는 두 보고서 모두 18쪽이었다.

원인은 하네스의 성능이 아니라 `SKILL.md`가 *쪽수를 어떻게 세는지* 적지 않은 것이었다. 지금은
Word로 세라고 명시하고 그 지름길이 왜 틀리는지도 적어 두었다. 비교의 쓸모는 결과가 같다는
확인보다 문서가 비워 둔 자리를 찾아낸 데 있었다.

증거는 [`results/ibuprofen/harness/`](results/ibuprofen/harness/)에 있다.

## 📦 저장소 구조

| 경로 | 내용 |
|---|---|
| [`skill/`](skill/README.md) | **제출용 Skill.** `SKILL.md`(16단계 절차), `scripts/`(20개), `references/`, `templates/` |
| [`report/`](report/README.md) | 최종 보고서 DOCX·PDF |
| [`results/ibuprofen/`](results/ibuprofen/) | 실행 결과 전부 — 원본 모델 출력, 표, 그림, 보고서, 하네스 비교 |
| [`inputs/`](inputs/README.md) | 재현용 입력 JSON |
| [`docs/`](docs/README.md) | 요구사항 추적, 모델 선정 기록 |
| [`config/`](config/README.md) | 로컬 경로·한도 설정 템플릿 |
| [`practice/`](practice/README.md) | 수업 중 연습 산출물 (제출 범위 밖) |

`results/ibuprofen/` 안에서 `raw/`는 모델이 낸 원본 출력과 오류, `tables/`는 보고서가 인용하는
CSV, `report/`는 생성된 보고서와 생성 기록이다.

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

### 2. 실행

```bash
# 1) 입력 준비
cp inputs/ibuprofen.json results/<이름>/input.json

# 2) Skill 절차를 따른다 (16단계)
#    Solar Pro 4를 읽을 수 있는 하네스에서 skill/SKILL.md 를 실행한다
```

보고서 생성만 다시 하려면:

```bash
export BAZE_API_KEY=...          # 키는 환경변수로만 전달한다
.venv/Scripts/python skill/scripts/generate_report.py --dir results/ibuprofen --out results/ibuprofen/report
.venv/Scripts/python skill/scripts/check_numbers.py   --report results/ibuprofen/report/report.md --dir results/ibuprofen
```

`check_numbers.py` 는 보고서의 수치가 `raw/` 와 `tables/` 의 값인지 본다. 근거를 찾을 때
보고서 자신과 `report/` · `harness/` 아래 파일은 뺀다. 그러지 않으면 보고서가 자기 자신과
일치하는 것만으로 통과해 순환 논증이 된다. 실제로 예전 판이 그랬고, 정수 119종이 보고서에서만
오던 값이었다. 검사기가 작동하는지는 보고서 사본에 그럴듯한 가짜 값 다섯 개를 넣어 확인했고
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
- [x] 경로·조건·수율 각 분야의 실제 모델 결과 또는 실패 사유를 기록했다 — 분야마다 모델 둘, 수율은 적용 불가 판정과 그 근거
- [x] 구조식 이미지와 단계별 반응물을 보고서에 포함했다 — 그림 1·2·4
- [x] 모델 버전, 입력, 설정, 원본 출력 및 오류 로그를 보존했다 — [`results/ibuprofen/raw/`](results/ibuprofen/raw/), `model_versions.json`
- [x] Solar Pro 4가 Skill을 읽고 최종 DOCX를 작성했다 — [`generation_log.json`](results/ibuprofen/report/generation_log.json)에 절별 호출 기록
- [x] 보고서가 20페이지 이하이며 AI 예측과 실험값을 명확히 구분한다 — 20쪽. 실험값은 출처를 표에 병기
