#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Notebook 03 equivalent: real vs synthetic vs mixed augmentation, LOSO evaluation.

Protocol (matches the generator design in Notebook 02)
------------------------------------------------------
For each held-out subject ``k`` (= ``Fold_k``):

    train  = real windows of the nine remaining subjects
    test   = real windows of subject ``k``
    config real       train on the real windows only
    config mixed      train on real windows + the Fold_k synthetic windows
    config synthetic  train on the Fold_k synthetic windows only

Every sample is mapped to the generator's own latent space first: the aligned
signed-log features are projected through the fold's ``FALL`` PCA basis and
min-max scaled with that generator's ``zmin``/``zmax``. The synthetic arrays are
therefore used exactly in the space they were generated in, and the FALL basis
(843 kept features) is used for both classes so that real and synthetic samples
share one coordinate system.

Caveat: the two classes of synthetic data come from different sources
(``Falls_Only`` for FALL, ``All_ADLs`` for NON_FALL), so a synthetic gain may
reflect source-domain differences rather than fall dynamics.

Expected real-data input
------------------------
An ``.npz`` with at least::

    X        (N, 32, 1137) float32   raw feature windows (same space as generated_X.npz)
    y        (N,)                   1 = fall, 0 = no fall
    subject  (N,)                   subject id 1..10

Optional ``clip`` / ``row_id`` columns are ignored. Build this file with
Notebook 01 (``All_ADLs`` plus the 99 ``Falls_Only`` windows) or with
``rebuild_real_arrays.py`` once the feature definition is available.

Usage
-----
    python code/train_augmented_classifier.py --real-npz path\\to\\real_windows.npz
    python code/train_augmented_classifier.py --real-npz data\\real.npz --epochs 20 --configs real mixed
    python code/train_augmented_classifier.py --smoke      # plumbing test on random arrays
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
SYNTH = ROOT / "data_synthetic"
RESULTS = ROOT / "results" / "augmented_comparison"
CACHE = ROOT / "results" / "cache"
N_FRAMES = 32
N_FEATURES = 1137
CONFIGS = ("real", "mixed", "synthetic")


def signed_log(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))


def load_basis(fold: str) -> dict:
    path = SYNTH / fold / "FALL" / "preprocessing.npz"
    prep = np.load(path, allow_pickle=False)
    return {
        "kept": prep["kept"],
        "mean": prep["mean"],
        "components": prep["components"],
        "zmin": prep["zmin"],
        "zmax": prep["zmax"],
    }


def to_code(x: np.ndarray, basis: dict) -> np.ndarray:
    """(n, 32, 1137) raw windows -> (n, 32, 32) generator latent codes in [0, 1]."""
    kept = basis["kept"]
    log_kept = signed_log(x[:, :, kept].astype(np.float64))
    z = (log_kept - basis["mean"]) @ basis["components"].T
    return ((z - basis["zmin"]) / (basis["zmax"] - basis["zmin"])).astype(np.float32)


def load_synthetic_codes(fold: str, basis: dict) -> tuple[np.ndarray, np.ndarray]:
    cache_file = CACHE / f"{fold}_codes.npz"
    if cache_file.exists():
        cached = np.load(cache_file, allow_pickle=False)
        return cached["x"], cached["y"]
    xs, ys = [], []
    for label, cls in ((1, "FALL"), (0, "NON_FALL")):
        x = np.load(SYNTH / fold / cls / "generated_X.npz", allow_pickle=False)["X"]
        xs.append(to_code(x, basis))
        ys.append(np.full(len(x), label, dtype=np.int8))
        del x
    x_codes = np.concatenate(xs)
    y_codes = np.concatenate(ys)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache_file, x=x_codes, y=y_codes)
    return x_codes, y_codes


class FrameConvNet(nn.Module):
    """Small temporal CNN over 32 latent frames x 32 code dimensions."""

    def __init__(self, n_frames: int = 32, n_dims: int = 32, width: int = 64) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(n_dims, width, kernel_size=3, padding=1),
            nn.BatchNorm1d(width),
            nn.ReLU(),
            nn.Conv1d(width, width, kernel_size=3, padding=1),
            nn.BatchNorm1d(width),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
            nn.Flatten(),
            nn.Linear(width, 2),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # (b, dims, frames)
        return self.net(x)


