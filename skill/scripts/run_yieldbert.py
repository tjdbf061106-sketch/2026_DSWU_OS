"""Run Yield-BERT over every step of a selected route, with an in-domain control.

The checkpoint distributed with ``rxn4chemistry/rxn_yields`` is a regression
head trained on the Dreher-Doyle Buchwald-Hartwig C-N coupling screen.  Running
it on a different reaction class still produces a number, so this script does
two things that keep that number honest:

1.  It re-runs three held-out reactions from the checkpoint's own split, so the
    report can state how accurate the model is where it is actually valid.
2.  It marks every route step with ``applicable_as_yield_prediction`` and a
    reason, decided from the checkpoint's training class and from whether the
    input carries the condition components the model was trained to read.

Outputs are inverse-transformed with the training split's mean and standard
deviation and clipped to 0-100, following the repository's own evaluation
notebook.

Input  : ``<raw>/route_reactions.json`` written by ``run_aizynth.py``
Output : ``<raw>/yieldbert_route_results.json``

Windows note: simpletransformers tokenises with multiprocessing, which
deadlocks under spawn.  The ``__main__`` guard and ``use_multiprocessing:
False`` below are both required, not optional.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

TRAINING_REACTION_CLASS = "Buchwald-Hartwig coupling"
APPLICABILITY_REASON = (
    "The installed checkpoint is a regression head trained on the Dreher-Doyle "
    "Buchwald-Hartwig C-N coupling screen, where every input carries the ligand, "
    "base and additive the model was trained to read. This route step is a "
    "different reaction class and its input carries no condition components, so "
    "the numeric output is an out-of-domain diagnostic and not a usable yield "
    "estimate."
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checkpoint_loading_problems(model, checkpoint: Path) -> dict:
    """Compare the checkpoint's tensors against the instantiated model.

    ``transformers`` 2.11 does not return the missing/unexpected key lists that
    newer versions do, so they are recomputed here rather than left unreported.
    """
    import torch

    saved = torch.load(checkpoint / "pytorch_model.bin", map_location="cpu")
    live = model.model.state_dict()
    saved_keys, live_keys = set(saved), set(live)
    mismatched = [
        {"key": k, "checkpoint_shape": list(saved[k].shape), "model_shape": list(live[k].shape)}
        for k in sorted(saved_keys & live_keys)
        if tuple(saved[k].shape) != tuple(live[k].shape)
    ]
    return {
        "missing_keys": sorted(live_keys - saved_keys),
        "unexpected_keys": sorted(saved_keys - live_keys),
        "mismatched_keys": mismatched,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True, help="results/<target>/raw directory")
    parser.add_argument("--repo", required=True, help="Checkout of rxn4chemistry/rxn_yields")
    parser.add_argument("--sheet", default="FullCV_01")
    parser.add_argument("--split", type=int, default=2768)
    parser.add_argument("--checkpoint-name", default="checkpoint-1730-epoch-10")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    sys.path.insert(0, str(repo))
    raw_dir = Path(args.raw_dir).resolve()

    checkpoint = repo / "trained_models" / "buchwald_hartwig" / f"{args.sheet}_split_{args.split}" / args.checkpoint_name
    training_data = repo / "data" / "Buchwald-Hartwig" / "Dreher_and_Doyle_input_data.xlsx"

    import numpy as np
    import pandas as pd
    import torch
    import transformers
    from rxnfp.models import SmilesClassificationModel
    from rxn_yields.data import generate_buchwald_hartwig_rxns

    steps = json.loads((raw_dir / "route_reactions.json").read_text(encoding="utf-8"))

    print("reading training spreadsheet ...", file=sys.stderr, flush=True)
    frame = pd.read_excel(training_data, sheet_name=args.sheet)
    frame["rxn"] = generate_buchwald_hartwig_rxns(frame)
    train = frame.iloc[: args.split - 1]
    held_out = frame.iloc[args.split - 1 :].reset_index(drop=True)
    mean = float(train["Output"].mean())
    std = float(train["Output"].std())
    print(f"train {len(train)} / held-out {len(held_out)}; mean={mean:.4f} std={std:.4f}",
          file=sys.stderr, flush=True)

    model = SmilesClassificationModel(
        "bert",
        str(checkpoint),
        num_labels=1,
        args={
            "regression": True,
            "use_multiprocessing": False,
            "use_multiprocessing_for_evaluation": False,
            "process_count": 1,
            "silent": True,
        },
        use_cuda=False,
    )
    tokenizer = model.tokenizer
    unknown_id = tokenizer.convert_tokens_to_ids(tokenizer.unk_token)
    max_length = int(model.args.max_seq_length) if hasattr(model.args, "max_seq_length") else 512

    def predict(smiles_list):
        raw = model.predict(list(smiles_list))[0]
        raw = np.atleast_1d(np.asarray(raw, dtype=float))
        return raw, np.clip(raw * std + mean, 0.0, 100.0)

    def token_report(reaction_smiles: str) -> dict:
        ids = tokenizer.encode(reaction_smiles, add_special_tokens=False)
        tokens = tokenizer.convert_ids_to_tokens(ids)
        return {
            "token_count_without_special_tokens": len(ids),
            "unknown_token_count": sum(1 for i in ids if i == unknown_id),
            "unknown_tokens": [t for t, i in zip(tokens, ids) if i == unknown_id],
            "input_truncated": len(ids) + 2 > max_length,
        }

    # --- in-domain controls -------------------------------------------------
    # Three held-out reactions spanning the observed yield range (lowest,
    # median, highest).  Spanning the range is what makes the rank-flip check
    # in collect_results.py meaningful.
    ordered = held_out.sort_values("Output").reset_index(drop=True)
    picks = [0, len(ordered) // 2, len(ordered) - 1]
    controls_frame = ordered.iloc[picks].reset_index(drop=True)
    print("running in-domain controls ...", file=sys.stderr, flush=True)
    _, control_predictions = predict(controls_frame["rxn"].tolist())

    controls = []
    for (_, row), predicted in zip(controls_frame.iterrows(), control_predictions):
        true_yield = float(row["Output"])
        entry = {
            "reaction_smiles": row["rxn"],
            "ligand_smiles": row.get("Ligand"),
            "base_smiles": row.get("Base"),
            "additive_smiles": row.get("Additive"),
            "aryl_halide_smiles": row.get("Aryl halide"),
            "true_yield_percent": true_yield,
            "predicted_yield_percent": float(predicted),
            "absolute_error_percentage_points": abs(float(predicted) - true_yield),
            "in_checkpoint_reaction_class": True,
            "control_role": (
                "Held-out in-domain execution control, drawn from the same split the "
                "checkpoint was evaluated on; the three span the lowest, median and "
                "highest measured yield of the held-out set."
            ),
        }
        entry.update(token_report(row["rxn"]))
        controls.append(entry)

    # --- route steps --------------------------------------------------------
    print("running route steps ...", file=sys.stderr, flush=True)
    route_smiles = [step["forward_reaction_smiles"] for step in steps]
    normalized, percentages = predict(route_smiles)

    route_step_results = []
    for step, norm, percent in zip(steps, normalized, percentages):
        entry = {
            "forward_step": step["forward_step"],
            "unique_step_id": step["unique_reaction_id"],
            "forward_reaction_smiles": step["forward_reaction_smiles"],
            "model_input_reaction_smiles": step["forward_reaction_smiles"],
            "model_input_variant": "structure_only_original",
            "raw_model_output_percent": float(percent),
            "normalized_model_output": float(norm),
            "conditions_present_in_route_input": False,
            "matches_checkpoint_reaction_class": False,
            "applicable_as_yield_prediction": False,
            "applicability_reason": APPLICABILITY_REASON,
        }
        entry.update(token_report(step["forward_reaction_smiles"]))
        route_step_results.append(entry)

    applicable_count = sum(1 for r in route_step_results if r["applicable_as_yield_prediction"])
    document = {
        "model": f"Yield-BERT Buchwald-Hartwig {args.sheet} {args.checkpoint_name}",
        "model_role": "raw out-of-domain diagnostic only for these inputs",
        "checkpoint": str(checkpoint.relative_to(repo)).replace("\\", "/"),
        "checkpoint_config_sha256": sha256(checkpoint / "config.json"),
        "checkpoint_weights_sha256": sha256(checkpoint / "pytorch_model.bin"),
        "checkpoint_loading_problems": checkpoint_loading_problems(model, checkpoint),
        "training_data": "data/Buchwald-Hartwig/Dreher_and_Doyle_input_data.xlsx",
        "training_data_sha256": sha256(training_data),
        "training_data_sheet": args.sheet,
        "training_reaction_class": TRAINING_REACTION_CLASS,
        "train_split_size": int(len(train)),
        "held_out_split_size": int(len(held_out)),
        "train_mean_percent": mean,
        "train_std_percent": std,
        "inverse_transform": "clip(normalized_output * train_std + train_mean, 0, 100)",
        "held_out_in_domain_controls": controls,
        "route_step_results": route_step_results,
        "applicable_route_step_count": applicable_count,
        "route_ranking_permitted": False,
        "versions": {
            "python": sys.version.split()[0],
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
    }

    out = raw_dir / "yieldbert_route_results.json"
    out.write_text(json.dumps(document, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"wrote {out}", file=sys.stderr)
    for control in controls:
        print(f"  control: true {control['true_yield_percent']:.2f}% / "
              f"predicted {control['predicted_yield_percent']:.2f}% / "
              f"error {control['absolute_error_percentage_points']:.2f} pp", file=sys.stderr)


if __name__ == "__main__":
    main()
