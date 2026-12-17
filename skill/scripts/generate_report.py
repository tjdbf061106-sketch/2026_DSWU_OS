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
    "yieldbert_raw_percent": "Yield-BERT 원시 출력(%)",
    "drfp_raw_percent": "DRFP 원시 출력(%)",
    "drfp_tree_std_pp": "DRFP 나무 간 표준편차(%p)",
    "yieldbert_applicable": "Yield-BERT 수율 적용",
    "drfp_applicable": "DRFP 수율 적용",
    "reported_yield_percent": "보고 수율(%)",
    "check": "항목",
    "value": "값",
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


def json_block(title: str, value) -> str:
    return block(title, "```json\n" + json.dumps(value, ensure_ascii=False, indent=2) + "\n```")


# --- sections ---------------------------------------------------------------
def build_sections(root: Path, summary: dict, synthex: dict | None, tables: dict,
                   step_notes: str, drfp: dict) -> list[dict]:
    target = summary["target"]
    route = summary["route"]
    yields = summary["yields"]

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
                "SynthEx 의 평가 등급은 한국어로 옮긴다(excellent 는 '매우 높음', good 은 '높음').\n"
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
                "먼저 `![그림 1. AiZynthFinder가 채택한 정방향 합성 경로](figures/fig1_route.png){width=16}` 를 넣는다.\n"
                "이어서 `표 1. 단계별 반응` 캡션과 함께 주어진 경로 표를 **그대로** 옮긴다.\n"
                "그 다음 각 단계에서 어떤 결합이 바뀌는지를 단계 설명 자료에 있는 내용만으로 쓴다.\n"
                "AiZynthFinder 의 템플릿 라벨이 네 단계 모두 인식되지 않았다는 사실과, 그래서 반응 유형을\n"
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
                "SynthEx 가 제안한 비대칭 촉매 적용 가능성도 한 문단으로 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                json_block("SynthEx 실행 결과", synthex or {}),
                json_block("AiZynthFinder 가 채택한 경로", {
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
                "이어서 `![그림 2. 단계별 1순위 조건 성분의 구조](figures/fig2_conditions.png){width=16}` 를 넣는다.\n"
                "두 조건 모델이 어느 단계에서 같은 답을 냈는지 공통 성분 자료를 근거로 쓴다.\n"
                "ASKCOS 후보 중 검토가 필요한 조합이 있으면 그 이유를 쓴다.\n"
                "Parrot 이 온도를 예측하지 않는다는 점과 두 모델의 점수가 수율이 아니라는 점을 쓴다."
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
                "`표 4. 단계별 수율 모델 출력` 캡션과 함께 주어진 수율 표를 **그대로** 옮긴다.\n"
                "두 모델이 모든 단계에서 수율로 쓸 수 없다고 판정된 이유를 각각 한 문단으로 쓴다.\n"
                "DRFP 진단값(학습 반응과의 최근접 유사도, 나무 간 표준편차)이 그 판정을 어떻게 뒷받침하는지 쓴다.\n"
                "전체 수율을 계산하지 않았고 수율로 경로 순위를 매기지 않았다는 점을 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                block("수율 표 (그대로 옮길 것)", tables["yields"]),
                json_block("적용 판정 사유", yields["reasons"]),
                json_block("DRFP 진단값", drfp_diagnostics),
                json_block("순위 산정 허용 여부", {"ranking_permitted": yields["ranking_permitted"]}),
            ],
        },
        {
            "key": "s6",
            "brief": (
                "`## 6. 합성 실험에 대한 결론` 절을 쓴다.\n"
                "`표 5. 단계별 권장 조건과 수율 보고 가능 여부` 캡션의 표를 만든다.\n"
                "열은 단계, 반응 유형, 권장 조건(ASKCOS 1순위), 온도(°C), 수율 보고 가능 여부로 한다.\n"
                "값은 근거 자료에서 가져오고 없는 값은 비워 두지 않고 '예측하지 못함'으로 쓴다.\n"
                "그 뒤 이 경로를 실제로 시도한다면 무엇이 정해졌고 무엇이 정해지지 않았는지를 두 문단으로 쓴다.\n"
                "이때 표에 이미 있는 단계별 조건과 온도를 문장으로 다시 나열하지 않는다.\n"
                "표가 말하지 않는 판단만 쓴다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [
                block("경로 표", tables["route_steps"]),
                block("조건 표", tables["conditions_top3"]),
                block("수율 표", tables["yields"]),
            ],
        },
        {
            "key": "s7",
            "brief": (
                "`## 7. 모델의 성능과 한계` 절을 쓴다.\n"
                "`표 6. 모델 검증 결과` 캡션과 함께 주어진 검증 표를 **그대로** 옮긴다.\n"
                "이어서 `![그림 3. Yield-BERT의 학습 범위 안 대조군](figures/fig3_yieldbert.png){width=14}` 를 넣는다.\n"
                "Yield-BERT 가 학습 범위 안에서는 정확하고 이 경로에서는 쓸 수 없다는 대비를 수치로 쓴다.\n"
                "DRFP 회귀가 평균 예측 기준보다 얼마나 나은지 쓴다.\n"
                "실행 과정에서 실제로 막혔던 일들을 한 문단으로 쓴다."
            ),
            "evidence": [
                block("검증 표 (그대로 옮길 것)", tables["model_checks"]),
                json_block("Yield-BERT 대조군", yields["checks"]["yieldbert"]),
                json_block("DRFP 회귀 성능", yields["checks"]["drfp_random_forest"]),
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
                    "yield_models": "두 수율 모델 모두 네 단계 전부에서 수율로 쓸 수 없다고 판정됐다.",
                }),
            ],
        },
        {
            "key": "s8",
            "brief": (
                "`## 8. 사용한 모델과 설정` 절을 쓴다.\n"
                "`표 7. 사용한 모델` 캡션의 표를 만든다. 열은 역할, 모델, 버전 또는 커밋, 설정, 실행 여부로 한다.\n"
                "여섯 모델을 모두 넣는다. 실행하지 않은 모델이 있으면 '실행하지 않음'과 이유를 쓴다.\n"
                "그 뒤 재현에 필요한 사항을 두 문단 이내로 쓴다. API 키 값은 절대 쓰지 않는다.\n"
                "그림은 넣지 않는다."
            ),
            "evidence": [json_block("모델 설정", summary["models"])],
        },
    ]
    return sections


