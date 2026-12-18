"""경로의 각 단계를 MOPAC 반경험적 양자화학 계산으로 분석한다.

하는 일은 두 가지다.

1. 경로에 나오는 모든 화학종(반응물, 생성물, 부산물, 그리고 반응식을 맞추는 데
   필요한 보조 시약)에 대해 PM7 로 구조를 최적화하고 생성 엔탈피, HOMO, LUMO,
   쌍극자 모멘트를 얻는다.
2. 그 생성 엔탈피로 각 단계의 반응 엔탈피를 계산한다.

`route_reactions.json` 의 역합성 반응식은 부산물을 적지 않으므로 그대로는 원자
수지가 맞지 않는다. 그래서 `annotate_steps.py` 가 기록해 둔 예상 부산물을 오른쪽에
놓고, 왼쪽에 물과 수소를 몇 개 더하면 원자 수지가 맞는지 정수로 탐색한다. 수지가
맞은 단계만 반응 엔탈피를 계산하고, 맞지 않으면 그 사실을 적고 계산하지 않는다.
반응 엔탈피를 계산하려면 양변의 원자 수가 같아야 하기 때문이다.

한계
----
PM7 생성 엔탈피는 기체 상태 298 K 기준이다. 실제 반응은 용액에서 일어나고 용매화
에너지가 빠져 있으므로, 여기서 얻은 반응 엔탈피는 "이 단계가 발열인지 흡열인지"를
가늠하는 용도이고 실험값과 직접 비교할 수는 없다. 또한 엔탈피만 보고 자유 에너지를
보지 않으므로 반응이 진행되는지 여부를 판정하지 않는다. 각 분자는 형태 탐색에서
가장 낮은 하나만 쓰므로 형태 평균이 아니다.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, Descriptors

RDLogger.DisableLog("rdApp.*")

# 반응식을 맞추는 데 쓸 수 있는 보조 시약. 합성에서 실제로 쓰이는 것만 둔다.
AUXILIARIES = {
    "O": "물",
    "[H][H]": "수소",
}
MAX_AUX = 4

HARTREE = None  # 쓰지 않음. MOPAC 는 kcal/mol 로 보고한다.
KCAL_PER_KJ = 4.184


def formula_counts(smiles: str) -> Counter:
    """SMILES 하나의 원자 개수를 센다. 수소를 명시적으로 붙여서 센다."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"SMILES 를 읽지 못했다: {smiles}")
    mol = Chem.AddHs(mol)
    counts: Counter = Counter()
    for atom in mol.GetAtoms():
        counts[atom.GetSymbol()] += 1
    return counts


def counts_to_formula(counts: Counter) -> str:
    """원자 개수를 Hill 표기 문자열로 만든다."""
    parts = []
    for symbol in ["C", "H"]:
        if counts.get(symbol):
            parts.append(symbol + (str(counts[symbol]) if counts[symbol] > 1 else ""))
    for symbol in sorted(s for s in counts if s not in ("C", "H")):
        if counts[symbol]:
            parts.append(symbol + (str(counts[symbol]) if counts[symbol] > 1 else ""))
    return "".join(parts)


def balance_step(reactants, product, byproducts):
    """왼쪽에 보조 시약을 더해 원자 수지가 맞는 조합을 찾는다.

    반환값은 (보조 시약 개수 딕셔너리, 설명) 이고, 맞는 조합이 없으면 (None, 설명).
    보조 시약 개수의 합이 가장 작은 조합을 고른다.
    """
    left_base: Counter = Counter()
    for smiles in reactants:
        left_base += formula_counts(smiles)
    right: Counter = Counter()
    right += formula_counts(product)
    for smiles in byproducts:
        right += formula_counts(smiles)

    aux_counts = {name: formula_counts(name) for name in AUXILIARIES}
    best = None
    names = sorted(AUXILIARIES)
    for n0 in range(MAX_AUX + 1):
        for n1 in range(MAX_AUX + 1):
            trial = dict(zip(names, (n0, n1)))
            left = Counter(left_base)
            for name, n in trial.items():
                for _ in range(n):
                    left += aux_counts[name]
            if left == right:
                total = n0 + n1
                if best is None or total < best[0]:
                    best = (total, trial)
    if best is None:
        return None, (
            f"왼쪽 {counts_to_formula(left_base)} 와 오른쪽 {counts_to_formula(right)} 의 "
            f"차이를 물과 수소 {MAX_AUX} 개 이하로 메울 수 없었다."
        )
    _, trial = best
    used = {name: n for name, n in trial.items() if n}
    if used:
        detail = ", ".join(f"{AUXILIARIES[name]} {n} 분자" for name, n in used.items())
        note = f"원자 수지를 맞추기 위해 왼쪽에 {detail} 을 더했다."
    else:
        note = "기록된 반응물과 부산물만으로 원자 수지가 맞았다."
    return used, note


