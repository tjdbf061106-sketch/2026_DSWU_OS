#!/usr/bin/env python
"""AiZynthFinder 로 역합성 경로를 탐색하고 원본 출력을 보존한다.

두 번 탐색한다.
  1) 기본 설정 실행(plain)  : USPTO 정책 + ZINC 재고, 라이브러리 기본 한도. 비교 기준으로 남긴다.
  2) 채택 실행(adopted)     : 보고서에 쓸 경로. 설정을 바꾸었으면 그 내용이 그대로 기록된다.

두 실행의 설정이 같으면 그 사실도 기록된다(설정을 바꾸지 않았다는 근거가 된다).

출력 (results/<이름>/)
  input.json
  raw/aizynth_plain_summary.json   기본 설정 실행의 통계
  raw/aizynth_summary.json         채택 실행의 통계와 설정
  raw/aizynth_route.json           채택한 경로 트리(원본)
  raw/route_reactions.json         채택 경로의 단계별 정방향 반응 SMILES
  raw/aizynth_catalog_stock.json   재고를 보충했을 때의 출처 기록(보충이 없으면 빈 목록)

반응 유형(supported_reaction_class)은 이 스크립트가 정하지 않는다. AiZynthFinder 의 템플릿
분류 라벨은 실제 반응과 다를 수 있으므로(예: 에폭사이드 개환이 Reductive amination 으로
분류됨) null 로 두고, 구조 변화를 코드로 확인하는 별도 검토 단계에서 채운다.

사용:
  python run_aizynth.py --name ibuprofen --smiles "CC(C)Cc1ccc(cc1)C(C)C(=O)O" --out results/ibuprofen
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from aizynthfinder.aizynthfinder import AiZynthFinder

try:
    from importlib.metadata import version as _pkg_version
except ImportError:  # pragma: no cover
    from importlib_metadata import version as _pkg_version


def set_seeds(seed: int) -> None:
    """MCTS 탐색의 난수를 고정한다. AiZynthFinder 설정에는 시드 항목이 없다."""
    random.seed(seed)
    np.random.seed(seed)


def reaction_id(forward_smiles: str) -> str:
    return "rxn-" + hashlib.sha1(forward_smiles.encode("utf-8")).hexdigest()[:8]


def collect_leaves(node: dict, acc: list) -> list:
    children = node.get("children") or []
    if not children and node.get("type") == "mol":
        acc.append((node.get("smiles"), bool(node.get("in_stock"))))
    for child in children:
        collect_leaves(child, acc)
    return acc


def is_solved(route: dict) -> bool:
    leaves = collect_leaves(route, [])
    return bool(leaves) and all(in_stock for _, in_stock in leaves)


def walk_steps(node: dict, depth: int, out: list) -> list:
    """반응 노드를 역합성 깊이(목표 분자 = 1)와 함께 모은다."""
    for child in node.get("children") or []:
        if child.get("type") == "reaction":
            reactants = [m.get("smiles") for m in (child.get("children") or [])]
            out.append({
                "retrosynthetic_depth": depth,
                "product": node.get("smiles"),
                "reactants": reactants,
                "metadata": child.get("metadata", {}),
            })
            for sub in child.get("children") or []:
                walk_steps(sub, depth + 1, out)
        else:
            walk_steps(child, depth, out)
    return out


def count_steps(route: dict) -> int:
    return len(walk_steps(route, 1, []))


def search_limits(finder: AiZynthFinder, seed: int) -> dict:
    s = finder.config.search
    return {
        "iterations": s.iteration_limit,
        "seconds": s.time_limit,
        "max_transforms": s.max_transforms,
        "algorithm": s.algorithm,
        "exclude_target_from_stock": s.exclude_target_from_stock,
        "seed": seed,
    }


def run_search(finder: AiZynthFinder, smiles: str, seed: int) -> dict:
    set_seeds(seed)
    finder.target_smiles = smiles
    target_in_stock = finder.target_mol in finder.stock
    finder.tree_search()
    finder.build_routes()
    return {
        "statistics": finder.extract_statistics(),
        "routes": finder.routes.dicts,
        "scores": [dict(finder.routes[i].get("all_score", {})) for i in range(len(finder.routes.dicts))],
        "target_in_stock": target_in_stock,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="영문 소문자 물질 이름 (폴더 이름이 된다)")
    ap.add_argument("--name-ko", default=None, help="한국어 이름")
    ap.add_argument("--smiles", required=True, help="목표 분자의 SMILES")
    ap.add_argument("--selection-rationale", default=None, help="선정 이유 메모")
    ap.add_argument("--config", required=True, help="AiZynthFinder config.yml 경로")
    ap.add_argument("--out", required=True, type=Path, help="results/<이름> 폴더")
    ap.add_argument("--policy", default="uspto")
    ap.add_argument("--stock", default="zinc")
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--iterations", type=int, default=None, help="채택 실행의 반복 한도(미지정이면 기본값)")
    ap.add_argument("--time-limit", type=int, default=None, help="채택 실행의 시간 한도(초)")
    args = ap.parse_args()

    from rdkit import Chem
    if Chem.MolFromSmiles(args.smiles) is None:
        sys.exit(f"RDKit 이 SMILES 를 읽지 못했다: {args.smiles}")

    out = args.out
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    af_version = _pkg_version("aizynthfinder")
    print(f"AiZynthFinder {af_version} 설정 로드 중...")
    finder = AiZynthFinder(configfile=args.config)
    finder.expansion_policy.select(args.policy)
    finder.stock.select(args.stock)

    # ---------------- 1) 기본 설정 실행 ----------------
    plain_limits = search_limits(finder, args.seed)
    print(f"[plain] 기본 설정 탐색: iterations={plain_limits['iterations']}, time_limit={plain_limits['seconds']}s")
    plain = run_search(finder, args.smiles, args.seed)
    plain_solved_multistep = [i for i, r in enumerate(plain["routes"]) if is_solved(r) and count_steps(r) > 1]
    plain_stats = plain["statistics"]
    (raw / "aizynth_plain_summary.json").write_text(json.dumps({
        "run": "plain",
        "description": "라이브러리 기본 한도로 실행한 비교 기준",
        "aizynthfinder_version": af_version,
        "target_smiles": args.smiles,
        "target_in_original_stock": plain["target_in_stock"],
        "selected_expansion_policy": args.policy,
        "selected_stock": args.stock,
        "limits": {
            "iteration_limit": plain_limits["iterations"],
            "time_limit_seconds": plain_limits["seconds"],
            "max_transforms": plain_limits["max_transforms"],
            "seed": args.seed,
        },
        "statistics": plain_stats,
        "multistep_solved_route_indices": plain_solved_multistep,
    }, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    print(f"[plain] 최상위 경로 {plain_stats['number_of_steps']}단계, "
          f"다단계 solved 경로 {len(plain_solved_multistep)}개")

    # ---------------- 2) 채택 실행 ----------------
    changed = {}
    if args.iterations is not None:
        finder.config.search.iteration_limit = args.iterations
        changed["iteration_limit"] = args.iterations
    if args.time_limit is not None:
        finder.config.search.time_limit = args.time_limit
        changed["time_limit"] = args.time_limit

    if changed:
        print(f"[adopted] 설정 변경: {changed}")
        adopted = run_search(finder, args.smiles, args.seed)
    else:
        print("[adopted] 기본 설정과 동일 — plain 실행 결과를 그대로 채택한다")
        adopted = plain

    adopted_limits = search_limits(finder, args.seed)
    routes = adopted["routes"]

    # 채택 기준: solved 경로 중 단계 수가 가장 많은 것. 동률이면 점수가 높은 것.
    candidates = [
        (count_steps(r), adopted["scores"][i].get("state score", 0.0), i)
        for i, r in enumerate(routes) if is_solved(r)
    ]
    if not candidates:
        sys.exit("solved 경로가 없다. 탐색 설정을 바꾸거나 다른 물질을 선택해야 한다.")
    candidates.sort(key=lambda t: (-t[0], -t[1]))
    best_steps, best_score, best_idx = candidates[0]
    route = routes[best_idx]
    print(f"[adopted] 채택 경로: index={best_idx}, 단계={best_steps}, state score={best_score:.4f}")

    (raw / "aizynth_route.json").write_text(
        json.dumps(route, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")

    solved_multistep = [i for i, r in enumerate(routes) if is_solved(r) and count_steps(r) > 1]
    (raw / "aizynth_summary.json").write_text(json.dumps({
        "run": "adopted",
        "aizynthfinder_version": af_version,
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "target_smiles": args.smiles,
        "target_in_original_stock": adopted["target_in_stock"],
        "policy": args.policy,
        "selected_stock_sources": [args.stock],
        "settings_changed_from_default": changed,
        "search_limits": {
            "iterations": adopted_limits["iterations"],
            "seconds": adopted_limits["seconds"],
            "max_transforms": adopted_limits["max_transforms"],
            "seed": args.seed,
        },
        "statistics": adopted["statistics"],
        "route_count": len(routes),
        "stock_solved_multistep_route_count": len(solved_multistep),
        "catalog_entry_count": 0,
        "adopted_route": {
            "index": best_idx,
            "steps": best_steps,
            "state_score": round(best_score, 6),
            "selection_rule": "solved 경로 중 단계 수 최대, 동률이면 state score 최대",
        },
    }, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")

    # ---------------- 단계별 정방향 반응 ----------------
    steps = walk_steps(route, 1, [])
    steps.sort(key=lambda s: -s["retrosynthetic_depth"])  # 깊은 쪽이 먼저 일어난다
    records = []
    for i, st in enumerate(steps, 1):
        forward = ".".join(st["reactants"]) + ">>" + st["product"]
        meta = st["metadata"]
        records.append({
            "forward_step": i,
            "unique_reaction_id": reaction_id(forward),
            "retrosynthetic_depth": st["retrosynthetic_depth"],
            "forward_reaction_smiles": forward,
            "reactants": st["reactants"],
            "product": st["product"],
            "policy_name": meta.get("policy_name"),
            "policy_probability": meta.get("policy_probability"),
            "template_label": meta.get("classification"),
            "template_code": meta.get("template_code"),
            "supported_reaction_class": None,  # 별도 검토 단계에서 코드로 확인해 채운다
        })
    (raw / "route_reactions.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")

    # 재고 보충을 하지 않았음을 명시적으로 기록한다
    (raw / "aizynth_catalog_stock.json").write_text(json.dumps({
        "description": "탐색에 쓴 재고를 보충했을 때의 출처 기록. 보충하지 않았으면 entries 는 빈 목록이다.",
        "supplemented": False,
        "entries": [],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    (out / "input.json").write_text(json.dumps({
        "name": args.name,
        "name_ko": args.name_ko,
        "smiles": args.smiles,
        "selection_rationale": args.selection_rationale,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\n저장 완료: {out}")
    for i, r in enumerate(records, 1):
        print(f"  [{i}] {r['forward_reaction_smiles']}")
        print(f"      템플릿 라벨={r['template_label']!r}  정책확률={r['policy_probability']}")


if __name__ == "__main__":
    main()
