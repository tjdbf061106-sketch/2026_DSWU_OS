"""Run the ASKCOS v2 context recommender over every step of a selected route.

The ASKCOS context recommender is served locally as a FastAPI application
(``uvicorn app.main:app``) from the ``context_recommender`` repository.  This
script does not start the server; it only talks to an already running one, so
that the server's slow TensorFlow start-up is paid once per session rather than
once per reaction.

Input  : ``<raw>/route_reactions.json`` written by ``run_aizynth.py``
Output : ``<raw>/askcos_raw.json``

Every request and every response is preserved verbatim.  Nothing is filtered,
re-ranked or rounded here: interpretation belongs in the report, not in the
evidence files.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib import error, request


def post_json(url: str, payload: dict, timeout: float) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True, help="results/<target>/raw directory")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8901/api/v2/condition/FP")
    parser.add_argument("--n-conditions", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    steps = json.loads((raw_dir / "route_reactions.json").read_text(encoding="utf-8"))

    records = []
    for step in steps:
        payload = {
            "smiles": step["forward_reaction_smiles"],
            "reagents": [],
            "n_conditions": args.n_conditions,
        }
        record = {
            "unique_reaction_id": step["unique_reaction_id"],
            "forward_step": step["forward_step"],
            "request": payload,
            "endpoint": args.endpoint,
        }
        started = time.time()
        try:
            response = post_json(args.endpoint, payload, args.timeout)
            record["status"] = "real_inference"
            record["response"] = response
        except (error.URLError, error.HTTPError, OSError, ValueError) as exc:
            # A failed step is recorded as a failure, never silently dropped and
            # never replaced with a plausible-looking guess.
            record["status"] = "failed"
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["response"] = None
        record["elapsed_seconds"] = round(time.time() - started, 3)
        records.append(record)
        print(
            f"step {step['forward_step']} ({step['unique_reaction_id']}): "
            f"{record['status']} in {record['elapsed_seconds']} s",
            file=sys.stderr,
        )

    out = raw_dir / "askcos_raw.json"
    out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}", file=sys.stderr)

    failed = [r["unique_reaction_id"] for r in records if r["status"] != "real_inference"]
    if failed:
        raise SystemExit(f"ASKCOS inference failed for: {', '.join(failed)}")


if __name__ == "__main__":
    main()
