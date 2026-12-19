# 내려받아야 하는 자산

저장소에 넣지 않은 파일 목록이다. 용량이 크거나(합계 8.8 GB) 배포처의 조건을 따라야 해서
받는 방법과 놓을 경로만 적는다. 비밀 값은 어디에도 적지 않는다.

## 1. AiZynthFinder 공개 자산

`aizynthfinder` 를 설치하면 함께 오는 내려받기 명령을 쓴다.

```bash
conda activate aizynth
download_public_data assets/models/aizynthfinder
```

받고 나면 `assets/models/aizynthfinder/` 가 아래와 같아야 한다. SHA-256 은 이번 실행에 쓴
파일의 앞 16자리다.

| 파일 | 크기 | SHA-256 앞 16자리 | 쓰임 |
|---|---:|---|---|
| `uspto_model.onnx` | 87.3 MB | `bd0a3cb74cd7068d` | 확장 정책 |
| `uspto_templates.csv.gz` | 3.2 MB | `a4f1945e90cfa195` | 확장 정책 템플릿 |
| `uspto_filter_model.onnx` | 16.0 MB | `ad29aa32bdfcbe37` | 필터 정책 |
| `uspto_ringbreaker_model.onnx` | 14.3 MB | `1bf0690352d9e921` | 이번 실행에서는 쓰지 않음 |
| `uspto_ringbreaker_templates.csv.gz` | 0.4 MB | `5616a056454b10a2` | 이번 실행에서는 쓰지 않음 |
| `zinc_stock.hdf5` | 632.5 MB | `99d39a6f807c3e81` | 재고 |

같은 폴더의 `config.yml` 이 이 파일들을 가리킨다. **`download_public_data` 가 만드는
`config.yml` 은 절대 경로를 적는다.** 다른 컴퓨터에서는 그 경로를 자기 경로로 고쳐야 한다.

```yaml
expansion:
  uspto:
    - <저장소 절대경로>/assets/models/aizynthfinder/uspto_model.onnx
    - <저장소 절대경로>/assets/models/aizynthfinder/uspto_templates.csv.gz
filter:
  uspto: <저장소 절대경로>/assets/models/aizynthfinder/uspto_filter_model.onnx
stock:
  zinc: <저장소 절대경로>/assets/models/aizynthfinder/zinc_stock.hdf5
```

실행할 때 이 파일을 `--config` 로 넘긴다. 라이선스는 AiZynthFinder 와 같은 MIT 이고
로그인은 필요 없다.

## 2. 모델 저장소와 체크포인트

`_models/` 아래에 받는다. 합계 약 8.1 GB 다.

| 경로 | 받는 방법 | 비고 |
|---|---|---|
| `_models/rxn_yields` | `git clone https://github.com/rxn4chemistry/rxn_yields` → 커밋 `d9e6b87` | 학습된 체크포인트가 저장소에 함께 들어 있다. **보고한 수율은 `trained_models/uspto` 에서 나온다** — `uspto_gram_random_test_epochs_2_pretrained` 와 `uspto_milligram_random_test_epochs_2_pretrained`, 그리고 음성 대조로 쓰는 두 `_randomized` 짝. `trained_models/buchwald_hartwig/FullCV_01_split_2768/checkpoint-1730-epoch-10` 도 함께 돌리지만 이 경로에는 적용 범위 밖이다. USPTO 수율 **원자료는 저장소에 없다**(`data/uspto/README.md` 가 Box 링크만 준다). 역변환에 쓰는 평균·표준편차는 `nbs/02_uspto_data_exploration.ipynb` 에 저장된 출력에서 읽는다 |
| `_models/drfp` | `git clone https://github.com/reymond-group/drfp` → 커밋 `f3b7134` | 회귀기는 `data/az/az-2048-3-true.pkl.gz` 의 공식 분할 0번으로 직접 학습한다 |
| `_models/Parrot` | `git clone https://github.com/wangxr0526/Parrot` → 커밋 `0fb2325` | 체크포인트 `outputs/Parrot_train_in_USPTO_Condition_enhance` 는 저장소 안내에 따로 받는다 |
| `_models/context_recommender` | `git clone https://gitlab.com/mlpds_mit/askcosv2/context_recommender` → 커밋 `d3422bf` | 모델 자산은 저장소 안내를 따른다. Docker 는 쓰지 않았다 |
| `_models/synthex` | `git clone -b submission https://github.com/schwallergroup/synthex` → 커밋 `e4ff392` | |

로그인이나 사용 승인이 필요한 자산은 없었다. 각 저장소의 라이선스를 따른다.

## 3. 윈도우에서 손봐야 했던 것

두 곳은 예측 로직이 아니라 윈도우 호환성 문제다. 고치기 전 원본은 같은 자리에 `*.orig` 로
남겨 두었다.

| 파일 | 고친 내용 | 이유 |
|---|---|---|
| `_models/Parrot/inference.py` | `test_df.text.parallel_apply` → `test_df.text.apply` | pandarallel 이 윈도우 spawn 방식에서 작업자 프로세스로 함수를 넘기지 못한다 |
| `_models/synthex/src/synthex/artifacts.py` (4곳) | `write_text`/`read_text` 에 `encoding="utf-8"`, `newline="\n"` 지정 | 체크포인트 digest 를 LF 기준으로 계산하는데 윈도우 텍스트 모드가 LF 를 CRLF 로 바꿔 저장해, 같은 내용인데도 체크포인트를 다시 읽지 못한다 |

## 4. 환경변수

| 이름 | 쓰는 곳 |
|---|---|
| `BAZE_API_KEY` | Solar Pro 4 보고서 작성, SynthEx 의 Gemini 호출 |

값은 환경변수로만 넘긴다. 저장소의 어떤 파일에도 적지 않는다.

## 5. 다시 실행하지 않고 보고서만 만들 때

모델 자산 없이도 `results/<이름>/raw/` 와 `tables/` 가 이미 있으면 보고서 생성부터 할 수 있다.
필요한 것은 후처리 환경(`.venv`)과 `BAZE_API_KEY` 뿐이다.

```bash
.venv/Scripts/python.exe skill/scripts/generate_report.py --dir results/ibuprofen --out results/ibuprofen/report
.venv/Scripts/python.exe skill/scripts/check_numbers.py --report results/ibuprofen/report/report.md --dir results/ibuprofen --log results/ibuprofen/raw/number_check.json
.venv/Scripts/python.exe skill/scripts/md_to_docx.py results/ibuprofen/report/report.md results/ibuprofen/report/report.docx
```

쪽수 확인과 PDF 내보내기는 Word 로 한다. 방법은 `skill/SKILL.md` 의 마지막 단계에 있다.