def build_geometry(smiles: str, n_confs: int, seed: int):
    """RDKit 으로 3차원 구조를 만들고 MMFF 로 다듬은 뒤 가장 낮은 형태를 고른다."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"SMILES 를 읽지 못했다: {smiles}")
    mol = Chem.AddHs(mol)

    params = AllChem.ETKDGv3()
    params.randomSeed = seed
    params.useSmallRingTorsions = True
    cids = list(AllChem.EmbedMultipleConfs(mol, numConfs=n_confs, params=params))
    if not cids:
        # 원자가 둘뿐인 분자 등은 거리기하 없이도 좌표를 놓을 수 있다.
        AllChem.EmbedMolecule(mol, useRandomCoords=True, randomSeed=seed)
        cids = [0]

    mmff_used = False
    energies = {}
    if AllChem.MMFFHasAllMoleculeParams(mol):
        props = AllChem.MMFFGetMoleculeProperties(mol, mmffVariant="MMFF94s")
        for cid in cids:
            ff = AllChem.MMFFGetMoleculeForceField(mol, props, confId=cid)
            ff.Minimize(maxIts=2000)
            energies[cid] = ff.CalcEnergy()
        mmff_used = True
        best_cid = min(energies, key=energies.get)
    else:
        best_cid = cids[0]

    return mol, best_cid, mmff_used, len(cids)


def write_mopac_input(path: Path, mol, conf_id: int, keywords: str, title: str) -> None:
    conf = mol.GetConformer(conf_id)
    lines = [keywords, title, ""]
    for atom in mol.GetAtoms():
        pos = conf.GetAtomPosition(atom.GetIdx())
        # 좌표 뒤의 1 은 그 좌표를 최적화하라는 표시다.
        lines.append(
            f"{atom.GetSymbol():<2s} {pos.x:14.8f} 1 {pos.y:14.8f} 1 {pos.z:14.8f} 1"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="ascii", newline="\n")


HEAT_RE = re.compile(r"FINAL HEAT OF FORMATION\s*=\s*(-?\d+\.\d+)\s*KCAL/MOL")
HOMO_LUMO_RE = re.compile(r"HOMO LUMO ENERGIES \(EV\)\s*=\s*(-?\d+\.\d+)\s+(-?\d+\.\d+)")
GRAD_RE = re.compile(r"GRADIENT NORM\s*=\s*(\d+\.\d+)")
TIME_RE = re.compile(r"TOTAL JOB TIME:\s*(\d+\.\d+)")


def parse_dipole(text: str):
    """쌍극자 모멘트 표의 SUM 행에서 전체 크기를 읽는다."""
    match = re.search(r"DIPOLE\s+X\s+Y\s+Z\s+TOTAL(.*?)\n\s*\n", text, re.S)
    if not match:
        return None
    for line in match.group(1).splitlines():
        if line.strip().startswith("SUM"):
            fields = line.split()
            if len(fields) >= 5:
                return float(fields[-1])
    return None


COORD_BLOCK_RE = re.compile(
    r"CARTESIAN COORDINATES\s*\n\s*\n((?:\s+\d+\s+[A-Za-z]{1,2}\s+-?\d+\.\d+\s+-?\d+\.\d+\s+-?\d+\.\d+\s*\n)+)"
)


def write_optimized_sdf(text: str, mol, conf_id: int, sdf_path: Path, title: str) -> bool:
    """MOPAC 출력의 마지막 좌표 블록을 읽어 SDF 로 저장한다.

    MOPAC 은 입력에 적은 원자 순서를 그대로 유지하므로 좌표를 RDKit 분자의 같은
    번호에 그대로 넣을 수 있다. 원자 개수나 원소 기호가 어긋나면 저장하지 않는다.
    """
    blocks = COORD_BLOCK_RE.findall(text)
    if not blocks:
        return False
    rows = [line.split() for line in blocks[-1].strip().splitlines()]
    if len(rows) != mol.GetNumAtoms():
        return False

    writable = Chem.Mol(mol)
    conf = writable.GetConformer(conf_id)
    for index, row in enumerate(rows):
        symbol = row[1]
        if writable.GetAtomWithIdx(index).GetSymbol().upper() != symbol.upper():
            return False
        conf.SetAtomPosition(index, (float(row[2]), float(row[3]), float(row[4])))

    writable.SetProp("_Name", title)
    writer = Chem.SDWriter(str(sdf_path))
    writer.write(writable, confId=conf_id)
    writer.close()
    return True


def run_mopac(mopac: Path, mop_path: Path) -> str:
    result = subprocess.run(
        [str(mopac), mop_path.name],
        cwd=str(mop_path.parent),
        capture_output=True,
        text=True,
        timeout=3600,
    )
    out_path = mop_path.with_suffix(".out")
    if not out_path.exists():
        raise SystemExit(
            f"MOPAC 가 출력 파일을 만들지 않았다: {mop_path.name}\n"
            f"stdout: {result.stdout[-2000:]}\nstderr: {result.stderr[-2000:]}"
        )
    return out_path.read_text(encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", required=True, type=Path)
    parser.add_argument("--mopac", required=True, type=Path, help="mopac 실행 파일 경로")
    parser.add_argument(
        "--reference",
        required=True,
        type=Path,
        help="fetch_nist_heats.py 가 만든 실험 생성 엔탈피 파일",
    )
    parser.add_argument("--method", default="PM7")
    parser.add_argument("--confs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    results_dir: Path = args.results_dir
    raw_dir = results_dir / "raw"
    steps = json.loads((raw_dir / "route_reactions.json").read_text(encoding="utf-8"))
    names = json.loads((results_dir / "names.json").read_text(encoding="utf-8"))
    name_map = names.get("compounds", names) if isinstance(names, dict) else {}

    reference = json.loads(args.reference.read_text(encoding="utf-8"))
    experiment = {}
    for record in reference["species"]:
        if record.get("value_kcal_per_mol") is not None:
            canonical = Chem.MolToSmiles(Chem.MolFromSmiles(record["smiles"]))
            experiment[canonical] = record

    def label_of(smiles: str) -> str:
        """names.json 또는 기준값 파일에서 사람이 읽을 이름을 꺼낸다."""
        entry = name_map.get(smiles)
        if isinstance(entry, dict):
            return entry.get("ko") or entry.get("en") or smiles
        if isinstance(entry, str):
            return entry
        canonical = Chem.MolToSmiles(Chem.MolFromSmiles(smiles))
        if canonical in experiment:
            return experiment[canonical]["name_ko"]
        return AUXILIARIES.get(smiles, smiles)

    def experiment_for(smiles: str):
        canonical = Chem.MolToSmiles(Chem.MolFromSmiles(smiles))
        return experiment.get(canonical)

    work_dir = raw_dir / "mopac"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)

    # 1 단계: 각 단계의 반응식을 맞춘다.
    balanced = []
    species_needed = set()
    for step in steps:
        byproducts = step.get("atom_balance_check", {}).get("expected_byproducts", []) or []
        used, note = balance_step(step["reactants"], step["product"], byproducts)
        entry = {
            "forward_step": step["forward_step"],
            "unique_reaction_id": step["unique_reaction_id"],
            "supported_reaction_class": step.get("supported_reaction_class"),
            "reactants": list(step["reactants"]),
            "auxiliary_reagents": used or {},
            "product": step["product"],
            "byproducts": list(byproducts),
            "balanced": used is not None,
            "balance_note": note,
        }
        balanced.append(entry)
        if used is not None:
            species_needed.update(step["reactants"])
            species_needed.update(byproducts)
            species_needed.update(used)
            species_needed.add(step["product"])

    # 경로에 나오지 않더라도 실험값이 있는 화학종은 함께 계산한다. PM7 이 이 경로의
    # 작용기들을 얼마나 맞게 내는지 확인할 비교 대상이 필요하기 때문이다.
    route_species = set(species_needed)
    for record in reference["species"]:
        if record.get("value_kcal_per_mol") is not None:
            species_needed.add(record["smiles"])

    print(f"화학종 {len(species_needed)} 개를 {args.method} 로 계산한다.", flush=True)

    # 2 단계: 화학종별 양자화학 계산.
    species = {}
    for index, smiles in enumerate(sorted(species_needed), start=1):
        label = label_of(smiles)
        mol, cid, mmff_used, n_confs = build_geometry(smiles, args.confs, args.seed)
        tag = f"sp{index:02d}"
        mop_path = work_dir / f"{tag}.mop"
        keywords = f"{args.method} EF PRECISE GNORM=0.5 CHARGE=0 SINGLET"
        write_mopac_input(mop_path, mol, cid, keywords, tag)
        text = run_mopac(args.mopac, mop_path)
        sdf_path = work_dir / f"{tag}.sdf"
        sdf_written = write_optimized_sdf(text, mol, cid, sdf_path, label)

        heat = HEAT_RE.search(text)
        homo_lumo = HOMO_LUMO_RE.search(text)
        grad = GRAD_RE.search(text)
        job_time = TIME_RE.search(text)
        failed = "EXCESS NUMBER OF OPTIMIZATION CYCLES" in text or heat is None

        species[smiles] = {
            "tag": tag,
            "smiles": smiles,
            "name": label,
            "formula": counts_to_formula(formula_counts(smiles)),
            "molecular_weight": round(Descriptors.MolWt(Chem.MolFromSmiles(smiles)), 3),
            "heavy_atoms": Chem.MolFromSmiles(smiles).GetNumHeavyAtoms(),
            "atoms_with_hydrogen": mol.GetNumAtoms(),
            "conformers_tried": n_confs,
            "mmff_prescreen": mmff_used,
            "heat_of_formation_kcal_per_mol": float(heat.group(1)) if heat else None,
            "homo_ev": float(homo_lumo.group(1)) if homo_lumo else None,
            "lumo_ev": float(homo_lumo.group(2)) if homo_lumo else None,
            "homo_lumo_gap_ev": (
                round(float(homo_lumo.group(2)) - float(homo_lumo.group(1)), 4)
                if homo_lumo
                else None
            ),
            "dipole_debye": parse_dipole(text),
            "final_gradient_norm": float(grad.group(1)) if grad else None,
            "job_time_seconds": float(job_time.group(1)) if job_time else None,
            "geometry_converged": not failed,
            "output_file": f"raw/mopac/{tag}.out",
            "optimized_structure_file": f"raw/mopac/{tag}.sdf" if sdf_written else None,
            "in_route": smiles in route_species,
        }

        known = experiment_for(smiles)
        computed = species[smiles]["heat_of_formation_kcal_per_mol"]
        if known is not None and computed is not None:
            species[smiles]["experimental_heat_kcal_per_mol"] = known["value_kcal_per_mol"]
            species[smiles]["experimental_reference"] = known["reference"]
            species[smiles]["error_kcal_per_mol"] = round(
                computed - known["value_kcal_per_mol"], 3
            )
        else:
            species[smiles]["experimental_heat_kcal_per_mol"] = None
            species[smiles]["experimental_reference"] = None
            species[smiles]["error_kcal_per_mol"] = None
        status = "수렴" if not failed else "수렴 실패"
        print(
            f"  [{index}/{len(species_needed)}] {tag} {label} "
            f"ΔHf={species[smiles]['heat_of_formation_kcal_per_mol']} kcal/mol ({status})",
            flush=True,
        )

    not_converged = [s["name"] for s in species.values() if not s["geometry_converged"]]
    if not_converged:
        raise SystemExit(
            "다음 화학종의 구조 최적화가 수렴하지 않았다. 반응 엔탈피를 계산하지 "
            f"않는다: {', '.join(not_converged)}"
        )

    # 3 단계: PM7 이 실험값을 얼마나 맞게 내는지 확인한다.
    checked = [
        s for s in species.values() if s["experimental_heat_kcal_per_mol"] is not None
    ]
    errors = [s["error_kcal_per_mol"] for s in checked]
    worst = max(checked, key=lambda s: abs(s["error_kcal_per_mol"])) if checked else None
    validation = {
        "species_compared": len(checked),
        "mean_signed_error_kcal_per_mol": round(sum(errors) / len(errors), 3) if errors else None,
        "mean_absolute_error_kcal_per_mol": (
            round(sum(abs(e) for e in errors) / len(errors), 3) if errors else None
        ),
        "mean_absolute_error_excluding_dihydrogen_kcal_per_mol": (
            round(
                sum(
                    abs(s["error_kcal_per_mol"])
                    for s in checked
                    if s["smiles"] != "[H][H]"
                )
                / max(1, len([s for s in checked if s["smiles"] != "[H][H]"])),
                3,
            )
            if checked
            else None
        ),
        "largest_absolute_error": (
            {
                "name": worst["name"],
                "smiles": worst["smiles"],
                "error_kcal_per_mol": worst["error_kcal_per_mol"],
            }
            if worst
            else None
        ),
        "note": (
            "실험값은 NIST Chemistry WebBook 의 기체 상태 표준 생성 엔탈피이고 "
            "오차는 PM7 값에서 실험값을 뺀 것이다."
        ),
    }

    def heat(smiles: str, anchor: bool):
        """생성 엔탈피를 돌려준다. anchor 가 참이면 실험값이 있는 화학종은 실험값을 쓴다."""
        record = species[smiles]
        if anchor and record["experimental_heat_kcal_per_mol"] is not None:
            return record["experimental_heat_kcal_per_mol"], True
        return record["heat_of_formation_kcal_per_mol"], False

    # 4 단계: 반응 엔탈피. PM7 만 쓴 값과, 실험값이 있는 화학종을 실험값으로 바꾼 값을
    # 모두 낸다. 작은 분자에서 PM7 오차가 크기 때문에 둘을 함께 보아야 한다.
    for entry in balanced:
        if not entry["balanced"]:
            for key in (
                "reaction_enthalpy_kcal_per_mol",
                "reaction_enthalpy_kj_per_mol",
                "anchored_reaction_enthalpy_kcal_per_mol",
                "anchored_reaction_enthalpy_kj_per_mol",
                "thermal_character",
            ):
                entry[key] = None
            continue

        left_terms = [(s, 1) for s in entry["reactants"]]
        left_terms += [(s, n) for s, n in entry["auxiliary_reagents"].items()]
        right_terms = [(entry["product"], 1)] + [(s, 1) for s in entry["byproducts"]]

        results = {}
        anchored_species = []
        for anchor in (False, True):
            left = right = 0.0
            for smiles, n in left_terms:
                value, used = heat(smiles, anchor)
                left += value * n
                if anchor and used and smiles not in anchored_species:
                    anchored_species.append(smiles)
            for smiles, n in right_terms:
                value, used = heat(smiles, anchor)
                right += value * n
                if anchor and used and smiles not in anchored_species:
                    anchored_species.append(smiles)
            results[anchor] = (left, right, right - left)

        raw_left, raw_right, raw_delta = results[False]
        _, _, anchored_delta = results[True]

        entry["sum_reactant_heat_kcal_per_mol"] = round(raw_left, 3)
        entry["sum_product_heat_kcal_per_mol"] = round(raw_right, 3)
        entry["reaction_enthalpy_kcal_per_mol"] = round(raw_delta, 3)
        entry["reaction_enthalpy_kj_per_mol"] = round(raw_delta * KCAL_PER_KJ, 2)
        entry["anchored_reaction_enthalpy_kcal_per_mol"] = round(anchored_delta, 3)
        entry["anchored_reaction_enthalpy_kj_per_mol"] = round(anchored_delta * KCAL_PER_KJ, 2)
        entry["anchored_species"] = [label_of(s) for s in anchored_species]
        entry["thermal_character"] = "발열" if anchored_delta < 0 else "흡열"
        entry["thermal_character_basis"] = "실험값으로 바꾼 반응 엔탈피"

    payload = {
        "method": args.method,
        "program": "MOPAC",
        "program_version": None,
        "keywords": f"{args.method} EF PRECISE GNORM=0.5 CHARGE=0 SINGLET",
        "conformer_search": {
            "generator": "RDKit ETKDGv3",
            "conformers_per_species": args.confs,
            "seed": args.seed,
            "prescreen_force_field": "MMFF94s",
            "selection": "MMFF94s 에너지가 가장 낮은 형태 하나만 양자화학 계산에 넘겼다.",
        },
        "phase": "기체",
        "temperature_note": "PM7 생성 엔탈피는 기체 상태 298 K 기준이며 용매화 에너지를 포함하지 않는다.",
        "experimental_reference_file": str(args.reference).replace("\\", "/"),
        "validation_against_experiment": validation,
        "species": list(species.values()),
        "steps": balanced,
    }

    first_out = work_dir / "sp01.out"
    if first_out.exists():
        version = re.search(r"MOPAC v([\d.]+)", first_out.read_text(encoding="utf-8", errors="replace"))
        if version:
            payload["program_version"] = version.group(1)

    out_path = raw_dir / "mopac_results.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"\n{out_path} 에 기록했다.")
    print(
        f"  실험값 비교 {validation['species_compared']} 종, "
        f"평균 절대 오차 {validation['mean_absolute_error_kcal_per_mol']} kcal/mol, "
        f"최대 오차 {validation['largest_absolute_error']['name']} "
        f"{validation['largest_absolute_error']['error_kcal_per_mol']} kcal/mol"
    )
    for entry in balanced:
        print(
            f"  {entry['forward_step']} 단계 ΔH = "
            f"{entry['reaction_enthalpy_kcal_per_mol']:>8} (PM7만)  "
            f"{entry['anchored_reaction_enthalpy_kcal_per_mol']:>8} (실험값 보정) kcal/mol "
            f"→ {entry['thermal_character']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
