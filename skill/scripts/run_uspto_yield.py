"""USPTO 수율 모델(Yield-BERT 계열)을 경로 단계에 돌린다.

이 저장소에 함께 배포된 ``rxn_yields`` 체크포인트 중 ``trained_models/uspto`` 는
Lowe 의 USPTO 반응 집합에서 뽑은 수율로 학습된 회귀 헤드다. Buchwald-Hartwig 나
Suzuki 체크포인트와 달리 특정 반응 부류에 묶여 있지 않다. AiZynthFinder 가 USPTO
템플릿 정책으로 경로를 찾았으므로, 경로 단계의 반응은 이 모델이 본 분포와 같은
출처에서 나온 것이다.

그래도 수율로 쓰려면 두 가지를 분명히 해야 한다.

1. **역변환.** 학습 때 수율을 (y - mean) / std 로 정규화했으므로 모델 출력은
   정규화된 값이다. 퍼센트로 되돌리려면 학습 split 의 평균과 표준편차가 필요한데,
   USPTO 수율 데이터는 저장소에 들어 있지 않다(``data/uspto/README.md`` 가 Box
   링크만 준다). 대신 저장소의 탐색 노트북 ``nbs/02_uspto_data_exploration.ipynb``
   에 저장된 출력에서 전체 집합의 통계를 읽는다. 학습 split 은 전체의 80% 무작위
   표본이므로(체크포인트 스텝 수와 배치 크기에서 확인) 전체 평균과 학습 평균의
   차이는 표준오차 수준이다. 이 근사는 결과에 그대로 적어 둔다.

2. **성능.** 체크포인트마다 ``eval_results.txt`` 에 자신의 R² 가 들어 있다. 이
   값을 그대로 읽어 함께 기록한다. 우리가 재현한 값이 아니다.

음성 대조로 저장소가 함께 주는 ``_randomized`` 체크포인트를 같은 입력에 돌린다.
이것은 반응식을 뒤섞어 학습한 모델이라 R² 가 0 언저리다. 진짜 모델과 이 모델의
출력이 비슷하면 그 예측에는 신호가 없다는 뜻이다.

    <yieldbert>/python.exe skill/scripts/run_uspto_yield.py \
        --raw-dir results/<이름>/raw --repo _models/rxn_yields
"""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

