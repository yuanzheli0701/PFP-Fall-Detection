#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Acceptance test for a rebuilt real array: does it live in the generator's space?

The Notebook 02 generators were fitted on a 32-component PCA of signed-log
features of the real windows. If a rebuild of the real arrays (from the QUIDA
CSVs) reproduces the same 1137-dimensional feature definition, every rebuilt
window must fall inside that fitted subspace; a wrong feature definition gives a
large out-of-subspace residual.

Usage
-----
    python code/check_rebuild_alignment.py --fall-npz path\\falls_only.npz
    python code/check_rebuild_alignment.py --self-test

``--fall-npz`` expects ``X`` of shape ``(n, 32, 1137)`` in raw feature space
(the same space as ``generated_X.npz``), or ``.npy`` with that shape.
Exit code 0 = aligned, 1 = not aligned.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SYNTH = ROOT / "data_synthetic"
N_FRAMES = 32
N_FEATURES = 1137
TOLERANCE = 1e-4


def signed_log(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))


def alignment(x: np.ndarray, fold: str) -> dict:
    prep = np.load(SYNTH / fold / "FALL" / "preprocessing.npz", allow_pickle=False)
    kept = prep["kept"]
    mean = prep["mean"]
    components = prep["components"]
    log_kept = signed_log(x[:, :, kept].astype(np.float64))
    z = (log_kept - mean) @ components.T
    residual = log_kept - (mean + z @ components)
    spread = float(np.abs(log_kept - mean).max())
    return {
        "fold": fold,
        "n": int(len(x)),
        "max_residual": float(np.abs(residual).max()),
        "mean_residual": float(np.abs(residual).mean()),
        "relative_residual": float(np.abs(residual).max() / max(spread, 1e-12)),
        "variance_captured": float(
            1.0 - (residual ** 2).mean() / max(((log_kept - mean) ** 2).mean(), 1e-12)
        ),
    }


def report(name: str, results: list[dict]) -> bool:
    aligned = all(r["relative_residual"] < TOLERANCE for r in results)
    print(f"\n{name}: {'ALIGNED' if aligned else 'NOT ALIGNED'}")
    for r in results:
        print(
            f"  {r['fold']}: n={r['n']:4d} relative residual {r['relative_residual']:.2e} "
            f"(variance captured {r['variance_captured']:.6f})"
        )
    return aligned


def load(path: Path) -> np.ndarray:
    if path.suffix == ".npz":
        archive = np.load(path, allow_pickle=False)
        key = "X" if "X" in archive.files else archive.files[0]
        x = archive[key]
    else:
        x = np.load(path, allow_pickle=False)
    if x.ndim != 3 or x.shape[1:] != (N_FRAMES, N_FEATURES):
        raise SystemExit(f"expected (n, {N_FRAMES}, {N_FEATURES}), got {x.shape}")
    return x


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fall-npz", type=Path, help="rebuilt fall windows (n, 32, 1137)")
    parser.add_argument("--self-test", action="store_true", help="generator output passes, shuffled features fail")
    args = parser.parse_args()

    if args.self_test:
        ok = True
        x = np.load(SYNTH / "Fold_01" / "FALL" / "generated_X.npz", allow_pickle=False)["X"][:100]
        ok &= report("Self-test A: generator's own samples (must be ALIGNED)", [alignment(x, "Fold_01")])
        rng = np.random.default_rng(0)
        shuffled = x[:, :, rng.permutation(N_FEATURES)]
        ok &= not report("Self-test B: feature-shuffled control (must be NOT ALIGNED)", [alignment(shuffled, "Fold_01")])
        print("\nSELF-TEST:", "OK" if ok else "FAILED")
        return 0 if ok else 1

    if not args.fall_npz:
        parser.error("give --fall-npz PATH or --self-test")

    x = load(args.fall_npz)
    print(f"loaded {args.fall_npz} with shape {x.shape}")
    folds = sorted(p.name for p in SYNTH.glob("Fold_*") if p.is_dir())
    results = [alignment(x, fold) for fold in folds]
    aligned = report(f"Rebuilt real windows vs the {len(folds)} generator bases", results)
    print(
        "\nInterpretation: ALIGNED means the rebuild reproduces the exact feature definition the\n"
        "generators were fitted on, so real and synthetic samples can be mixed. NOT ALIGNED means\n"
        "the feature definition differs: the rebuilt arrays cannot be combined with this synthetic\n"
        "data, and the generators would have to be refitted on the corrected features."
    )
    return 0 if aligned else 1


if __name__ == "__main__":
    raise SystemExit(main())
