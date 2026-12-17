"""Train the DRFP random-forest yield regressor and run it over a route.

DRFP is a reaction fingerprint, not a yield model: on its own it predicts
nothing.  The published yield numbers come from a random forest fitted on top
of those fingerprints, so this script reproduces that regressor from the
AstraZeneca ELN split bundled with ``reymond-group/drfp``, reports how it scores
on the held-out part of that split against a mean baseline, and only then
applies it to the route.

The AZ model was trained on reaction SMILES of the form
``reactants.solvent.base >> product``.  A retrosynthesis route step carries no
solvent or base, so every route prediction here is marked out-of-distribution
and is reported as a diagnostic, never as a yield.

Input  : ``<raw>/route_reactions.json`` written by ``run_aizynth.py``
Output : ``<raw>/drfp_route_results.json``, ``<raw>/drfp_heldout_metrics.json``
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np

APPLICABILITY_REASON = (
    "The AstraZeneca regressor was fitted on reaction SMILES that carry the "
    "reactants, the solvent and the base. This route input carries only the "
    "precursors and the product, so its numeric output is an out-of-distribution "
    "diagnostic and not a usable yield estimate."
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True, help="results/<target>/raw directory")
    parser.add_argument("--repo", required=True, help="Checkout of reymond-group/drfp")
    parser.add_argument("--split-index", type=int, default=0, help="Which of the 10 official splits")
    parser.add_argument("--trees", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--neighbours", type=int, default=3)
    args = parser.parse_args()

    import sklearn
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error, r2_score
    import drfp
    from drfp import DrfpEncoder

    repo = Path(args.repo).resolve()
    raw_dir = Path(args.raw_dir).resolve()
    dataset_path = repo / "data" / "az" / "az-2048-3-true.pkl.gz"

    steps = json.loads((raw_dir / "route_reactions.json").read_text(encoding="utf-8"))

    print(f"loading {dataset_path.name} ...", file=sys.stderr, flush=True)
    with gzip.open(dataset_path, "rb") as handle:
        splits = pickle.load(handle)
    split = splits[args.split_index]

    # Upstream concatenates train and valid before fitting; valid is a 10 %
    # sample drawn from train, so the two overlap by construction.  The
    # duplication is kept here so the numbers are comparable to the published
    # ones, and recorded below rather than quietly removed.
    x_train = np.concatenate((split["train"]["X"], split["valid"]["X"]))
    y_train = np.concatenate((split["train"]["y"], split["valid"]["y"]))
    train_smiles = np.concatenate((split["train"]["smiles"], split["valid"]["smiles"]))
    x_test, y_test = split["test"]["X"], split["test"]["y"]

    print(f"fitting random forest on {x_train.shape[0]} x {x_train.shape[1]} ...",
          file=sys.stderr, flush=True)
    model = RandomForestRegressor(n_estimators=args.trees, random_state=args.random_state)
    model.fit(x_train, y_train)

    y_predicted = model.predict(x_test)
    mae = float(mean_absolute_error(y_test, y_predicted))
    r2 = float(r2_score(y_test, y_predicted))
    baseline_prediction = float(np.mean(y_train))
    baseline_mae = float(mean_absolute_error(y_test, np.full_like(y_test, baseline_prediction)))
    print(f"held-out MAE {mae:.3f} pp (mean baseline {baseline_mae:.3f} pp), R2 {r2:.4f}",
          file=sys.stderr, flush=True)

    # --- route steps --------------------------------------------------------
    route_smiles = [step["forward_reaction_smiles"] for step in steps]
    fingerprints = np.asarray(
        DrfpEncoder.encode(route_smiles, n_folded_length=2048, radius=3,
                           rings=True, include_hydrogens=True),
        dtype=np.float32,
    )

    train_binary = x_train > 0
    train_popcount = train_binary.sum(axis=1)

    per_tree = np.stack([tree.predict(fingerprints) for tree in model.estimators_])
    route_predictions = model.predict(fingerprints)

    route_step_results = []
    for index, (step, prediction) in enumerate(zip(steps, route_predictions)):
        query = fingerprints[index] > 0
        intersection = train_binary @ query.astype(np.float32)
        union = train_popcount + query.sum() - intersection
        tanimoto = np.divide(intersection, union, out=np.zeros_like(intersection, dtype=float),
                             where=union > 0)
        order = np.argsort(-tanimoto)[: args.neighbours]
        route_step_results.append({
            "forward_step": step["forward_step"],
            "unique_step_id": step["unique_reaction_id"],
            "forward_reaction_smiles": step["forward_reaction_smiles"],
            "model_input_reaction_smiles": step["forward_reaction_smiles"],
            "model_input_variant": "structure_only_original",
            "fingerprint_nonzero_bits": int(query.sum()),
            "raw_model_output_percent": float(prediction),
            "tree_prediction_standard_deviation_percentage_points": float(per_tree[:, index].std()),
            "nearest_training_binary_tanimoto": [
                {
                    "similarity": float(tanimoto[j]),
                    "training_reaction_smiles": str(train_smiles[j]),
                    "training_yield_percent": float(y_train[j]),
                }
                for j in order
            ],
            "conditions_present_in_route_input": False,
            "applicable_as_yield_prediction": False,
            "applicability_reason": APPLICABILITY_REASON,
        })

    versions = {
        "python": sys.version.split()[0],
        "drfp": getattr(drfp, "__version__", "0.3.7"),
        "numpy": np.__version__,
        "scikit_learn": sklearn.__version__,
    }

    route_document = {
        "model": "DRFP 2048/radius-3/rings/H-explicit + random forest",
        "model_role": "raw out-of-distribution diagnostic only for these inputs",
        "dataset": "AstraZeneca ELN artifact bundled with reymond-group/drfp",
        "dataset_path": "data/az/az-2048-3-true.pkl.gz",
        "dataset_sha256": sha256(dataset_path),
        "official_split_index": args.split_index,
        "encoding": {"n_folded_length": 2048, "radius": 3, "rings": True, "include_hydrogens": True},
        "random_forest": {"trees": args.trees, "random_state": args.random_state},
        "held_out_control": {
            "samples": int(len(y_test)),
            "mae_percentage_points": mae,
            "r2": r2,
        },
        "route_step_results": route_step_results,
        "applicable_route_step_count": 0,
        "route_ranking_permitted": False,
        "versions": versions,
    }
    metrics_document = {
        "dataset": "AstraZeneca ELN yield data bundled with reymond-group/drfp",
        "dataset_path": "data/az/az-2048-3-true.pkl.gz",
        "dataset_sha256": route_document["dataset_sha256"],
        "official_split_index": args.split_index,
        "train_plus_validation_samples": int(x_train.shape[0]),
        "train_plus_validation_note": (
            "The upstream split draws the validation set as a 10 % sample of the "
            "training set and concatenates the two before fitting, so this count "
            "includes that overlap."
        ),
        "test_samples": int(len(y_test)),
        "fingerprint_dimensions": int(x_train.shape[1]),
        "random_forest_trees": args.trees,
        "random_forest_random_state": args.random_state,
        "mean_baseline_prediction_percent": baseline_prediction,
        "mean_baseline_mae_percentage_points": baseline_mae,
        "drfp_random_forest_mae_percentage_points": mae,
        "drfp_random_forest_r2": r2,
        "versions": versions,
    }

    for name, document in (("drfp_route_results.json", route_document),
                           ("drfp_heldout_metrics.json", metrics_document)):
        out = raw_dir / name
        out.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