def train_model(
    train_x: np.ndarray,
    train_y: np.ndarray,
    epochs: int,
    seed: int,
    batch_size: int = 64,
    lr: float = 1e-3,
) -> tuple[nn.Module, dict]:
    torch.manual_seed(seed)
    np.random.seed(seed)

    mean = train_x.mean(axis=(0, 1), keepdims=True)
    std = train_x.std(axis=(0, 1), keepdims=True) + 1e-6
    xt = torch.from_numpy(((train_x - mean) / std).astype(np.float32)).transpose(1, 2)  # (n, dims, frames)
    yt = torch.from_numpy(train_y.astype(np.int64))

    counts = np.bincount(train_y, minlength=2).astype(np.float64)
    weights = torch.tensor((counts.sum() / (2 * np.maximum(counts, 1))), dtype=torch.float32)

    model = FrameConvNet(n_frames=xt.shape[2], n_dims=xt.shape[1])
    optimiser = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss(weight=weights)

    n = len(xt)
    generator = torch.Generator().manual_seed(seed)
    model.train()
    for _ in range(epochs):
        order = torch.randperm(n, generator=generator)
        for start in range(0, n, batch_size):
            index = order[start : start + batch_size]
            optimiser.zero_grad()
            loss = criterion(model(xt[index]), yt[index])
            loss.backward()
            optimiser.step()
    model.eval()
    return model, {"mean": mean, "std": std, "class_weights": weights.tolist(), "n_train": int(n)}


@torch.no_grad()
def predict(model: nn.Module, x: np.ndarray, norm: dict) -> np.ndarray:
    xt = torch.from_numpy(((x - norm["mean"]) / norm["std"]).astype(np.float32)).transpose(1, 2)
    return torch.softmax(model(xt), dim=1).numpy()[:, 1]


