"""Run Parrot condition prediction over every step of a selected route.

Parrot ships as a repository, not as an importable package, and it needs its own
dependency set (torch 1.13, transformers 4.18).  This wrapper therefore drives
``inference.py`` as a subprocess inside Parrot's own interpreter and working
directory, and copies the resulting CSV into the evidence directory unchanged.

Input  : ``<raw>/route_reactions.json`` written by ``run_aizynth.py``
Output : ``<raw>/parrot_raw.csv``, ``<raw>/parrot_stdout.txt``

Two local patches to the upstream repository are required on Windows and are
recorded in ``docs/`` rather than applied here; the originals are kept as
``*.orig`` next to the patched files.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True, help="results/<target>/raw directory")
    parser.add_argument("--parrot-root", required=True, help="Checkout of wangxr0526/Parrot")
    parser.add_argument("--python", required=True, help="Interpreter of the parrot environment")
    parser.add_argument("--config", default="configs/config_inference_use_uspto.yaml")
    parser.add_argument("--num-workers", type=int, default=1)
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir).resolve()
    parrot_root = Path(args.parrot_root).resolve()
    steps = json.loads((raw_dir / "route_reactions.json").read_text(encoding="utf-8"))

    work = Path(tempfile.mkdtemp(prefix="parrot-"))
    input_path = work / "route_steps.txt"
    output_path = work / "parrot_predicted_conditions.csv"
    input_path.write_text(
        "\n".join(step["forward_reaction_smiles"] for step in steps) + "\n",
        encoding="utf-8",
    )

    command = [
        args.python,
        "inference.py",
        "--gpu", "-1",
        "--config_path", args.config,
        "--input_path", str(input_path),
        "--output_path", str(output_path),
        "--num_workers", str(args.num_workers),
    ]
    print(" ".join(command), file=sys.stderr)
    completed = subprocess.run(
        command,
        cwd=str(parrot_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    log = raw_dir / "parrot_stdout.txt"
    log.write_text(
        f"$ {' '.join(command)}\n(cwd: {parrot_root})\n\n"
        f"--- returncode ---\n{completed.returncode}\n\n"
        f"--- stdout ---\n{completed.stdout}\n\n--- stderr ---\n{completed.stderr}\n",
        encoding="utf-8",
    )

    if completed.returncode != 0 or not output_path.exists():
        raise SystemExit(
            f"Parrot inference failed (returncode {completed.returncode}); see {log}"
        )

    destination = raw_dir / "parrot_raw.csv"
    shutil.copyfile(output_path, destination)
    print(f"wrote {destination}", file=sys.stderr)
    print(f"wrote {log}", file=sys.stderr)


if __name__ == "__main__":
    main()
