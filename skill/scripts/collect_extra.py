"""추가 분석 결과를 보고서에 넣을 표로 정리한다.

run_mopac.py, run_sterics.py, run_episuite.py 가 남긴 원본 JSON 을 읽어 네 개의
CSV 를 만든다. 보고서를 쓰는 모델에게는 이 CSV 만 건네고 원본 JSON 은 건네지
않는다. 표에 적힌 값만 근거로 쓰게 하기 위해서다.

collect_results.py 는 손대지 않았다. 그쪽은 본문 여덟 절에 쓰는 표를 만들고,
이 파일은 추가 분석 절에 쓰는 표만 만든다.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


def write_csv(path: Path, header, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"  {path}  ({len(rows)}행)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", required=True, type=Path)
    args = parser.parse_args()

    results_dir: Path = args.results_dir
    raw = results_dir / "raw"
    tables = results_dir / "tables"

    mopac = json.loads((raw / "mopac_results.json").read_text(encoding="utf-8"))
    sterics = json.loads((raw / "sterics_results.json").read_text(encoding="utf-8"))
    episuite = json.loads((raw / "episuite_results.json").read_text(encoding="utf-8"))
    steps = json.loads((raw / "route_reactions.json").read_text(encoding="utf-8"))

    # 반응 유형 한국어 이름은 collect_results.py 가 만든 표에 이미 들어 있다.
    class_ko = {}
    route_table = tables / "route_steps.csv"
    if route_table.exists():
        with route_table.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                class_ko[int(row["forward_step"])] = row.get("reaction_class_ko", "")

    print("추가 분석 표를 만든다.")

    # 1. 단계별 반응 엔탈피.
    rows = []
    for step in mopac["steps"]:
        if not step["balanced"]:
            continue
        rows.append(
            [
                step["forward_step"],
                class_ko.get(step["forward_step"], ""),
                f"{step['reaction_enthalpy_kcal_per_mol']:.2f}",
                f"{step['anchored_reaction_enthalpy_kcal_per_mol']:.2f}",
                f"{step['anchored_reaction_enthalpy_kj_per_mol']:.1f}",
                step["thermal_character"],
                "; ".join(step.get("anchored_species", [])) or "없음",
            ]
        )
    write_csv(
        tables / "thermo_steps.csv",
        [
            "forward_step",
            "reaction_class_ko",
            "enthalpy_pm7_only_kcal",
            "enthalpy_anchored_kcal",
            "enthalpy_anchored_kj",
            "thermal_character",
            "anchored_species",
        ],
        rows,
    )

    # 2. PM7 을 실험값과 맞춰 본 결과.
    rows = []
    for species in sorted(
        (s for s in mopac["species"] if s["experimental_heat_kcal_per_mol"] is not None),
        key=lambda s: -abs(s["error_kcal_per_mol"]),
    ):
        rows.append(
            [
                species["name"],
                species["formula"],
                f"{species['heat_of_formation_kcal_per_mol']:.2f}",
                f"{species['experimental_heat_kcal_per_mol']:.2f}",
                # 반올림해서 0 이 되는 값에 음수 부호가 붙으면 표에서 -0.00 으로 보인다.
                f"{species['error_kcal_per_mol'] + 0.0:+.2f}".replace("-0.00", "0.00"),
                species["experimental_reference"],
            ]
        )
    write_csv(
        tables / "pm7_validation.csv",
        [
            "name",
            "formula",
            "pm7_heat_kcal",
            "experimental_heat_kcal",
            "error_kcal",
            "experimental_reference",
        ],
        rows,
    )

    # 3. 반응 자리의 입체 지표.
    rows = []
    for site in sterics["sites"]:
        rows.append(
            [
                site["forward_step"],
                site["role"],
                site["species_name"],
                f"{site['buried_volume_percent']:.2f}",
                f"{site['atom_sasa_square_angstrom']:.2f}"
                if site["atom_sasa_square_angstrom"] is not None
                else "",
                site["heavy_atoms_within_4_angstrom"],
                site["non_bonded_heavy_atoms_within_4_angstrom"],
            ]
        )
    write_csv(
        tables / "sterics.csv",
        [
            "forward_step",
            "role",
            "species_name",
            "buried_volume_percent",
            "atom_sasa_A2",
            "heavy_atoms_within_4A",
            "non_bonded_heavy_atoms_within_4A",
        ],
        rows,
    )

    # 4. 각 단계 온도에서의 물질 상태. 용매와 시약을 먼저 보이고 경로 물질을 뒤에 둔다.
    rows = []
    for view in episuite["steps"]:
        ordered = sorted(
            view["species"],
            key=lambda r: (0 if "용매·시약" in r["roles"] else 1, r["name"]),
        )
        for record in ordered:
            rows.append(
                [
                    view["forward_step"],
                    f"{view['askcos_top_temperature_celsius']:.2f}"
                    if view["askcos_top_temperature_celsius"] is not None
                    else "",
                    record["name"],
                    " + ".join(record["proposed_by"]),
                    "용매·시약" if "용매·시약" in record["roles"] else "경로 물질",
                    f"{record['melting_point_celsius']:.2f}"
                    if record["melting_point_celsius"] is not None
                    else "",
                    f"{record['boiling_point_celsius']:.2f}"
                    if record["boiling_point_celsius"] is not None
                    else "",
                    record["state_at_step_temperature"] or "",
                    f"{record['degrees_below_boiling']:.2f}"
                    if record["degrees_below_boiling"] is not None
                    else "",
                ]
            )
    write_csv(
        tables / "phase_check.csv",
        [
            "forward_step",
            "step_temperature_C",
            "name",
            "proposed_by",
            "kind",
            "melting_point_C",
            "boiling_point_C",
            "state_at_step_temperature",
            "degrees_below_boiling",
        ],
        rows,
    )

    # 보고서를 쓰는 모델이 한 번에 볼 수 있도록 짧은 요약도 남긴다.
    validation = mopac["validation_against_experiment"]
    electrophiles = [s for s in sterics["sites"] if s["role"] == "친전자체"]
    boiling = [c for c in episuite["concerns"] if c["kind"] == "끓음"]
    digest = {
        "mopac": {
            "program": f"{mopac['program']} {mopac['program_version']}",
            "method": mopac["method"],
            "species_computed": len(mopac["species"]),
            "species_compared_with_experiment": validation["species_compared"],
            "mean_absolute_error_kcal": validation["mean_absolute_error_kcal_per_mol"],
            "mean_absolute_error_excluding_dihydrogen_kcal": validation[
                "mean_absolute_error_excluding_dihydrogen_kcal_per_mol"
            ],
            "largest_error": validation["largest_absolute_error"],
            "steps_changing_sign_after_anchoring": [
                s["forward_step"]
                for s in mopac["steps"]
                if s["balanced"]
                and (s["reaction_enthalpy_kcal_per_mol"] < 0)
                != (s["anchored_reaction_enthalpy_kcal_per_mol"] < 0)
            ],
        },
        "sterics": {
            "sites_measured": len(sterics["sites"]),
            "most_hindered_electrophile_step": sterics["comparison"][
                "most_hindered_electrophile_step"
            ],
            "most_hindered_buried_volume_percent": sterics["comparison"][
                "most_hindered_buried_volume_percent"
            ],
            "least_hindered_electrophile_step": sterics["comparison"][
                "least_hindered_electrophile_step"
            ],
            "least_hindered_buried_volume_percent": sterics["comparison"][
                "least_hindered_buried_volume_percent"
            ],
            "nucleophile_buried_volume_percent": next(
                (s["buried_volume_percent"] for s in sterics["sites"] if s["role"] == "친핵체"),
                None,
            ),
            "nucleophile_sasa_A2": next(
                (
                    s["atom_sasa_square_angstrom"]
                    for s in sterics["sites"]
                    if s["role"] == "친핵체"
                ),
                None,
            ),
            "electrophile_steps_in_order": [
                {"forward_step": s["forward_step"], "percent": s["buried_volume_percent"]}
                for s in sorted(electrophiles, key=lambda s: s["forward_step"])
            ],
        },
        "episuite": {
            "source": episuite["source"],
            "model_version_reported": episuite["model_version_reported"],
            "species_queried": len(episuite["species"]),
            "species_without_estimate": [
                s["name"]
                for s in episuite["species"]
                if s["melting_point_celsius"] is None and s["boiling_point_celsius"] is None
            ],
            "boiling_conflicts": boiling,
            "concern_counts": {
                kind: len([c for c in episuite["concerns"] if c["kind"] == kind])
                for kind in sorted({c["kind"] for c in episuite["concerns"]})
            },
        },
    }
    harness_path = raw / "harness_comparison.json"
    if harness_path.exists():
        harness = json.loads(harness_path.read_text(encoding="utf-8"))
        digest["harness"] = {
            "question": harness["question"],
            "model": harness["model"],
            "sides": [
                {
                    "label": side["label"],
                    "headings": side["heading_count"],
                    "numbers": side["number_count"],
                    "table_rows": side["table_rows"],
                    "figures": len(side["figures"]),
                }
                for side in harness["harnesses"]
            ],
            "headings_identical": harness["headings"]["identical"],
            "figures_identical": harness["figures"]["identical"],
            "table_captions_identical": harness["table_captions"]["identical"],
            "number_agreement_ratio": harness["numbers"]["agreement_ratio"],
            "numbers_in_both": harness["numbers"]["in_both"],
        }

    digest_path = results_dir / "extra_summary.json"
    digest_path.write_text(
        json.dumps(digest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  {digest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
