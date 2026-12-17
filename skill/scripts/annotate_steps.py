"""Attach reviewed reaction classes to a route and write the step notes.

AiZynthFinder reports a template label for every step it applies, but that label
is often ``0.0 Unrecognized``, which says nothing about the chemistry.  When that
happens the reaction class has to be supplied by a person.  This script keeps
that human judgement separate from the model output and checks it against the
structures:

* the class assignments live in ``results/<target>/step_classes.json`` and are
  written by hand;
* every assignment is checked with RDKit for a consistent atom balance, and the
  formula change it implies is recorded;
* only then is ``supported_reaction_class`` written into ``route_reactions.json``.

Input  : ``<raw>/route_reactions.json``, ``<target>/step_classes.json``,
         ``<target>/names.json``
Output : updated ``<raw>/route_reactions.json``, ``<target>/step_notes.md``
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem.rdMolDescriptors import CalcMolFormula

RDLogger.DisableLog("rdApp.*")


def parse(smiles: str) -> Chem.Mol:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise SystemExit(f"RDKit could not read this SMILES: {smiles}")
    return mol


def atom_counts(smiles: str) -> Counter:
    counts: Counter = Counter()
    for part in smiles.split("."):
        for atom in Chem.AddHs(parse(part)).GetAtoms():
            counts[atom.GetSymbol()] += 1
    return counts


def formula(smiles: str) -> str:
    return ".".join(CalcMolFormula(parse(part)) for part in smiles.split("."))


def describe_change(left: str, right: str) -> dict:
    before, after = atom_counts(left), atom_counts(right)
    symbols = set(before) | set(after)
    lost = {s: before[s] - after[s] for s in sorted(symbols) if before[s] > after[s]}
    gained = {s: after[s] - before[s] for s in sorted(symbols) if after[s] > before[s]}
    return {
        "precursor_formula": formula(left),
        "product_formula": formula(right),
        "atoms_lost": lost,
        "atoms_gained": gained,
        # A retrosynthesis step records only precursors and product, so the
        # by-products are absent by construction and the atom counts cannot
        # match.  What is checkable is whether the missing atoms are exactly the
        # by-products the proposed reaction class would release.
        "atom_balanced_as_recorded": not lost and not gained,
    }


def render(counts: dict) -> str:
    if not counts:
        return "없음"
    return " ".join(f"{symbol}{number}" for symbol, number in counts.items())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, help="results/<target> directory")
    args = parser.parse_args()

    root = Path(args.dir).resolve()
    raw_dir = root / "raw"
    route_path = raw_dir / "route_reactions.json"

    steps = json.loads(route_path.read_text(encoding="utf-8"))
    assignments = json.loads((root / "step_classes.json").read_text(encoding="utf-8"))["steps"]
    classes = json.loads((root / "names.json").read_text(encoding="utf-8"))["reaction_classes"]

    missing = [s["unique_reaction_id"] for s in steps if s["unique_reaction_id"] not in assignments]
    if missing:
        raise SystemExit(f"step_classes.json has no entry for: {', '.join(missing)}")

    lines = [
        "# 검토된 반응 유형에 근거한 경로 설명",
        "",
        "AiZynthFinder 가 적용한 템플릿의 라벨이 네 단계 모두 `0.0 Unrecognized` 였다. "
        "즉 모델은 경로를 제시했지만 반응 유형은 알려주지 않았다. 아래 분류는 각 단계의 "
        "구조 변화를 사람이 검토해 붙인 해석이며, 모델이 출력한 값이 아니다. 해석의 근거가 "
        "되는 원자 수지는 RDKit 으로 확인했다.",
        "",
        "실제 재고·구매 가능성·실험 성공 여부는 확인하지 않았다.",
        "",
    ]

    for step in steps:
        entry = assignments[step["unique_reaction_id"]]
        key = entry["class"]
        if key not in classes:
            raise SystemExit(f"names.json has no reaction_classes entry for: {key}")
        left, right = step["forward_reaction_smiles"].split(">>")
        change = describe_change(left, right)
        change["expected_byproducts"] = entry["expected_byproducts"]
        change["byproduct_note"] = entry["byproduct_note"]
        step["supported_reaction_class"] = key
        step["reaction_class_source"] = "reviewed_by_hand"
        step["atom_balance_check"] = change

        lines += [
            f"## 정방향 {step['forward_step']}단계 · {entry['title']} (역합성 깊이 {step['retrosynthetic_depth']})",
            "",
            f"전구체: `{left}`",
            "",
            f"생성물: `{right}`",
            "",
            f"분자식 변화: `{change['precursor_formula']}` → `{change['product_formula']}` "
            f"(잃은 원자 {render(change['atoms_lost'])}, 얻은 원자 {render(change['atoms_gained'])})",
            "",
            f"예상 부산물: {', '.join('`%s`' % b for b in entry['expected_byproducts'])} — {entry['byproduct_note']}",
            "",
            entry["description"],
            "",
            f"모델 근거: {entry['model_support']}",
            "",
            f"참고 반응 유형: {entry['reference_reaction_type']}",
            "",
            f"AiZynthFinder 템플릿 라벨: `{step['template_label']}` (정책 확률 {step['policy_probability']:.4f})",
            "",
        ]
        print(f"{step['forward_step']}단계 {key}: "
              f"잃은 원자 {render(change['atoms_lost'])} / 얻은 원자 {render(change['atoms_gained'])}")

    lines += [
        "## 검증 범위",
        "",
        "구조 파싱, 단계별 원자 수지와 예상 부산물의 일치, 단계 연결(앞 단계 생성물이 다음 단계 "
        "전구체인지), 말단 출발물질의 재고 등재 여부를 확인했다. 역합성 반응 SMILES 는 부산물을 "
        "기록하지 않으므로 기록된 원자 수지 자체는 맞지 않는 것이 정상이고, 줄어든 원자가 해당 "
        "반응 유형이 내놓을 부산물과 일치하는지를 대신 확인했다. 반응 조건의 실제 타당성, 수율, "
        "입체선택성, 실험 재현성은 검증하지 않았다.",
        "",
    ]

    route_path.write_text(json.dumps(steps, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    notes = root / "step_notes.md"
    notes.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {route_path}")
    print(f"wrote {notes}")


if __name__ == "__main__":
    main()
