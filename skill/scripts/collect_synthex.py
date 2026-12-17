"""Digest a SynthEx run into one compact file for the report.

``collect_results.py`` covers the six models of the original assignment and is
left untouched.  SynthEx produces its own artifact set (strategies, routes,
reviews, analyses), so this script reduces that set to the facts the report
needs and nothing more: the strategies proposed, each route's steps with the
conditions and rationale the model gave, and the feasibility verdict.

Input  : ``results/<target>/synthex/`` as written by ``synthex plan``
Output : ``results/<target>/synthex_summary.json``
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")


def strip_atom_maps(smiles: str) -> str:
    """Remove atom-map numbers so a RouteJSON target reads like an ordinary SMILES."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return smiles
    for atom in mol.GetAtoms():
        atom.SetAtomMapNum(0)
    return Chem.MolToSmiles(mol)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, help="results/<target> directory")
    args = parser.parse_args()

    root = Path(args.dir).resolve()
    run = root / "synthex"

    def read(name):
        path = run / name
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    manifest = read("manifest.json")
    if manifest is None:
        raise SystemExit(f"no SynthEx run found in {run}")

    strategies = (read("strategies.json") or {}).get("strategies", [])
    routes = read("routes.json") or []
    analyses = read("analyses.json") or []

    entries = []
    for index, route in enumerate(routes):
        payload = route.get("route") or {}
        analysis = analyses[index] if index < len(analyses) else {}
        details = analysis.get("details", {})
        verdict = details.get("feasibility_verdict", {})
        chirality = details.get("asymmetric_catalysis", {})
        convergence = details.get("convergence", {})
        entries.append({
            "index": index + 1,
            "strategy": route.get("strategy"),
            "status": route.get("status"),
            "termination": route.get("termination"),
            "target_smiles": strip_atom_maps(payload.get("target", "")),
            "step_count": len(payload.get("steps", [])),
            "steps": [
                {
                    "id": step.get("id"),
                    "kind": step.get("kind"),
                    "description": step.get("description"),
                    "conditions": step.get("conditions"),
                    "rationale": step.get("rationale"),
                }
                for step in payload.get("steps", [])
            ],
            "feasibility_rating": verdict.get("overall_rating"),
            "feasibility_summary": verdict.get("one_line_summary"),
            "top_risks": verdict.get("top_risks", []),
            "topology": convergence.get("topology"),
            "longest_linear_path": convergence.get("longest_linear_path"),
            "asymmetric_catalysis_used": chirality.get("asymmetric_catalysis_used"),
            "asymmetric_catalysis_summary": chirality.get("summary"),
            "missed_asymmetric_opportunities": chirality.get("missed_opportunities", []),
        })

    document = {
        "run_id": manifest.get("run_id"),
        "status": manifest.get("status"),
        "completed_stages": manifest.get("completed_stages", []),
        "llm_model": manifest.get("model"),
        "llm_usage": manifest.get("llm_usage", {}),
        "stage_durations_seconds": {
            key: round(value, 1)
            for key, value in (manifest.get("stage_durations_seconds") or {}).items()
        },
        "completion_stage_enabled": (
            manifest.get("config", {}).get("completion", {}).get("enabled")
        ),
        "strategies": strategies,
        "routes": entries,
    }

    out = root / "synthex_summary.json"
    out.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    for entry in entries:
        print(f"  경로 {entry['index']}: {entry['step_count']}단계 / "
              f"{entry['feasibility_rating']} / {entry['status']}")


if __name__ == "__main__":
    main()