def metrics(y_true: np.ndarray, score: np.ndarray, threshold: float = 0.5) -> dict:
    from sklearn.metrics import confusion_matrix, roc_auc_score

    pred = (score >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    recall = tp / max(tp + fn, 1)
    specificity = tn / max(tn + fp, 1)
    precision = tp / max(tp + fp, 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-12)
    return {
        "n_test": int(len(y_true)),
        "n_fall": int(y_true.sum()),
        "accuracy": float((tp + tn) / max(len(y_true), 1)),
        "balanced_accuracy": float((recall + specificity) / 2),
        "recall": float(recall),
        "specificity": float(specificity),
        "precision": float(precision),
        "f1": float(f1),
        "auroc": float(roc_auc_score(y_true, score)) if len(np.unique(y_true)) > 1 else float("nan"),
    }


def run(real: dict, configs: tuple[str, ...], epochs: int, subjects: list[int] | None = None) -> dict:
    available = sorted(set(int(s) for s in real["subject"]))
    subjects = [s for s in (subjects or available) if s in available]
    if not subjects:
        raise SystemExit(f"none of the requested subjects are in the real data ({available})")
    rows = []
    for subject in subjects:
        fold = f"Fold_{subject:02d}"
        basis = load_basis(fold)
        train_mask = real["subject"] != subject
        test_mask = ~train_mask
        real_train = to_code(real["X"][train_mask], basis)
        real_train_y = real["y"][train_mask]
        real_test = to_code(real["X"][test_mask], basis)
        real_test_y = real["y"][test_mask]

        synthetic = None
        for config in configs:
            if config == "synthetic" or config == "mixed":
                if synthetic is None:
                    synthetic = load_synthetic_codes(fold, basis)
            if config == "real":
                train_x, train_y = real_train, real_train_y
            elif config == "synthetic":
                train_x, train_y = synthetic
            else:
                train_x = np.concatenate([real_train, synthetic[0]])
                train_y = np.concatenate([real_train_y, synthetic[1]])

            model, norm = train_model(train_x, train_y, epochs=epochs, seed=subject)
            score = predict(model, real_test, norm)
            result = metrics(real_test_y, score)
            result.update(
                {"fold": fold, "config": config, "n_train": norm["n_train"], "positive_rate_train": float(train_y.mean())}
            )
            rows.append(result)
            print(
                f"{fold} {config:9s} n_train {result['n_train']:5d} | "
                f"bal-acc {result['balanced_accuracy']:.3f} F1 {result['f1']:.3f} AUROC {result['auroc']:.3f}"
            )
    return {"rows": rows, "epochs": epochs, "configs": list(configs)}


def summarise(payload: dict) -> dict:
    per_config = {}
    for config in payload["configs"]:
        rows = [r for r in payload["rows"] if r["config"] == config]
        per_config[config] = {
            key: {
                "mean": float(np.mean([r[key] for r in rows])),
                "std": float(np.std([r[key] for r in rows])),
                "per_fold": [r[key] for r in rows],
            }
            for key in ("accuracy", "balanced_accuracy", "recall", "specificity", "precision", "f1", "auroc")
        }
        per_config[config]["n_train_mean"] = float(np.mean([r["n_train"] for r in rows]))
    return per_config


def write_reports(payload: dict, out_dir: Path, label: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = summarise(payload)
    (out_dir / "summary.json").write_text(
        json.dumps({"label": label, "epochs": payload["epochs"], "summary": summary, "rows": payload["rows"]}, indent=2),
        encoding="utf-8",
    )
    lines = [
        f"# Augmented classification - {label}",
        "",
        f"Epochs per model: {payload['epochs']}. LOSO over subjects, test on real windows of the held-out subject.",
        "",
        "| Config | n train (mean) | accuracy | balanced acc. | recall | specificity | precision | F1 | AUROC |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for config, stats in summary.items():
        lines.append(
            f"| {config} | {stats['n_train_mean']:.0f} | "
            f"{stats['accuracy']['mean']:.3f} ± {stats['accuracy']['std']:.3f} | "
            f"{stats['balanced_accuracy']['mean']:.3f} ± {stats['balanced_accuracy']['std']:.3f} | "
            f"{stats['recall']['mean']:.3f} | {stats['specificity']['mean']:.3f} | "
            f"{stats['precision']['mean']:.3f} | {stats['f1']['mean']:.3f} ± {stats['f1']['std']:.3f} | "
            f"{stats['auroc']['mean']:.3f} |"
        )
    lines += ["", "## Per fold", "", "| Fold | Config | n train | bal-acc | F1 | AUROC |", "|---|---|---|---|---|---|"]
    for row in payload["rows"]:
        lines.append(
            f"| {row['fold']} | {row['config']} | {row['n_train']} | "
            f"{row['balanced_accuracy']:.3f} | {row['f1']:.3f} | {row['auroc']:.3f} |"
        )
    (out_dir / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote {out_dir / 'RESULTS.md'}")


def smoke_input() -> dict:
    """Random arrays with the right schema, only to exercise the code paths."""
    rng = np.random.default_rng(0)
    n = 120
    return {
        "X": rng.normal(size=(n, N_FRAMES, N_FEATURES)).astype(np.float32),
        "y": np.tile(np.array([1, 0]), n // 2).astype(np.int8),
        "subject": np.repeat(np.arange(1, 11), n // 10).astype(np.int16),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--real-npz", type=Path, help="npz with X (N,32,1137), y, subject")
    parser.add_argument("--smoke", action="store_true", help="plumbing test with random arrays")
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--configs", nargs="+", default=list(CONFIGS), choices=list(CONFIGS))
    parser.add_argument("--subjects", nargs="+", type=int, help="only evaluate these held-out subjects (default: all)")
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()

    started = time.time()
    if args.smoke:
        real = smoke_input()
        label = "SMOKE TEST (random arrays, results meaningless)"
        args.epochs = min(args.epochs, 3)
        print("SMOKE MODE: random arrays, only the plumbing is being tested.")
    elif args.real_npz:
        archive = np.load(args.real_npz, allow_pickle=False)
        for key in ("X", "y", "subject"):
            if key not in archive.files:
                raise SystemExit(f"{args.real_npz} is missing '{key}'")
        real = {key: archive[key] for key in ("X", "y", "subject")}
        if real["X"].shape[1:] != (N_FRAMES, N_FEATURES):
            raise SystemExit(f"X must be (N, {N_FRAMES}, {N_FEATURES}), got {real['X'].shape}")
        label = str(args.real_npz)
    else:
        parser.error("give --real-npz PATH or --smoke")

    payload = run(real, tuple(args.configs), args.epochs, args.subjects)
    payload["runtime_seconds"] = round(time.time() - started, 1)
    write_reports(payload, args.out, label)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