# --- model call -------------------------------------------------------------
def call_model(endpoint: str, api_key: str, model: str, system: str, user: str,
               temperature: float, max_tokens: int, timeout: float) -> tuple[str, dict]:
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    req = request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"], body.get("usage", {})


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
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--api-key-env", default="BAZE_API_KEY")
    args = parser.parse_args()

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
    # Columns dropped from the printed tables only; tables/*.csv keeps every column.
    drop_columns = {
        "route_steps": ("id", "aizynth_template_label"),
        "yields": ("id",),
    }
    tables = {
        p.stem: csv_to_markdown(p, drop_columns.get(p.stem, ()))
        for p in (root / "tables").glob("*.csv")
    }

    system = Path(args.prompt).read_text(encoding="utf-8")
    sections = build_sections(root, summary, synthex, tables, step_notes, drfp)

    name_ko = summary["target"]["name_ko"]
    pieces = [f"# {name_ko} 합성 보고서", ""]
    log = {
        "model": args.model,
        "endpoint": args.endpoint,
        "temperature": args.temperature,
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
            text, usage = call_model(args.endpoint, api_key, args.model, system, user,
                                     args.temperature, args.max_tokens, args.timeout)
        except (error.URLError, error.HTTPError, OSError, KeyError, ValueError) as exc:
            raise SystemExit(f"section {section['key']} failed: {type(exc).__name__}: {exc}")
        elapsed = round(time.time() - started, 2)
        text = clean(text)
        pieces += [text, ""]
        log["sections"].append({
            "key": section["key"],
            "brief_sha256": hashlib.sha256(section["brief"].encode("utf-8")).hexdigest(),
            "evidence_sha256": hashlib.sha256(
                "\n".join(section["evidence"]).encode("utf-8")).hexdigest(),
            "characters": len(text),
            "usage": usage,
            "elapsed_seconds": elapsed,
        })
        print(f"{section['key']}: {len(text)} 자 / {elapsed} 초", file=sys.stderr, flush=True)

    report = out_dir / "report.md"
    report.write_text("\n".join(pieces).rstrip() + "\n", encoding="utf-8")
    (out_dir / "generation_log.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {report}", file=sys.stderr)


if __name__ == "__main__":
    main()
