"""각 단계의 반응 자리가 얼마나 붐비는지 3차원 구조로 잰다.

Discovery Studio Visualizer 가 하는 일 가운데 이 과제에 필요한 부분은 3차원 구조를
보고 반응물이 반응 자리에 닿을 수 있는지, 주변 치환기가 가리고 있지는 않은지 보는
것이다. 그 판단을 눈으로만 하지 않고 수치로 남기기 위해 세 가지를 잰다.

묻힌 부피 비율 (%Vbur)
    반응 자리에 반지름 3.5 Å 짜리 공을 씌우고, 그 공 안을 나머지 원자들의
    반데르발스 부피가 몇 퍼센트 차지하는지 센다. 값이 클수록 반응 자리가 주변
    원자에 둘러싸여 있다는 뜻이다. 중심 원자 자신의 부피는 세지 않는다.

용매 접근 가능 표면적 (SASA)
    반지름 1.4 Å 짜리 탐침이 그 원자 표면에 닿을 수 있는 넓이다. 0 에 가까우면
    분자 안쪽에 파묻혀 있어 시약이 닿지 못한다.

4 Å 안의 무거운 원자 수
    가장 단순한 혼잡도이다. 위의 두 값을 읽을 때 같이 본다.

구조는 run_mopac.py 가 PM7 로 최적화해 저장한 SDF 를 그대로 쓴다. 따로 다시
만들지 않는다. 같은 구조에서 나온 값이어야 열역학 분석과 함께 읽을 수 있기
때문이다.

한계
----
여기서 재는 것은 반응물 하나의 바닥 상태 구조이다. 전이 상태도 아니고 촉매나
용매가 붙은 상태도 아니다. 그러므로 "이 자리가 다른 자리보다 붐빈다" 까지는
말할 수 있어도 "그래서 반응이 느리다" 는 말은 이 값만으로 할 수 없다. 또한 형태가
하나뿐이므로, 돌아가는 결합이 많은 분자에서는 다른 형태에서 값이 달라질 수 있다.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFreeSASA

RDLogger.DisableLog("rdApp.*")

# Bondi 의 반데르발스 반지름 (Å).
BONDI = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "S": 1.80, "Cl": 1.75}

SPHERE_RADIUS = 3.5
GRID_SPACING = 0.1
NEIGHBOUR_CUTOFF = 4.0
PROBE_RADIUS = 1.4


def buried_volume(mol, centre_index: int, radius: float, spacing: float) -> dict:
    """반응 자리 둘레 공 안에서 다른 원자들이 차지하는 부피 비율을 격자로 센다."""
    conf = mol.GetConformer()
    positions = np.array(
        [list(conf.GetAtomPosition(i)) for i in range(mol.GetNumAtoms())], dtype=float
    )
    radii = np.array(
        [BONDI.get(atom.GetSymbol(), 1.70) for atom in mol.GetAtoms()], dtype=float
    )
    centre = positions[centre_index]

    # 공을 감싸는 정육면체에 격자를 깔고 공 안의 점만 남긴다.
    axis = np.arange(-radius, radius + spacing / 2, spacing)
    gx, gy, gz = np.meshgrid(axis, axis, axis, indexing="ij")
    offsets = np.stack([gx.ravel(), gy.ravel(), gz.ravel()], axis=1)
    inside = offsets[np.einsum("ij,ij->i", offsets, offsets) <= radius * radius]
    points = inside + centre

    # 중심 원자 자신은 빼고, 공에 닿을 수 있는 원자만 본다.
    occupied = np.zeros(len(points), dtype=bool)
    for index in range(mol.GetNumAtoms()):
        if index == centre_index:
            continue
        separation = np.linalg.norm(positions[index] - centre)
        if separation > radius + radii[index]:
            continue
        delta = points - positions[index]
        occupied |= np.einsum("ij,ij->i", delta, delta) <= radii[index] ** 2

    fraction = float(occupied.sum()) / float(len(points))
    sphere_volume = 4.0 / 3.0 * np.pi * radius**3
    return {
        "buried_volume_percent": round(fraction * 100.0, 2),
        "grid_points_in_sphere": int(len(points)),
        "grid_spacing_angstrom": spacing,
        "sphere_radius_angstrom": radius,
        "sphere_volume_cubic_angstrom": round(sphere_volume, 2),
        "buried_volume_cubic_angstrom": round(fraction * sphere_volume, 2),
    }


def atom_sasa(mol, centre_index: int) -> dict:
    """원자 하나의 용매 접근 가능 표면적을 구한다."""
    radii = rdFreeSASA.classifyAtoms(mol)
    opts = rdFreeSASA.SASAOpts()
    opts.probeRadius = PROBE_RADIUS
    total = rdFreeSASA.CalcSASA(mol, radii, opts=opts)
    atom = mol.GetAtomWithIdx(centre_index)
    value = float(atom.GetProp("SASA")) if atom.HasProp("SASA") else None
    return {
        "atom_sasa_square_angstrom": round(value, 3) if value is not None else None,
        "molecule_sasa_square_angstrom": round(total, 2),
        "probe_radius_angstrom": PROBE_RADIUS,
    }


def neighbours_within(mol, centre_index: int, cutoff: float) -> dict:
    conf = mol.GetConformer()
    positions = np.array(
        [list(conf.GetAtomPosition(i)) for i in range(mol.GetNumAtoms())], dtype=float
    )
    centre = positions[centre_index]
    distances = np.linalg.norm(positions - centre, axis=1)
    heavy = [
        i
        for i, atom in enumerate(mol.GetAtoms())
        if i != centre_index and atom.GetSymbol() != "H" and distances[i] <= cutoff
    ]
    bonded = {n.GetIdx() for n in mol.GetAtomWithIdx(centre_index).GetNeighbors()}
    return {
        "heavy_atoms_within_cutoff": len(heavy),
        "non_bonded_heavy_atoms_within_cutoff": len([i for i in heavy if i not in bonded]),
        "cutoff_angstrom": cutoff,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", required=True, type=Path)
    args = parser.parse_args()

    results_dir: Path = args.results_dir
    raw_dir = results_dir / "raw"
    mopac = json.loads((raw_dir / "mopac_results.json").read_text(encoding="utf-8"))
    sites = json.loads((results_dir / "steric_sites.json").read_text(encoding="utf-8"))

    by_smiles = {}
    for record in mopac["species"]:
        if record.get("optimized_structure_file"):
            by_smiles[Chem.MolToSmiles(Chem.MolFromSmiles(record["smiles"]))] = record

    measurements = []
    for site in sites["sites"]:
        key = Chem.MolToSmiles(Chem.MolFromSmiles(site["species_smiles"]))
        record = by_smiles.get(key)
        if record is None:
            raise SystemExit(
                f"{site['species_name']} 의 최적화 구조가 없다. run_mopac.py 를 먼저 "
                "실행해야 한다."
            )
        sdf_path = results_dir / record["optimized_structure_file"]
        mol = Chem.MolFromMolFile(str(sdf_path), removeHs=False)
        if mol is None:
            raise SystemExit(f"구조 파일을 읽지 못했다: {sdf_path}")

        pattern = Chem.MolFromSmarts(site["smarts"])
        if pattern is None:
            raise SystemExit(f"SMARTS 를 읽지 못했다: {site['smarts']}")
        matches = mol.GetSubstructMatches(pattern)
        if len(matches) != site["expected_matches"]:
            raise SystemExit(
                f"{site['species_name']} 에서 SMARTS {site['smarts']} 가 "
                f"{len(matches)} 군데 맞았다. {site['expected_matches']} 군데를 적어 두었으므로 "
                "steric_sites.json 을 고치거나 SMARTS 를 다시 보아야 한다."
            )

        per_match = []
        for match in matches:
            centre = match[0]
            entry = {"atom_index": centre, "element": mol.GetAtomWithIdx(centre).GetSymbol()}
            entry.update(buried_volume(mol, centre, SPHERE_RADIUS, GRID_SPACING))
            entry.update(atom_sasa(mol, centre))
            entry.update(neighbours_within(mol, centre, NEIGHBOUR_CUTOFF))
            per_match.append(entry)

        mean_buried = sum(m["buried_volume_percent"] for m in per_match) / len(per_match)
        sasa_values = [
            m["atom_sasa_square_angstrom"]
            for m in per_match
            if m["atom_sasa_square_angstrom"] is not None
        ]
        measurements.append(
            {
                "forward_step": site["forward_step"],
                "unique_reaction_id": site["unique_reaction_id"],
                "role": site["role"],
                "species_name": site["species_name"],
                "species_smiles": site["species_smiles"],
                "smarts": site["smarts"],
                "site_description": site["site_description"],
                "structure_file": record["optimized_structure_file"],
                "matches": len(matches),
                "buried_volume_percent": round(mean_buried, 2),
                "atom_sasa_square_angstrom": (
                    round(sum(sasa_values) / len(sasa_values), 3) if sasa_values else None
                ),
                "heavy_atoms_within_4_angstrom": per_match[0]["heavy_atoms_within_cutoff"],
                "non_bonded_heavy_atoms_within_4_angstrom": per_match[0][
                    "non_bonded_heavy_atoms_within_cutoff"
                ],
                "per_match": per_match,
            }
        )
        print(
            f"  {site['forward_step']} 단계 {site['role']:<5s} {site['species_name'][:34]:<34s} "
            f"%Vbur={mean_buried:5.2f}  SASA={measurements[-1]['atom_sasa_square_angstrom']}",
            flush=True,
        )

    electrophiles = [m for m in measurements if m["role"] == "친전자체"]
    most = max(electrophiles, key=lambda m: m["buried_volume_percent"])
    least = min(electrophiles, key=lambda m: m["buried_volume_percent"])

    payload = {
        "geometry_source": "run_mopac.py 가 PM7 로 최적화해 저장한 구조",
        "method": {
            "buried_volume": (
                f"반지름 {SPHERE_RADIUS} Å 공, 격자 간격 {GRID_SPACING} Å, Bondi 반데르발스 "
                "반지름. 중심 원자 자신은 세지 않는다."
            ),
            "sasa": f"RDKit rdFreeSASA, 탐침 반지름 {PROBE_RADIUS} Å",
            "neighbours": f"중심 원자에서 {NEIGHBOUR_CUTOFF} Å 안의 무거운 원자",
        },
        "comparison": {
            "most_hindered_electrophile_step": most["forward_step"],
            "most_hindered_buried_volume_percent": most["buried_volume_percent"],
            "least_hindered_electrophile_step": least["forward_step"],
            "least_hindered_buried_volume_percent": least["buried_volume_percent"],
        },
        "limitations": (
            "바닥 상태의 반응물 한 형태만 본 값이다. 전이 상태, 촉매 표면, 용매는 "
            "포함하지 않았으므로 반응 속도를 예측하지 않는다."
        ),
        "sites": measurements,
    }
    out_path = raw_dir / "sterics_results.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"\n{out_path} 에 기록했다.")
    print(
        f"  친전자체 자리 가운데 {most['forward_step']} 단계가 가장 붐비고"
        f"({most['buried_volume_percent']}%), {least['forward_step']} 단계가 가장 트여 있다"
        f"({least['buried_volume_percent']}%)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
