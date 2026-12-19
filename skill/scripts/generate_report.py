"""Write the final report with Solar Pro 4 and nothing else.

The assignment requires that the report prose be written by Solar Pro 4, so this
script never writes a sentence of the report itself.  What it does is decide
exactly which evidence each section may see, hand that evidence to the model
together with the rules in ``templates/report_prompt.md``, and save the result.

Two choices keep the numbers honest:

* The verified CSV tables are converted to markdown here and the model is told
  to reproduce them unchanged.  A model that retypes figures gets some of them
  wrong; a model that copies a finished table does not.
* Each section receives only its own evidence.  A section cannot cite a number
  it was never shown, which makes ``check_numbers.py`` meaningful rather than
  decorative.

If the prose needs to change, edit ``templates/report_prompt.md`` or the section
briefs below and run this again.  Do not edit ``report.md`` by hand: the next run
would silently discard the edit, and the report would stop matching the evidence.

The API key is read from the environment and is never written to any output.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from urllib import error, request

DEFAULT_ENDPOINT = "https://factchat-cloud.mindlogic.ai/v1/gateway/chat/completions"
DEFAULT_MODEL = "solar-pro4"
# Sentinel for --reasoning-effort: send no reasoning field at all.
REASONING_OFF = "off"
# Values the Upstage Chat Completions API documents for reasoning_effort
# (console.upstage.ai/api/chat, read 2026-12-19).  Sending anything else is a
# typo, and finding that out after fourteen paid calls is too late.
REASONING_VALUES = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
# For Solar Pro 4 the docs say reasoning is off unless turned on: none and
# minimal keep it off, low and above turn it on.
REASONING_ON = ("low", "medium", "high", "xhigh", "max")
# Reasoning tokens are spent out of the completion budget, so a ceiling that is
# comfortable with reasoning off can be swallowed whole by the reasoning alone,
# leaving content null.  The docs warn about this; the number is ours.
# Measured, not guessed.  With reasoning on, one section's reasoning alone reached
# 9,874 tokens, and the budget has to hold that plus the answer.  A 16,384 budget ran
# six sections and then returned an empty body; 65,536 completed all fourteen.
DEFAULT_MAX_TOKENS = 4096
MIN_MAX_TOKENS_WITH_REASONING = 65536


# --- evidence helpers -------------------------------------------------------
# The CSV headers are machine field names. A Korean report has to show Korean
# column names, and asking the model to translate them invites it to rename a
# column into something the data does not say, so the mapping is fixed here.
HEADER_KO = {
    "forward_step": "단계",
    "id": "반응 번호",
    "reaction_class_ko": "반응 유형",
    "reactants": "전구체",
    "product": "생성물",
    "policy_probability": "정책 확률",
    "aizynth_template_label": "템플릿 라벨",
    "reactant_stock": "전구체 재고",
    "model": "모델",
    "rank": "순위",
    "components": "성분",
    "temperature_C": "온도(°C)",
    "score": "점수",
    "review_flags": "검토 필요 사항",
    "uspto_gram_percent": "USPTO gram(%)",
    "uspto_milligram_percent": "USPTO mg(%)",
    "uspto_control_milligram_percent": "무작위 대조(%)",
    "yieldbert_bh_raw_percent": "B-H 원시(%)",
    "yieldbert_bh_applicable": "B-H 수율 적용",
    "yieldbert_raw_percent": "Yield-BERT 원시 출력(%)",
    "drfp_raw_percent": "DRFP 원시 출력(%)",
    "drfp_tree_std_pp": "DRFP 나무 간 표준편차(%p)",
    "yieldbert_applicable": "Yield-BERT 수율 적용",
    "drfp_applicable": "DRFP 수율 적용",
    "reported_yield_percent": "보고 수율(%)",
    "check": "항목",
    "value": "값",
    # 추가 분석에서 쓰는 열 이름.
    "enthalpy_pm7_only_kcal": "반응 엔탈피 PM7만(kcal/mol)",
    "enthalpy_anchored_kcal": "반응 엔탈피 보정(kcal/mol)",
    "enthalpy_anchored_kj": "반응 엔탈피 보정(kJ/mol)",
    "thermal_character": "발열·흡열",
    "anchored_species": "실험값으로 바꾼 화학종",
    "name": "물질",
    "formula": "분자식",
    "pm7_heat_kcal": "PM7 생성 엔탈피(kcal/mol)",
    "experimental_heat_kcal": "실험 생성 엔탈피(kcal/mol)",
    "error_kcal": "오차(kcal/mol)",
    "experimental_reference": "실험값 출처",
    "role": "역할",
    "species_name": "물질",
    "buried_volume_percent": "묻힌 부피 비율(%)",
    "atom_sasa_A2": "용매 접근 넓이(Å²)",
    "heavy_atoms_within_4A": "4 Å 안 무거운 원자",
    "non_bonded_heavy_atoms_within_4A": "4 Å 안 비결합 무거운 원자",
    "step_temperature_C": "단계 온도(°C)",
    "proposed_by": "제안한 모델",
    "kind": "구분",
    "melting_point_C": "녹는점(°C)",
    "boiling_point_C": "끓는점(°C)",
    "state_at_step_temperature": "그 온도에서의 상태",
    "degrees_below_boiling": "끓는점까지 남은 온도(°C)",
}
CELL_KO = {"True": "예", "False": "아니오"}
# Parrot names its output slots in English. The slot is part of the answer (it
# says whether a component is the solvent, the reagent or the catalyst), so it
# is kept and translated rather than dropped.
SLOT_KO = {
    "catalyst1": "촉매1", "catalyst2": "촉매2",
    "solvent1": "용매1", "solvent2": "용매2",
    "reagent1": "시약1", "reagent2": "시약2",
}
EMPTY_KO = {
    "보고 수율(%)": "예측하지 못함",
    "온도(°C)": "예측하지 않음",
    "검토 필요 사항": "없음",
    "녹는점(°C)": "추정값 없음",
    "끓는점(°C)": "추정값 없음",
    "그 온도에서의 상태": "판정하지 않음",
    "끓는점까지 남은 온도(°C)": "판정하지 않음",
    "용매 접근 넓이(Å²)": "계산하지 못함",
}


def csv_to_markdown(path: Path, drop: tuple[str, ...] = ()) -> str:
    """Render a verified CSV as a markdown table.

    ``drop`` removes columns from the printed table only. The full CSV stays in
    ``tables/`` as the evidence of record. Eight narrow columns of long IUPAC
    names break mid-token on an A4 page, so a column that repeats one value on
    every row, or that holds an internal identifier, belongs in the prose or in
    the CSV rather than in the report table.
    """
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.reader(handle) if row]
    if not rows:
        return ""
    keep = [i for i, column in enumerate(rows[0]) if column not in drop]
    rows = [[row[i] for i in keep if i < len(row)] for row in rows]
    head = [HEADER_KO.get(column, column) for column in rows[0]]
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    for row in rows[1:]:
        cells = [(cell or "").replace("|", "/").replace("\n", " ").strip() for cell in row]
        cells += [""] * (len(head) - len(cells))
        translated = []
        for column, cell in zip(head, cells):
            if not cell:
                translated.append(EMPTY_KO.get(column, ""))
                continue
            cell = CELL_KO.get(cell, cell)
            for slot, korean in SLOT_KO.items():
                cell = cell.replace(slot + ":", korean + ":")
            translated.append(cell)
        cells = translated
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def block(title: str, content: str) -> str:
    return f"### {title}\n\n{content.strip()}\n"


def render_bibliography(path: Path) -> str:
    """참고문헌 목록을 파일에서 그대로 만든다.

    모델에게 옮겨 적게 하면 DOI 가 한 글자씩 어긋날 수 있고, check_numbers.py 는
    DOI 를 수치로 보지 않아 그런 오류를 잡지 못한다. 그래서 절의 머리글과 안내
    문장은 모델이 쓰되 목록 자체는 이 함수가 만들어 붙인다.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    lines: list[str] = []
    for group in data["groups"]:
        # 항목은 목록 줄로 낸다. 빈 줄로 나누면 문단마다 여백이 붙어 쪽수가 늘어난다.
        lines += ["", f"**{group['title']}**", ""]
        for entry in group["entries"]:
            parts = [f"[{entry['n']}] {entry['text']}"]
            if entry.get("doi"):
                parts.append(f"DOI: {entry['doi']}")
            if entry.get("url"):
                parts.append(entry["url"])
            line = " ".join(parts)
            if entry.get("used_for"):
                line += f" — {entry['used_for']}"
            lines.append(f"- {line}")
    nist = data["nist_primary_sources"]
    lines += ["", "**표 8 의 실험값 1차 출처**", "", nist["note"], "",
              ", ".join(nist["labels"]) + "."]
    return "\n".join(lines).strip()