# nbs/02_uspto_data_exploration.ipynb 의 저장된 출력(calc_yield.describe())에서 읽었다.
# 학습 split 통계가 아니라 전체 집합 통계다. 아래 note 에 그렇게 적는다.
DATASET_STATS = {
    "gram": {"count": 197619, "mean": 73.232436, "std": 20.942848},
    "milligram": {"count": 302040, "mean": 56.841559, "std": 26.642160},
}
# 체크포인트 이름 -> (저울, 사람이 읽을 이름, 음성 대조 체크포인트)
MODELS = {
    "uspto_gram_random_test_epochs_2_pretrained":
        ("gram", "USPTO gram scale, 무작위 분할",
         "uspto_gram_random_test_epochs_2_pretrained_randomized"),
    "uspto_milligram_random_test_epochs_2_pretrained":
        ("milligram", "USPTO milligram scale, 무작위 분할",
         "uspto_milligram_random_test_epochs_2_pretrained_randomized"),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def only_checkpoint(model_dir: Path) -> Path:
    found = sorted(p for p in model_dir.iterdir() if p.is_dir() and p.name.startswith("checkpoint-"))
    if len(found) != 1:
        raise SystemExit(f"{model_dir} 안에 체크포인트가 {len(found)}개다. 하나여야 한다.")
    return found[0]


def read_r2(checkpoint: Path):
    path = checkpoint / "eval_results.txt"
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("r2"):
            return float(line.split("=", 1)[1])
    return None


def train_split_size(checkpoint: Path, model_dir: Path) -> dict:
    """체크포인트 이름의 스텝 수와 배치 크기로 학습 행 수를 되짚는다."""
    args = json.loads((checkpoint / "model_args.json").read_text(encoding="utf-8"))
    batch = args.get("train_batch_size")
    steps = int(checkpoint.name.split("-")[1])
    epochs = int(checkpoint.name.rsplit("-", 1)[1].replace("epoch", "").lstrip("-") or 0) \
        if "epoch" in checkpoint.name else None
    rows = steps // epochs * batch if (batch and epochs) else None
    return {"train_batch_size": batch, "optimizer_steps": steps, "epochs": epochs,
            "implied_train_rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True, type=Path)
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    steps_path = args.raw_dir / "yieldbert_route_results.json"
    route = json.loads(steps_path.read_text(encoding="utf-8"))["route_step_results"]
    reactions = [(s["forward_step"], s["forward_reaction_smiles"]) for s in route]
    texts = [r for _, r in reactions]

    sys.path.insert(0, str(args.repo.resolve()))
    import torch
    from rxn_yields.core import SmilesClassificationModel

    results = {}
    for name, (scale, label, control_name) in MODELS.items():
        stats = DATASET_STATS[scale]
        model_dir = args.repo / "trained_models" / "uspto" / name
        checkpoint = only_checkpoint(model_dir)

        def predict(ckpt: Path):
            model = SmilesClassificationModel(
                "bert", str(ckpt), num_labels=1, args={"regression": True},
                use_cuda=torch.cuda.is_available())
            raw = model.predict(texts)[0]
            return [float(v) for v in raw]

        normalized = predict(checkpoint)
        control_ckpt = only_checkpoint(args.repo / "trained_models" / "uspto" / control_name)
        control_normalized = predict(control_ckpt)

        def to_percent(v):
            return round(min(100.0, max(0.0, v * stats["std"] + stats["mean"])), 2)

        results[name] = {
            "label": label,
            "scale": scale,
            "checkpoint": str(checkpoint.relative_to(args.repo)).replace("\\", "/"),
            "checkpoint_weights_sha256": sha256(checkpoint / "pytorch_model.bin"),
            "reported_r2": read_r2(checkpoint),
            "reported_r2_source": "체크포인트와 함께 배포된 eval_results.txt. 우리가 재현한 값이 아니다.",
            "split": train_split_size(checkpoint, model_dir),
            "inverse_transform": "clip(normalized * std + mean, 0, 100)",
            "inverse_transform_mean": stats["mean"],
            "inverse_transform_std": stats["std"],
            "inverse_transform_note": (
                f"nbs/02_uspto_data_exploration.ipynb 에 저장된 calc_yield.describe() 출력에서 "
                f"읽은 전체 집합({stats['count']:,}개) 통계다. 학습 split 자체의 통계가 아니다. "
                "학습 split 은 전체의 80% 무작위 표본이므로 두 평균의 차이는 표준오차 수준이지만, "
                "원자료가 배포되지 않아 정확한 값으로 확인하지는 못했다."),
            "negative_control_checkpoint": str(control_ckpt.relative_to(args.repo)).replace("\\", "/"),
            "negative_control_r2": read_r2(control_ckpt),
            "steps": [
                {
                    "forward_step": step,
                    "reaction_smiles": rxn,
                    "normalized_output": round(n, 6),
                    "predicted_yield_percent": to_percent(n),
                    "negative_control_percent": to_percent(c),
                    "difference_from_control_percentage_points": round(to_percent(n) - to_percent(c), 2),
                }
                for (step, rxn), n, c in zip(reactions, normalized, control_normalized)
            ],
        }

    out = args.out or args.raw_dir / "uspto_yield_results.json"
    out.write_text(json.dumps({
        "model_family": "Yield-BERT (rxn_yields) USPTO 회귀 체크포인트",
        "training_data": "Lowe USPTO 반응 집합에서 뽑은 수율 (저장소에 포함되지 않음)",
        "why_this_checkpoint": (
            "Buchwald-Hartwig 와 Suzuki 체크포인트는 특정 반응 부류로 학습되어 이 경로에 "
            "쓸 수 없다. USPTO 체크포인트는 반응 부류에 묶여 있지 않고, AiZynthFinder 가 "
            "USPTO 템플릿 정책으로 이 경로를 찾았으므로 입력이 같은 출처에서 나온다."),
        "models": results,
        "versions": {
            "python": platform.python_version(),
            "torch": torch.__version__,
        },
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}", file=sys.stderr)
    for name, r in results.items():
        print(f"\n{r['label']}  (배포된 R² = {r['reported_r2']:.3f}, 대조군 R² = {r['negative_control_r2']:.4f})")
        for s in r["steps"]:
            print(f"  단계 {s['forward_step']}: {s['predicted_yield_percent']:.2f}%   "
                  f"대조군 {s['negative_control_percent']:.2f}%   "
                  f"차 {s['difference_from_control_percentage_points']:+.2f}%p")


if __name__ == "__main__":
    main()
