#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Independent QA for the imported TimeGAN generation output (Notebook 02 archive).

Checks, per fold and per class generator:
  * file/metadata integrity (shape, dtype, byte size, sha256, CSV row count)
  * consistency with the stored preprocessing basis: the saved arrays are in raw
    feature space, the stored PCA basis lives in signed-log space, so the
    subspace check applies ``sign(x) * log1p(|x|)`` first (verified empirically:
    residual ~1e-8, i.e. the saved samples are an exact inverse transform of the
    generator's 32-component code)
  * diversity / duplication / temporal smoothness / value range
and then runs a cross-fold class-separability proxy that needs no real arrays.

Writes results/timegan_validation.json and results/timegan_validation_report.md.
Exit code is 1 when any check fails.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data_synthetic"
RESULTS = ROOT / "results"
FAILURES: list[str] = []
WARNINGS: list[str] = []

SEED = 42
N_DIVERSITY = 300
N_SEPARABILITY = 400
SEPARABILITY_PCA = 64


def check(condition: bool, message: str) -> bool:
    ok = bool(condition)
    if not ok:
        FAILURES.append(message)
    print(("PASS  " if ok else "FAIL  ") + message)
    return ok


def warn(condition: bool, message: str) -> None:
    if not condition:
        WARNINGS.append(message)
    print(("PASS  " if condition else "WARN  ") + message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def md5_rows(x: np.ndarray) -> list[str]:
    return [hashlib.md5(row.tobytes()).hexdigest() for row in x]


def signed_log(x: np.ndarray) -> np.ndarray:
    """The transform the generators were fitted on: sign(x) * log1p(|x|)."""
    return np.sign(x) * np.log1p(np.abs(x))


def nearest_neighbour_distance(x: np.ndarray) -> float:
    """Median distance from every sample to its nearest other sample."""
    flat = x.reshape(len(x), -1).astype(np.float64)
    sq = (flat ** 2).sum(axis=1)
    d2 = sq[:, None] + sq[None, :] - 2.0 * flat @ flat.T
    np.fill_diagonal(d2, np.inf)
    return float(np.median(np.sqrt(np.maximum(d2, 0.0).min(axis=1))))


def frame_correlation(x: np.ndarray) -> float:
    """Mean Pearson correlation between consecutive frames, over all features."""
    values = []
    for sample in x:
        a = sample[:-1].ravel()
        b = sample[1:].ravel()
        if a.std() == 0 or b.std() == 0:
            continue
        values.append(float(np.corrcoef(a, b)[0, 1]))
    return float(np.mean(values)) if values else float("nan")


def descriptor(x: np.ndarray) -> np.ndarray:
    """Cheap per-sample descriptor: temporal mean and std of every feature."""
    return np.concatenate([x.mean(axis=1), x.std(axis=1)], axis=1)


def separator_proxy(samples: dict[tuple[str, str], np.ndarray]) -> dict:
    """Leave-one-generator-fold-out logistic regression on synthetic data only.

    Every fold has its own PCA basis, so descriptors live in the shared
    decoded feature space. The score measures whether class structure survives
    across generator folds; it is a proxy, not a real-data accuracy.

    Projection is done with a plain covariance eigendecomposition on purpose:
    sklearn's PCA was measured to stall for many minutes on this machine, while
    the same BLAS work takes seconds through numpy.
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, roc_auc_score

    folds = sorted({fold for fold, _ in samples})
    rows = []
    for held_out in folds:
        train_folds = [f for f in folds if f != held_out]
        train_x = np.concatenate([samples[(f, c)] for f in train_folds for c in ("FALL", "NON_FALL")])
        train_y = np.concatenate(
            [
                np.full(len(samples[(f, c)]), 1 if c == "FALL" else 0, dtype=np.int8)
                for f in train_folds
                for c in ("FALL", "NON_FALL")
            ]
        )
        test_x = np.concatenate([samples[(held_out, "FALL")], samples[(held_out, "NON_FALL")]])
        test_y = np.concatenate(
            [np.ones(len(samples[(held_out, "FALL")])), np.zeros(len(samples[(held_out, "NON_FALL")]))]
        ).astype(np.int8)

        mu = train_x.mean(axis=0)
        sd = train_x.std(axis=0)
        sd[sd == 0] = 1.0
        train_z = (train_x - mu) / sd
        test_z = (test_x - mu) / sd
        covariance = (train_z.T @ train_z) / max(len(train_z) - 1, 1)
        eigenvalues, eigenvectors = np.linalg.eigh(covariance)
        order = np.argsort(eigenvalues)[::-1][: min(SEPARABILITY_PCA, train_z.shape[1])]
        basis = eigenvectors[:, order]
        train_z = train_z @ basis
        test_z = test_z @ basis

        model = LogisticRegression(max_iter=3000, class_weight="balanced").fit(train_z, train_y)
        pred = model.predict(test_z)
        score = model.predict_proba(test_z)[:, 1]
        rows.append(
            {
                "held_out_fold": held_out,
                "n_train": int(len(train_y)),
                "n_test": int(len(test_y)),
                "accuracy": float(accuracy_score(test_y, pred)),
                "balanced_accuracy": float(balanced_accuracy_score(test_y, pred)),
                "f1": float(f1_score(test_y, pred)),
                "auroc": float(roc_auc_score(test_y, score)),
            }
        )
        print(
            f"      proxy {held_out}: acc {rows[-1]['accuracy']:.3f} "
            f"bal-acc {rows[-1]['balanced_accuracy']:.3f} "
            f"F1 {rows[-1]['f1']:.3f} AUROC {rows[-1]['auroc']:.3f}"
        )

    return {
        "protocol": "leave-one-generator-fold-out, synthetic only, temporal mean/std descriptor",
        "warning": (
            "proxy for class structure of the synthetic data; NOT a real-data accuracy. "
            "Read it with care: the two classes are generated from different source sets "
            "(FALL from Falls_Only, NON_FALL from All_ADLs), so a high score can reflect the "
            "recording-domain difference rather than fall dynamics."
        ),
        "folds": rows,
        "mean": {
            key: float(np.mean([row[key] for row in rows]))
            for key in ("accuracy", "balanced_accuracy", "f1", "auroc")
        },
    }


def main() -> int:
    started = time.time()
    RESULTS.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    summary = json.loads((DATA / "generation_summary.json").read_text(encoding="utf-8"))
    decision = json.loads((DATA / "next_step_decision.json").read_text(encoding="utf-8"))
    generation_csv = (DATA / "generation_summary.csv").read_text(encoding="utf-8").splitlines()
    folds = sorted({entry["fold_id"] for entry in summary["generators"]})

    print("== Archive ==")
    check(summary["n_folds"] == 10, "generation_summary.json declares 10 folds")
    check(len(folds) == 10, f"10 fold directories are described ({len(folds)} found)")
    check(summary["generators_verified"] == 20, "20/20 generators verified in the summary")
    check(decision["proceed"] is True, "next_step_decision.json: proceed is true")
    check(not decision["failed_generators"], "no failed generators in the decision file")
    check(not decision["validation_failures"], "no validation failures in the decision file")
    check(len(generation_csv) - 1 == 20, "generation_summary.csv lists a row per generator")
    total_synthetic = sum(entry["n_synthetic"] for entry in summary["generators"])
    check(
        total_synthetic == summary["total_synthetic_samples"],
        f"total synthetic samples match ({total_synthetic:,})",
    )
    for extra in ("validation_report.txt", "discrepancy_analysis.json", "generation_summary.csv"):
        check((DATA / extra).exists(), f"archive file {extra} was imported")

    per_generator: list[dict] = []
    separability_samples: dict[tuple[str, str], np.ndarray] = {}

    for entry in summary["generators"]:
        fold = entry["fold_id"]
        cls = entry["class_label"]
        folder = DATA / fold / cls
        print(f"\n== {fold} / {cls} ==")
        value_file = folder / "generated_X.npz"
        meta_file = folder / "generator_meta.json"
        prep_file = folder / "preprocessing.npz"
        meta_csv = folder / "synthetic_metadata.csv"
        for required in (value_file, meta_file, prep_file, meta_csv):
            check(required.exists(), f"{required.name} exists")

        gen_meta = json.loads(meta_file.read_text(encoding="utf-8"))
        prep = np.load(prep_file, allow_pickle=False)
        raw = np.load(value_file, allow_pickle=False)
        check("X" in raw.files, f"{value_file.name} contains array 'X'")
        x = raw["X"]

        check(x.shape == tuple(gen_meta["generated_shape"]), f"shape matches metadata {x.shape}")
        check(x.dtype == np.float32, f"dtype is float32 ({x.dtype})")
        check(int(x.shape[0]) == int(entry["n_synthetic"]), f"sample count matches summary ({x.shape[0]:,})")
        check(bool(np.isfinite(x).all()), "all values are finite")
        check(value_file.stat().st_size == int(gen_meta["generated_X_bytes"]), "byte size matches generator_meta.json")
        if "--no-hash" not in sys.argv:
            digest = sha256(value_file)
            check(digest == gen_meta["generated_X_sha256"], f"sha256 matches generator_meta.json ({digest[:12]}...)")

        n_rows = sum(1 for _ in meta_csv.open(encoding="utf-8")) - 1
        check(n_rows == int(entry["n_synthetic"]), f"synthetic_metadata.csv has {n_rows:,} rows")

        kept = prep["kept"]
        const_value = prep["const_value"]
        mean = prep["mean"]
        components = prep["components"]
        zmin, zmax = prep["zmin"], prep["zmax"]
        check(int(prep["n_features"]) == x.shape[2], f"{x.shape[2]} features match preprocessing.npz")
        check(int(prep["n_frames"]) == x.shape[1], f"{x.shape[1]} frames match preprocessing.npz")
        check(int(kept.sum()) == int(entry["features_kept"]), f"{int(kept.sum())} kept features match summary")
        check(int((~kept).sum()) == int(entry["features_dropped"]), "dropped features match summary")
        check(int(prep["n_fit_samples"]) == int(entry["n_real"]), "real training count matches summary")

        if (~kept).any():
            gap = np.abs(x[:, :, ~kept].astype(np.float64) - const_value[~kept]).max()
            check(gap < 1e-4, f"dropped constant features are filled from preprocessing.npz (max gap {gap:.1e})")

        # The stored PCA basis is in signed-log space; the saved arrays are raw.
        log_x = signed_log(x[:, :, kept].astype(np.float64))
        z = (log_x - mean) @ components.T
        recon = mean + z @ components
        resid = np.abs(recon - log_x)
        rel = float(resid.max() / max(np.abs(log_x - mean).max(), 1e-12))
        check(
            rel < 1e-4,
            f"samples are an exact inverse transform of the stored {components.shape[0]}-component code "
            f"(max residual {resid.max():.1e})",
        )
        inside = float(((z >= zmin) & (z <= zmax)).mean())
        warn(inside >= 0.95, f"latent codes inside the stored MinMax box for {inside:.1%} of values")

        feature_mean = log_x.mean(axis=(0, 1))
        feature_std = log_x.std(axis=(0, 1))
        mean_gap = float(np.median(np.abs(feature_mean - mean) / np.maximum(feature_std, 1e-9)))
        warn(mean_gap < 0.5, f"per-feature mean stays near the real training mean (median {mean_gap:.2f} std)")
        del z, recon, resid, log_x

        # Sample-level audits use all 1137 features so that FALL and NON_FALL descriptors
        # share one coordinate system (constant features are filled and carry no information).
        idx = np.sort(rng.choice(len(x), size=min(N_DIVERSITY, len(x)), replace=False))
        sample_log = signed_log(x[idx].astype(np.float64))
        nn = nearest_neighbour_distance(sample_log)
        nn_ratio = nn / (np.sqrt(x.shape[2]) * float(sample_log.std()))
        duplicates = len(sample_log) - len(set(md5_rows(sample_log)))
        check(duplicates == 0, f"no exact duplicate samples in the {len(sample_log)}-sample audit ({duplicates} found)")

        smooth = frame_correlation(sample_log)
        warn(smooth > 0.5, f"consecutive frames stay correlated (r={smooth:.3f})")

        extreme = float((np.abs(sample_log) > 10.0).mean())
        warn(extreme < 1e-4, f"almost no |signed-log| values beyond 10 ({(extreme * 100):.2f}% of audited values)")
        warn(nn_ratio > 0.02, f"sample diversity is non-degenerate (nn/scale {nn_ratio:.3f})")
        del sample_log

        sep_idx = np.sort(rng.choice(len(x), size=min(N_SEPARABILITY, len(x)), replace=False))
        separability_samples[(fold, cls)] = descriptor(signed_log(x[sep_idx].astype(np.float64)))

        per_generator.append(
            {
                "fold_id": fold,
                "class_label": cls,
                "n_synthetic": int(x.shape[0]),
                "n_real": int(entry["n_real"]),
                "shape": list(x.shape),
                "features_kept": int(kept.sum()),
                "pca_explained": float(entry["pca_explained"]),
                "latent_inside_range": inside,
                "mean_gap_std": mean_gap,
                "nn_distance_ratio": nn_ratio,
                "duplicates_in_audit": duplicates,
                "frame_correlation": smooth,
                "signed_log_extreme_fraction": extreme,
                "raw_min": float(x.min()),
                "raw_max": float(x.max()),
                "generator_latent_std_ratio": float(
                    gen_meta["diagnostics"].get("latent_std_ratio_syn_over_real_mean", float("nan"))
                ),
                "joint_epochs_run": int(gen_meta["phases"]["joint"]["epochs_run"]),
            }
        )

    print("\n== Cross-fold class separability (synthetic-only proxy) ==")
    proxy = separator_proxy(separability_samples)

    summary_block = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source_archive": "02_TimeGAN_Generation (1).zip (Notebook 02 output)",
        "n_generators": len(per_generator),
        "total_synthetic_samples": int(sum(g["n_synthetic"] for g in per_generator)),
        "failed_checks": len(FAILURES),
        "warnings": WARNINGS,
        "failures": FAILURES,
        "saved_space": "raw feature values; preprocessing.npz basis is sign(x)*log1p(|x|)",
        "generators": per_generator,
        "separability_proxy": proxy,
        "runtime_seconds": round(time.time() - started, 1),
    }
    (RESULTS / "timegan_validation.json").write_text(json.dumps(summary_block, indent=2), encoding="utf-8")
    write_markdown(summary_block)

    print(f"\nRuntime {summary_block['runtime_seconds']}s")
    print("RESULT:", "OK" if not FAILURES else f"{len(FAILURES)} FAILED CHECK(S)")
    return 0 if not FAILURES else 1


def write_markdown(block: dict) -> None:
    lines = [
        "# TimeGAN generation output - validation",
        "",
        f"Generated {block['generated_at']} from `{block['source_archive']}`.",
        "",
        f"- Generators inspected: **{block['n_generators']}**",
        f"- Synthetic samples: **{block['total_synthetic_samples']:,}**",
        f"- Failed checks: **{block['failed_checks']}**",
        f"- Runtime: {block['runtime_seconds']} s",
        "",
        f"Saved value space: {block['saved_space']}.",
        "",
        "## Per generator",
        "",
        "| Fold | Class | n | kept feat. | PCA expl. | latent in box | mean gap (std) | nn/scale | dup. | frame r | joint ep. |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for g in block["generators"]:
        lines.append(
            "| {fold_id} | {class_label} | {n_synthetic} | {features_kept} | {pca_explained:.4f} | "
            "{latent_inside_range:.1%} | {mean_gap_std:.3f} | {nn_distance_ratio:.3f} | "
            "{duplicates_in_audit} | {frame_correlation:.3f} | {joint_epochs_run} |".format(**g)
        )
    lines += [
        "",
        "## Cross-fold separability proxy",
        "",
        f"Protocol: {block['separability_proxy']['protocol']}.",
        "",
        "| Held-out fold | accuracy | balanced acc. | F1 | AUROC |",
        "|---|---|---|---|---|",
    ]
    for row in block["separability_proxy"]["folds"]:
        lines.append(
            f"| {row['held_out_fold']} | {row['accuracy']:.3f} | {row['balanced_accuracy']:.3f} | "
            f"{row['f1']:.3f} | {row['auroc']:.3f} |"
        )
    mean = block["separability_proxy"]["mean"]
    lines += [
        f"| **mean** | **{mean['accuracy']:.3f}** | **{mean['balanced_accuracy']:.3f}** | "
        f"**{mean['f1']:.3f}** | **{mean['auroc']:.3f}** |",
        "",
        f"> {block['separability_proxy']['warning']}",
        "",
    ]
    if block["warnings"]:
        lines += ["## Warnings", ""] + [f"- {item}" for item in block["warnings"]] + [""]
    if block["failures"]:
        lines += ["## Failures", ""] + [f"- {item}" for item in block["failures"]] + [""]
    (RESULTS / "timegan_validation_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