def json_block(title: str, value) -> str:
    return block(title, "```json\n" + json.dumps(value, ensure_ascii=False, indent=2) + "\n```")


# --- sections ---------------------------------------------------------------
def build_sections(root: Path, summary: dict, synthex: dict | None, tables: dict, extra: dict,
                   step_notes: str, drfp: dict, uspto_yield: dict, uspto_overall: dict,
                   bibliography: str) -> list[dict]:
    target = summary["target"]
    route = summary["route"]
    yields = summary["yields"]
    # 근거 JSON 의 키가 그대로 본문 문장에 실리는 일이 있어 한국어 이름으로 바꿔 넘긴다.
    _ov = uspto_overall["overall_yield_percent"]
    overall_ko = {
        "USPTO gram 모델": _ov["uspto_gram"],
        "USPTO milligram 모델": _ov["uspto_milligram"],
        "두 모델 평균": _ov["reported_mean_of_two"],
        "무작위 대조": _ov["randomized_control_milligram"],
    }

    drfp_diagnostics = [
        {
            "forward_step": step["forward_step"],
            "nearest_training_similarity": round(
                step["nearest_training_binary_tanimoto"][0]["similarity"], 4),
            "tree_prediction_standard_deviation_percentage_points": round(
                step["tree_prediction_standard_deviation_percentage_points"], 2),
        }
        for step in drfp["route_step_results"]
    ]

    common = {
        step["forward_step"]: summary["conditions"][step["id"]]["top1_common_components"]
        for step in route["steps"]
    }
    flags = {
        step["forward_step"]: [
            {"rank": c["rank"], "flags": c["review_flags"]}
            for c in summary["conditions"][step["id"]]["askcos"] if c["review_flags"]
        ]
        for step in route["steps"]
    }

    sections = [
        {
            "key": "summary",
            "brief": (
                "보고서 맨 앞의 요약을 쓴다. 제목은 `## 요약` 이다.\n"
                "경로, 조건, 수율, 경로 모델 비교에 대해 각각 한 문장씩 쓴다.\n"
                "한 문장은 60자를 넘기지 않는다. 긴 목록을 한 문장에 늘어놓지 않고 핵심만 쓴다.\n"
                "반응 유형 네 개를 모두 나열하지 않는다. 전략 세 개를 모두 나열하지 않는다.\n"
                "SynthEx의 평가 등급은 한국어로 옮긴다(excellent 는 '매우 높음', good 은 '높음').\n"
                "두 문단으로 나눠 쓴다. 표와 그림은 넣지 않는다."
            ),
            "evidence": [
                json_block("목표 물질", target),
                json_block("AiZynthFinder 경로 개요", {
                    "step_count": len(route["steps"]),
                    "target_in_original_stock": route["target_in_original_stock"],
                    "routes_generated": route["search"]["routes_generated"],
                    "routes_solved": route["search"]["routes_solved"],
                    "reaction_classes": [s["reaction_class_ko"] for s in route["steps"]],
                }),
                json_block("조건 모델 상위 1순위 성분의 공통 부분(단계번호: 공통 성분)", common),
                json_block("수율 적용 판정", {
                    "applicable_steps": sum(
                        1 for v in yields["per_step"].values()
                        if v["applicable"]["yieldbert"] or v["applicable"]["drfp"]),
                    "total_steps": len(yields["per_step"]),
                    "ranking_permitted": yields["ranking_permitted"],
                }),
                json_block("SynthEx 개요", {
                    "executed": synthex is not None,
                    "strategies": (synthex or {}).get("strategies", []),
                    "routes": [
                        {"step_count": r["step_count"], "rating": r["feasibility_rating"]}
                        for r in (synthex or {}).get("routes", [])
                    ],
                }),
            ],
        },
        {
            "key": "s1",
            "brief": (
                "`## 1. 선택한 물질과 이유` 절을 쓴다.\n"
                "목표 물질이 무엇인지, 왜 이 물질을 골랐는지를 근거 자료의 탐색 결과에 기대어 쓴다.\n"
                "선정 이유는 주어진 `selection_rationale` 의 내용을 벗어나지 않는다.\n"
                "이 물질의 약효나 용도를 소개하지 않는다. 근거 자료는 탐색 결과만 담고 있으므로\n"
                "탐색 결과로 설명할 수 있는 것만 쓴다.\n"
                "표와 그림은 넣지 않는다. 네 문단 이내로 쓴다."
            ),
            "evidence": [
                json_block("입력", json.loads((root / "input.json").read_text(encoding="utf-8"))),
                json_block("기본 설정 탐색 결과", route["plain_run"]),
                json_block("채택한 탐색 결과", route["search"]),
                json_block("목표 물질의 재고 등재 여부", {
                    "target_in_original_stock": route["target_in_original_stock"]}),
            ],
        },
        {
            "key": "s2",
            "brief": (
                "`## 2. 합성 경로` 절을 쓴다.\n"
                "먼저 `![그림 1. AiZynthFinder가 채택한 정방향 합성 경로](figures/fig1_route.png){width=15}` 를 넣는다.\n"
                "이어서 `표 1. 단계별 반응` 캡션과 함께 주어진 경로 표를 **그대로** 옮긴다.\n"
                "그 다음 각 단계에서 어떤 결합이 바뀌는지를 단계 설명 자료에 있는 내용만으로 쓴다.\n"
                "AiZynthFinder의 템플릿 라벨이 네 단계 모두 인식되지 않았다는 사실과, 그래서 반응 유형을\n"
                "사람이 직접 검토해 붙였다는 사실을 쓴다. 역합성 반응식이 부산물을 적지 않는다는 점도 쓴다."
            ),
            "evidence": [
                block("경로 표 (그대로 옮길 것)", tables["route_steps"]),
                block("단계 설명 자료", step_notes),
                json_block("탐색 설정과 통계", route["search"]),
            ],
        },
        {
            "key": "s3",
            "brief": (
                "`## 3. 두 번째 경로 모델과의 비교` 절을 쓴다.\n"
                "`표 2. SynthEx가 제안한 경로` 캡션의 표를 만든다. 열은 경로, 전략, 단계 수, 실행 가능성 평가,\n"
                "가장 큰 위험 요소로 한다. 값은 근거 자료에서 가져온다.\n"
                "근거 자료의 전략과 위험 요소는 영어로 적혀 있다. 뜻을 바꾸지 말고 한국어로 옮겨 쓴다.\n"
                "실행 가능성 평가도 한국어로 옮긴다(excellent 는 '매우 높음', good 은 '높음').\n"
                "화합물은 가능하면 한국어 이름으로 쓴다.\n"
                "그 뒤 두 경로 모델이 서로 다른 경로를 낸 사실과, 그 차이가 어디서 오는지를 쓴다.\n"
                "SynthEx가 제안한 비대칭 촉매 적용 가능성도 한 문단으로 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                json_block("SynthEx 실행 결과", synthex or {}),
                json_block("AiZynthFinder가 채택한 경로", {
                    "step_count": len(route["steps"]),
                    "reaction_classes": [s["reaction_class_ko"] for s in route["steps"]],
                    "template_labels": [s["template_label"] for s in route["steps"]],
                }),
            ],
        },
        {
            "key": "s4",
            "brief": (
                "`## 4. 합성 조건` 절을 쓴다.\n"
                "먼저 `표 3. 단계별 조건 후보 상위 3개` 캡션과 함께 주어진 조건 표를 **그대로** 옮긴다.\n"
                "이어서 `![그림 2. 단계별 1순위 조건 성분의 구조](figures/fig2_conditions.png){width=15}` 를 넣는다.\n"
                "두 조건 모델이 어느 단계에서 같은 답을 냈는지 공통 성분 자료를 근거로 쓴다.\n"
                "ASKCOS 후보 중 검토가 필요한 조합이 있으면 그 이유를 쓴다.\n"
                "Parrot이 온도를 예측하지 않는다는 점과 두 모델의 점수가 수율이 아니라는 점을 쓴다."
            ),
            "evidence": [
                block("조건 표 (그대로 옮길 것)", tables["conditions_top3"]),
                json_block("단계별 1순위 공통 성분", common),
                json_block("검토가 필요한 ASKCOS 후보", flags),
                json_block("조건 모델 설정", {
                    "askcos": summary["models"]["askcos_context_recommender"],
                    "parrot": summary["models"]["parrot"],
                }),
            ],
        },
        {
            "key": "s5",
            "brief": (
                "`## 5. 산출율(수율)` 절을 쓴다.\n"
                "`표 4. 단계별 수율 예측` 캡션과 함께 주어진 수율 표를 **그대로** 옮긴다.\n"
                "첫 문단: 보고한 수율이 USPTO 체크포인트에서 나왔다는 것과, 왜 이 체크포인트는 쓸 수 "
                "있는지를 쓴다. 반응 부류에 묶여 있지 않고 AiZynthFinder 가 경로를 찾은 USPTO 와 같은 "
                "출처라는 점이다. gram 과 milligram 두 저울 모델을 따로 돌렸고 보고 수율은 둘의 "
                "평균이라는 것도 쓴다.\n"
                "둘째 문단: 무작위 대조 열이 무엇인지 쓴다. 반응식을 뒤섞어 학습해 R² 가 0 언저리인 "
                "체크포인트이고, 입력이 달라져도 거의 같은 값을 내놓는다. 진짜 모델은 단계마다 크게 "
                "달라진다. 두 폭을 숫자로 비교해 신호가 있다는 근거로 삼는다.\n"
                "셋째 문단: 전체 수율을 쓴다. 단계 예측을 곱한 값이고 두 저울 모델이 서로 다른 값을 "
                "주므로 범위로 읽어야 한다. 단계마다 R² 가 낮아 곱하면 불확실성이 커진다는 점과, "
                "무작위 대조를 곱한 값도 함께 적어 비교할 수 있게 한다.\n"
                "넷째 문단: Buchwald-Hartwig 체크포인트와 DRFP 회귀는 왜 이 경로에 쓸 수 없는지 쓴다. "
                "표의 원시 출력 열은 그 두 모델의 영역 밖 진단값이지 수율이 아니다. DRFP 진단값"
                "(학습 반응과의 최근접 유사도, 나무 간 표준편차)이 그 판정을 어떻게 뒷받침하는지 쓴다.\n"
                "수율로 경로 순위를 매기지 않았다는 점을 쓴다.\n"
                "실험으로 측정한 수율이 아니라 예측값이라는 점을 분명히 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                block("수율 표 (그대로 옮길 것)", tables["yields"]),
                json_block("USPTO 체크포인트 정보", uspto_yield["models"]),
                json_block("이 체크포인트를 쓴 이유", {"why": uspto_yield["why_this_checkpoint"]}),
                json_block("전체 수율", {**uspto_overall, "overall_yield_percent": overall_ko}),
                json_block("적용 판정 사유", yields["reasons"]),
                json_block("DRFP 진단값", drfp_diagnostics),
                json_block("순위 산정 허용 여부", {"ranking_permitted": yields["ranking_permitted"]}),
            ],
        },
        {
            "key": "s6",
            "brief": (
                "`## 6. 합성 실험에 대한 결론` 절을 쓴다.\n"
                "`표 5. 단계별 권장 조건과 예측 수율` 캡션의 표를 만든다.\n"
                "열은 단계, 반응 유형, 권장 조건(ASKCOS 1순위), 온도(°C), 예측 수율(%)로 한다.\n"
                "예측 수율 열에는 수율 표의 `보고 수율(%)` 값을 그대로 옮긴다. 예·아니오를 쓰지 않는다.\n"
                "값은 근거 자료에서 가져오고 없는 값은 비워 두지 않고 '예측하지 못함'으로 쓴다.\n"
                "그 뒤 이 경로를 실제로 시도한다면 무엇이 정해졌고 무엇이 정해지지 않았는지를 두 문단으로 쓴다.\n"
                "수율은 USPTO 체크포인트로 예측했고 전체 수율도 구했다는 점, 그러나 그 값이 "
                "실험 측정값이 아니고 단계마다 R² 가 낮아 범위로 읽어야 한다는 점을 쓴다.\n"
                "이때 표에 이미 있는 단계별 조건과 온도를 문장으로 다시 나열하지 않는다.\n"
                "표가 말하지 않는 판단만 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                block("경로 표", tables["route_steps"]),
                block("조건 표", tables["conditions_top3"]),
                block("수율 표", tables["yields"]),
                json_block("전체 수율(%)", overall_ko),
            ],
        },
        {
            "key": "s7",
            "brief": (
                "`## 7. 모델의 성능과 한계` 절을 쓴다.\n"
                "`표 6. 모델 검증 결과` 캡션과 함께 주어진 검증 표를 **그대로** 옮긴다.\n"
                "본문에서 표의 값을 다시 쓸 때는 어느 줄에서 가져왔는지 확인하고 옮긴다. "
                "gram 과 milligram 처럼 비슷한 줄이 여럿이면 짝을 바꾸지 않도록 한 번에 한 줄씩 "
                "읽어 쓴다.\n"
                "이어서 `![그림 3. Yield-BERT의 학습 범위 안 대조군](figures/fig3_yieldbert.png){width=14}` 를 넣는다.\n"
                "Buchwald-Hartwig 체크포인트가 학습 범위 안에서는 정확하고 이 경로에서는 쓸 수 없다는 대비를 수치로 쓴다.\n"
                "USPTO 체크포인트는 왜 다른지 한 문단으로 짧게 쓴다. 반응 부류에 묶이지 않아 이 경로에 "
                "쓸 수 있지만 R² 가 낮다. 예측 폭과 무작위 대조 폭을 근거 자료에서 가져와 저울마다 "
                "비교하고, 신호는 있으나 정밀하지 않다고 쓴다. 이 R² 가 배포된 평가 기록이고 우리가 "
                "재현한 값이 아니라는 점도 적는다.\n"
                "DRFP 회귀가 평균 예측 기준보다 얼마나 나은지 쓴다.\n"
                "실행 과정에서 실제로 막혔던 일들을 한 문단으로 쓴다.\n"
                "절 전체를 네 문단 이내로 쓰고 한 문단은 네 문장을 넘기지 않는다. "
                "표에 있는 값을 문장으로 그대로 다시 나열하지 않는다."
            ),
            "evidence": [
                block("검증 표 (그대로 옮길 것)", tables["model_checks"]),
                json_block("Yield-BERT 대조군", yields["checks"]["yieldbert"]),
                json_block("DRFP 회귀 성능", yields["checks"]["drfp_random_forest"]),
                json_block("USPTO 예측 폭과 무작위 대조 폭(%p)", uspto_overall["spread"]),
                # 전체 자릿수를 그대로 보여 주면 보고서가 0.19451833224696147 처럼
                # 베껴 쓴다. 표에 적은 자릿수와 맞춰 둔다.
                json_block("USPTO 체크포인트 성능", {
                    name: {**{k: m[k] for k in ("label", "reported_r2_source",
                                                "inverse_transform_note")},
                           "reported_r2": round(m["reported_r2"], 4),
                           "negative_control_r2": round(m["negative_control_r2"], 4)}
                    for name, m in uspto_yield["models"].items()}),
                json_block("실행 중 발생한 문제", {
                    "aizynthfinder": "채택한 네 단계 모두 템플릿 라벨이 '0.0 Unrecognized' 로 나와 반응 유형을 제공하지 못했다.",
                    "askcos": "기본 포트 9901 이 이 컴퓨터의 Windows 예약 포트 구간에 속해 바인딩할 수 없었고 8901 로 바꿔 실행했다.",
                    "parrot": summary["models"]["parrot"]["local_patches"],
                    "synthex": {
                        "first_attempt": "첫 실행은 전략 생성 직후 'checkpoint digest mismatch: strategies.json' 으로 중단됐다.",
                        "cause": "체크포인트의 digest 는 LF 줄바꿈 문자열로 계산되는데 Windows 의 텍스트 모드 쓰기가 LF 를 CRLF 로 바꿔 저장해, 같은 내용인데도 다시 읽을 때 digest 대조가 실패했다.",
                        "fix": "artifacts.py 의 읽기·쓰기 네 곳에 인코딩과 줄바꿈을 명시해 해결했고 원본은 보존했다.",
                        "final_status": (synthex or {}).get("status"),
                        "completed_stages": (synthex or {}).get("completed_stages", []),
                    },
                    "yield_models": ("Buchwald-Hartwig 체크포인트와 DRFP 회귀는 네 단계 전부에서 적용 범위 밖으로 "
                                     "판정됐다. 같은 저장소의 USPTO 체크포인트는 반응 부류에 묶이지 않아 "
                                     "이 경로에 적용할 수 있었고, 보고한 수율은 거기서 나왔다."),
                }),
            ],
        },
        {
            "key": "s8",
            "brief": (
                "`## 8. 사용한 모델과 설정` 절을 쓴다.\n"
                "`표 7. 사용한 모델` 캡션의 표를 만든다. 열은 역할, 모델, 버전 또는 커밋, 설정, 실행 여부로 한다.\n"
                "근거 자료에 있는 모델을 하나도 빼지 말고 모두 넣는다. 실행하지 않은 모델이 있으면 "
                "'실행하지 않음'과 이유를 쓴다.\n"
                "적용 여부를 말할 때 역할을 섞지 않는다. 경로 모델과 조건 모델에는 수율 적용 여부를 "
                "말하지 않는다. 수율 모델 중에서도 적용할 수 있는 것과 없는 것을 구분해 쓴다.\n"
                "그 뒤 재현에 필요한 사항을 두 문단 이내로 쓴다. API 키 값은 절대 쓰지 않는다.\n"
                "마지막 문장으로 추가 분석에 쓴 도구는 9절부터 11절에서 따로 적는다고 한 번만 알린다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [json_block("모델 설정", summary["models"])],
        },
        {
            "key": "s9",
            "brief": (
                "`## 9. 추가 분석 1 — 양자화학 계산으로 본 단계별 열역학` 절을 쓴다.\n"
                "순서를 반드시 지킨다. 먼저 계산이 얼마나 믿을 만한지 확인한 내용을 쓰고, "
                "그 다음에 반응 엔탈피를 쓴다. 검증을 건너뛰고 엔탈피부터 쓰면 안 된다.\n"
                "첫 문단에서 무엇을 어떻게 계산했는지 두세 문장으로 쓴다. 프로그램 이름과 판 번호, "
                "계산 방법 이름, 기체 상태 기준이라는 점을 적는다.\n"
                "이어서 `표 8. PM7 생성 엔탈피와 실험값 비교` 캡션의 표를 넣는다. 오차가 큰 차례로 "
                "이미 정렬되어 있으니 순서를 바꾸지 않는다.\n"
                "표 바로 뒤 문단에서 평균 절대 오차와, 수소 분자에서 오차가 유독 크다는 점을 쓴다. "
                "수소 분자를 뺀 평균 절대 오차도 함께 적어 둘을 비교한다.\n"
                "그 다음 문단에서, 오차가 큰 작은 분자는 실험값으로 바꾸어 반응 엔탈피를 다시 "
                "계산했다고 쓰고 왜 그렇게 했는지 한 문장으로 적는다.\n"
                "이어서 `![그림 5. 단계별 반응 엔탈피](figures/fig5_enthalpy.png){width=15}` 를 넣는다.\n"
                "그 다음 `표 9. 단계별 반응 엔탈피` 캡션의 표를 넣는다.\n"
                "마지막 문단에서 어느 단계가 발열이고 어느 단계가 흡열인지 쓴다. 보정 전후로 부호가 "
                "바뀐 단계를 반드시 짚고, 보정하지 않은 값을 그대로 썼다면 그 단계의 결론이 "
                "반대가 되었을 것이라고 적는다. 판단의 근거로는 보정한 값을 쓴다.\n"
                "기체 상태 계산이라 용매 효과가 빠져 있고 자유 에너지가 아니라 엔탈피만 본 것이므로 "
                "반응이 실제로 진행되는지는 이 값만으로 말할 수 없다고 한 번 적는다."
            ),
            "evidence": [
                tables["pm7_validation"],
                tables["thermo_steps"],
                json_block("양자화학 계산 요약", extra["mopac"]),
            ],
        },
        {
            "key": "s10",
            "brief": (
                "`## 10. 추가 분석 2 — 3차원 구조로 본 반응 자리의 접근성` 절을 쓴다.\n"
                "첫 문단에서 무엇을 쟀는지 쓴다. 앞 절에서 최적화한 같은 구조를 썼다는 점, 묻힌 부피 "
                "비율은 반응 자리에 반지름 3.5 Å 공을 씌워 그 안이 얼마나 차 있는지 센 값이라는 점, "
                "값이 클수록 시약이 닿기 어렵다는 점을 적는다.\n"
                "이어서 `![그림 4. 반응 자리의 3차원 공간 채움 구조](figures/fig4_cpk.png){width=15}` 를 넣는다.\n"
                "그 다음 `표 10. 반응 자리의 입체 지표` 캡션의 표를 넣는다.\n"
                "이어서 `![그림 6. 반응 자리의 묻힌 부피 비율](figures/fig6_buried.png){width=15}` 를 넣는다.\n"
                "그 뒤 두 문단으로 읽는다. 한 문단은 공격을 받는 자리끼리 비교해 어느 단계가 가장 "
                "붐비고 어느 단계가 가장 트여 있는지 쓴다. 다른 한 문단은 1단계에서 공격하는 자리, "
                "곧 말로네이트의 산성 탄소를 다룬다. 이 자리의 용매 접근 넓이가 유독 작다는 점을 "
                "값과 함께 적고, 그 자리가 공격한 뒤 사차 탄소가 된다는 사실과 이어서 읽는다.\n"
                "마지막에 한계를 한 문장으로 쓴다. 바닥 상태 반응물 한 형태만 본 값이고 전이 상태나 "
                "촉매 표면, 용매는 넣지 않았으므로 반응 속도를 예측하지 않는다고 적는다."
            ),
            "evidence": [
                tables["sterics"],
                json_block("입체 지표 요약", extra["sterics"]),
            ],
        },
        {
            "key": "s11",
            "brief": (
                "`## 11. 추가 분석 3 — 끓는점과 녹는점으로 본 반응 중 상태` 절을 쓴다.\n"
                "첫 문단에서 값의 출처를 쓴다. EPI Suite 판 번호, 내려받은 프로그램이 화면 전용이라 "
                "환경보호청이 같은 판을 제공하는 REST 서비스를 썼다는 점, 온도는 ASKCOS가 단계마다 "
                "1순위로 권한 값이라는 점을 적는다. Parrot은 온도를 예측하지 않으므로 Parrot이 권한 "
                "용매도 ASKCOS 온도에서 봤다는 점을 반드시 적는다.\n"
                "이어서 `표 11. 단계 온도에서의 물질 상태` 캡션의 표를 넣는다.\n"
                "그 뒤 가장 중요한 발견을 한 문단으로 쓴다. 4단계에서 Parrot이 1순위로 권한 용매의 "
                "추정 끓는점이 ASKCOS가 1순위로 권한 온도보다 낮다는 점을 물질 이름과 두 온도를 "
                "모두 적어 쓴다. 두 모델의 1순위를 그대로 합치면 용매가 끓는다는 뜻이고, 그 조합을 "
                "쓰려면 환류 장치를 달거나 온도를 낮춰야 한다고 적는다. 이것은 한 모델만 보아서는 "
                "드러나지 않는 문제라는 점을 한 문장으로 덧붙인다.\n"
                "다음 문단에서 녹는점이 반응 온도보다 높은 경로 물질이 여럿이라는 점을 쓴다. 다만 "
                "반응은 용매에 녹여 하므로 그것만으로 막히지는 않고 용해도를 확인해야 한다는 뜻이라고 "
                "분명히 적는다. 고체라서 반응이 안 된다고 쓰면 안 된다.\n"
                "마지막 문단에서 한계를 쓴다. 추정값이라는 점, 녹는점 추정 오차가 끓는점보다 크다는 점, "
                "추정값이 나오지 않은 물질이 있다는 점을 그 물질 이름과 함께 적는다. 값이 나오지 않은 "
                "물질에 대해서는 상태를 판정하지 않았다고 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                tables["phase_check"],
                json_block("물성 분석 요약", extra["episuite"]),
            ],
        },
    ]
    if "harness" in extra and "harness_comparison" in tables:
        sections.append({
            "key": "s12",
            "brief": (
                "`## 12. 추가 분석 4 — 같은 Skill을 다른 하네스에서 돌린 결과` 절을 쓴다.\n"
                "첫 문단에서 무엇을 비교했는지 쓴다. 같은 SKILL.md, 같은 근거 자료, 같은 모델을 주고 "
                "하네스만 바꾸었다는 점을 적는다. 두 하네스의 이름을 모두 쓴다. 문장이 글자까지 같을 "
                "필요는 없고 절 구성과 수치와 결론이 같으면 재현된 것으로 본다는 기준을 한 문장으로 "
                "밝힌다. 두 번 돌렸고 표와 아래 문단은 **2차 실행** 기준이며, 비교에 넣은 두 판을 "
                "`harness/` 에 그대로 남겨 두었다는 점도 적는다. 이 문단은 네 문장을 넘기지 "
                "않는다.\n"
                "이어서 `표 12. 두 하네스가 만든 보고서 비교` 캡션의 표를 넣는다.\n"
                "그 뒤 한 문단에서 2차 실행에서 같게 나온 것을 쓴다. 절 제목, 넣은 그림, 표의 줄 수가 "
                "모두 같았다는 점과 수치 일치율을 적는다. 한쪽에만 나온 수치는 서로 어긋나는 값이 "
                "아니라 어느 보조 수치를 문장에 넣었는지가 달랐을 뿐이라고 쓰고, 그 수치가 무엇이었는지 "
                "적는다. 그 수치 가운데 몇 개는 양쪽 12절이 각자 읽은 비교 결과를 인용한 것이어서 "
                "자기 자신을 세고 있다는 점을 한 문장으로 밝히고, 실제로 다른 보조 수치가 무엇인지 "
                "적는다. 이 문단은 네 문장을 넘기지 않는다.\n"
                "다음 문단이 이 절에서 가장 중요하다. 두 번 모두 **쪽수를 세는 대목**에서 갈렸다는 "
                "사실을 쓴다. 1차에서는 다른 하네스가 DOCX 를 PDF 읽는 도구로 열어 39쪽이라는 값을 "
                "얻고 제한을 넘었다고 판단했으며 실제 쪽수는 두 보고서 모두 18쪽이었다. 그래서 Skill "
                "문서에 쪽수는 Word 로 센다고 적었다. 2차에서는 같은 하네스가 그 Word 호출을 "
                "PowerShell 한 줄로 직접 짜다 따옴표에서 거듭 막혔고 결국 쪽수를 확인하지 못한 채 "
                "끝냈다. 세는 방법만 적었을 뿐 실행할 명령을 적어 두지 않은 것이 원인이었다고 쓴다.\n"
                "그 문단 끝에 이어서, 쪽수를 세고 PDF 로 내보내는 일을 `skill/scripts/page_count.ps1` 한 줄 "
                "호출로 바꾸어 Skill 문서에 적었다고 쓴다. 그리고 비교의 쓸모는 두 결과가 같았다는 "
                "확인보다 문서가 비워 둔 자리를 두 번 다 같은 곳에서 찾아낸 데 있었다고 한 문장으로 "
                "맺는다. 문단을 새로 나누지 않는다. 절 전체를 세 문단으로 쓴다."
            ),
            "evidence": [
                tables["harness_comparison"],
                json_block("하네스 비교 요약", extra["harness"]),
            ],
        })
    sections.append({
        "key": "s13",
        "brief": (
            "`## 13. 참고문헌` 절을 쓴다. **목록은 쓰지 않는다.** 목록은 프로그램이 이 글 뒤에 "
            "그대로 붙인다. 번호나 저자 이름이나 DOI 를 하나도 쓰지 마라.\n"
            "머리글 바로 아래에 짧은 문단 하나만 쓴다. 그 문단에 다음을 담는다.\n"
            "- 목록이 모델의 논문, 계산 방법의 출처, 쓴 소프트웨어와 데이터베이스, 코드 저장소로 "
            "나뉜다는 것\n"
            "- 서지정보는 사람이 하나씩 찾아 확인한 것만 적었고, 확인하지 못한 것은 지어내지 않고 "
            "저장소 주소와 커밋으로만 적었다는 것\n"
            "- 각 항목 끝에 그 문헌을 이 보고서의 어느 대목에 썼는지 적어 두었다는 것\n"
            "- 표 8 의 실험값 출처 이름들은 NIST Chemistry WebBook 이 각 값에 붙여 둔 1차 출처이며 "
            "목록 끝에 모아 두었다는 것\n"
            "문단은 네 문장을 넘지 않게 한다."
        ),
        "evidence": [
            block("목록에 들어갈 항목의 묶음 이름", "모델과 계산 방법 / 소프트웨어와 데이터베이스 / 코드 저장소"),
        ],
        "literal": bibliography,
    })
    return sections


# --- model call -------------------------------------------------------------
def model_limits(endpoint: str, api_key: str, model: str) -> dict | None:
    """Ask the gateway for the model's context and output limits.

    The listing endpoint is not metered, so this costs nothing and pins two
    numbers that otherwise only live in a vendor web page.  Returns None if the
    listing cannot be read; the run then goes ahead with the limits unrecorded
    rather than failing over a bookkeeping call.
    """
    url = endpoint.split("/chat/completions")[0] + "/models"
    try:
        req = request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
        with request.urlopen(req, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except Exception as exc:                      # noqa: BLE001 - never fatal
        print(f"warning: could not read {url}: {exc}", file=sys.stderr)
        return None
    for entry in body.get("data", []):
        if entry.get("id") == model:
            return {
                "context_limit": entry.get("context_limit"),
                "max_output_tokens": entry.get("max_output_tokens"),
                "lifecycle": entry.get("lifecycle"),
                "deprecated_at": entry.get("deprecated_at"),
            }
    print(f"warning: {model} is not in {url}", file=sys.stderr)
    return None


def call_model(endpoint: str, api_key: str, model: str, system: str, user: str,
               temperature: float, max_tokens: int, timeout: float,
               reasoning_effort: str | None = None) -> tuple[str, dict, str | None]:
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    # REASONING_OFF means the field is not sent at all, which is what produced
    # the submitted report.  Any other value is sent verbatim.
    if reasoning_effort and reasoning_effort != REASONING_OFF:
        payload["reasoning_effort"] = reasoning_effort
    req = request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    choice = body["choices"][0]
    content = choice["message"].get("content")
    if content is None:
        # Documented failure mode: with reasoning on, the reasoning can use the
        # whole completion budget and the answer never starts.
        raise SystemExit(
            f"the model returned no content (finish_reason={choice.get('finish_reason')}). "
            f"With reasoning on, reasoning tokens come out of --max-tokens "
            f"(currently {max_tokens}); raise it and run again.")
    return content, body.get("usage", {}), choice.get("finish_reason")


def clean(text: str) -> str:
    """Drop stray code fences the model may wrap a whole section in."""
    lines = [line for line in text.strip().splitlines()]
    while lines and lines[0].strip().startswith("```"):
        lines.pop(0)
    while lines and lines[-1].strip().startswith("```"):
        lines.pop()
    return "\n".join(lines).strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, help="results/<target> directory")
    parser.add_argument("--out", required=True, help="report output directory")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--prompt", default="skill/templates/report_prompt.md")
    parser.add_argument("--temperature", type=float, default=0.2)
    # default=None so an explicit low value can be told apart from the default,
    # which is raised automatically when reasoning is on.
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument(
        "--reasoning-effort", default=REASONING_OFF,
        help=(f"'{REASONING_OFF}' (default) sends no reasoning field, which is what "
              "produced the submitted report. Any other value is passed to the API "
              "as reasoning_effort. Changing it changes the report, so the whole "
              "report must be regenerated and re-verified."))
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--api-key-env", default="BAZE_API_KEY")
    args = parser.parse_args()

    if args.reasoning_effort != REASONING_OFF and args.reasoning_effort not in REASONING_VALUES:
        raise SystemExit(
            f"--reasoning-effort {args.reasoning_effort!r} is not a documented value. "
            f"Use {REASONING_OFF} (send no field) or one of: {', '.join(REASONING_VALUES)}.")
    # Reasoning tokens come out of the same budget as the answer, so a budget sized
    # for the answer alone comes back with an empty body.  Raise our own default
    # rather than refusing to run; only argue with a number the caller chose.
    explicit_max_tokens = args.max_tokens is not None
    if args.max_tokens is None:
        args.max_tokens = DEFAULT_MAX_TOKENS
    if args.reasoning_effort in REASONING_ON and args.max_tokens < MIN_MAX_TOKENS_WITH_REASONING:
        if explicit_max_tokens:
            raise SystemExit(
                f"--reasoning-effort {args.reasoning_effort} turns reasoning on, and reasoning "
                f"tokens are spent out of --max-tokens, which you set to {args.max_tokens}. "
                f"One section's reasoning alone has reached 9,874 tokens, so the answer never "
                f"starts and the body comes back empty. Pass at least "
                f"{MIN_MAX_TOKENS_WITH_REASONING}, or run with --reasoning-effort "
                f"{REASONING_OFF}, which is what produced the submitted report.")
        print(f"note: --reasoning-effort {args.reasoning_effort} turns reasoning on, so "
              f"--max-tokens is raised from {DEFAULT_MAX_TOKENS} to "
              f"{MIN_MAX_TOKENS_WITH_REASONING} for this run. Reasoning is spent out of that "
              f"budget and {DEFAULT_MAX_TOKENS} leaves no room for the answer.", file=sys.stderr)
        args.max_tokens = MIN_MAX_TOKENS_WITH_REASONING

    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        raise SystemExit(
            f"{args.api_key_env} is not set. Put the key in the environment; "
            "it must never be written into a file in this repository."
        )

    root = Path(args.dir).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    step_notes = (root / "step_notes.md").read_text(encoding="utf-8")
    drfp = json.loads((root / "raw" / "drfp_route_results.json").read_text(encoding="utf-8"))
    synthex_path = root / "synthex_summary.json"
    synthex = json.loads(synthex_path.read_text(encoding="utf-8")) if synthex_path.exists() else None
    extra = json.loads((root / "extra_summary.json").read_text(encoding="utf-8"))
    uspto_yield = json.loads((root / "raw" / "uspto_yield_results.json").read_text(encoding="utf-8"))
    uspto_overall = json.loads((root / "raw" / "uspto_overall_yield.json").read_text(encoding="utf-8"))
    # Columns dropped from the printed tables only; tables/*.csv keeps every column.
    drop_columns = {
        "route_steps": ("id", "aizynth_template_label"),
        # 표가 넓어지면 값이 끊긴다. 아래 열은 본문 문장으로 옮기고 CSV 에는 그대로 둔다.
        "yields": ("id", "drfp_tree_std_pp", "yieldbert_bh_applicable", "drfp_applicable"),
        # 열이 많으면 인쇄된 표에서 값이 중간에 끊긴다. 아래 열은 다른 열에서 읽어낼 수
        # 있거나 근거 JSON 에 그대로 들어 있으므로 표에서만 뺀다. CSV 는 그대로 둔다.
        "thermo_steps": ("enthalpy_anchored_kj",),
        "sterics": ("non_bonded_heavy_atoms_within_4A",),
        "phase_check": ("kind", "degrees_below_boiling"),
    }
    tables = {
        p.stem: csv_to_markdown(p, drop_columns.get(p.stem, ()))
        for p in (root / "tables").glob("*.csv")
    }

    system = Path(args.prompt).read_text(encoding="utf-8")
    bibliography = render_bibliography(Path("skill/references/bibliography.json"))
    sections = build_sections(root, summary, synthex, tables, extra, step_notes, drfp,
                              uspto_yield, uspto_overall, bibliography)

    name_ko = summary["target"]["name_ko"]
    pieces = [f"# {name_ko} 합성 보고서", ""]
    log = {
        "model": args.model,
        "endpoint": args.endpoint,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "reasoning_effort": args.reasoning_effort,
        "model_limits": model_limits(args.endpoint, api_key, args.model),
        "prompt_template_sha256": hashlib.sha256(system.encode("utf-8")).hexdigest(),
        "sections": [],
    }

    for section in sections:
        user = (
            "# 지시\n\n" + section["brief"]
            + "\n\n# 근거 자료\n\n" + "\n".join(section["evidence"])
        )
        started = time.time()
        try:
            text, usage, finish_reason = call_model(
                args.endpoint, api_key, args.model, system, user, args.temperature,
                args.max_tokens, args.timeout, args.reasoning_effort)
        except (error.URLError, error.HTTPError, OSError, KeyError, ValueError) as exc:
            raise SystemExit(f"section {section['key']} failed: {type(exc).__name__}: {exc}")
        elapsed = round(time.time() - started, 2)
        text = clean(text)
        pieces += [text, ""]
        if section.get("literal"):
            pieces += [section["literal"], ""]
        log["sections"].append({
            "key": section["key"],
            "brief_sha256": hashlib.sha256(section["brief"].encode("utf-8")).hexdigest(),
            "evidence_sha256": hashlib.sha256(
                "\n".join(section["evidence"]).encode("utf-8")).hexdigest(),
            "characters": len(text),
            "usage": usage,
            "finish_reason": finish_reason,
            "elapsed_seconds": elapsed,
        })
        print(f"{section['key']}: {len(text)} 자 / {elapsed} 초", file=sys.stderr, flush=True)

    # The three things that silently invalidate a run.  None of them raise an
    # error at the API, so they have to be looked for here.
    truncated = [x["key"] for x in log["sections"] if x["finish_reason"] == "length"]
    if truncated:
        raise SystemExit(
            "these sections hit the max_tokens ceiling and are cut off mid-text: "
            + ", ".join(truncated)
            + f" (--max-tokens {args.max_tokens}). Raise it and run again; "
              "do not patch the text by hand.")

    def reasoning_tokens(entry: dict) -> int:
        details = entry["usage"].get("completion_tokens_details") or {}
        return details.get("reasoning_tokens") or 0

    total_reasoning = sum(reasoning_tokens(x) for x in log["sections"])
    # none and minimal are documented as keeping reasoning off, so zero
    # reasoning tokens is the correct outcome for them, not a silent failure.
    asked_for_reasoning = args.reasoning_effort in REASONING_ON
    log["reasoning_tokens_total"] = total_reasoning
    # False means the server accepted the request but reasoned for zero tokens,
    # i.e. the setting did nothing.  Recording the value is the point: a report
    # that claims a reasoning level it never got is not reproducible.
    log["reasoning_honoured"] = bool(total_reasoning) if asked_for_reasoning else None
    if asked_for_reasoning and not total_reasoning:
        print(
            f"warning: --reasoning-effort {args.reasoning_effort} was sent but the "
            "server reported reasoning_tokens=0 for every section. The setting was "
            "ignored; this report is not a reasoning run.",
            file=sys.stderr)

    max_prompt = max(x["usage"].get("prompt_tokens", 0) for x in log["sections"])
    log["max_prompt_tokens"] = max_prompt
    limit = (log["model_limits"] or {}).get("context_limit")
    if limit and max_prompt > 0.8 * limit:
        print(f"warning: largest prompt is {max_prompt} tokens against a context "
              f"limit of {limit}", file=sys.stderr)

    report = out_dir / "report.md"
    report.write_text("\n".join(pieces).rstrip() + "\n", encoding="utf-8")
    (out_dir / "generation_log.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {report}", file=sys.stderr)


if __name__ == "__main__":
    main()
