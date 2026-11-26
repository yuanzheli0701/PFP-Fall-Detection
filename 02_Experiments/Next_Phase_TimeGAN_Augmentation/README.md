# Next Phase - TimeGAN Synthetic Augmentation

This folder holds the imported **Notebook 02 (TimeGAN generation)** output that arrived as
`02_TimeGAN_Generation (1).zip` (5.36 GB archive, extracted 2026-11-25). It is the synthetic
data meant for the next experiment: augmentation of the fall/no-fall classifiers.

## What was imported

| Path | Contents |
|---|---|
| `data_synthetic/Fold_01` ... `Fold_10` | One folder per LOSO fold, each with `FALL/` and `NON_FALL/` |
| `data_synthetic/Fold_*/<CLASS>/generated_X.npz` | Synthetic samples, `X` = `(n_synthetic, 32, 1137)` float32 |
| `data_synthetic/Fold_*/<CLASS>/generator_meta.json` | Generator config, LOSO subjects, checksums, diagnostics |
| `data_synthetic/Fold_*/<CLASS>/preprocessing.npz` | The real-data basis: kept mask, mean, 32 PCA components, MinMax box |
| `data_synthetic/Fold_*/<CLASS>/synthetic_metadata.csv` | One row per synthetic sample |
| `data_synthetic/Fold_*/<CLASS>/training_history.csv` | TimeGAN loss curves |
| `data_synthetic/Fold_*/<CLASS>/pca_real_vs_synthetic.png` | Generator's own PCA sanity plot |
| `data_synthetic/generation_summary.{json,csv}` | 20/20 generators, config, per-generator metrics |
| `data_synthetic/validation_report.txt` | Notebook 02 gate report |
| `data_synthetic/next_step_decision.json` | Gate decision: `proceed: true` |
| `data_synthetic/discrepancy_analysis.json` | Falls_Only vs All_ADLs array comparison |
| `code/validate_timegan_output.py` | Independent QA of the imported archive |
| `code/make_timegan_figure.py` | QA summary figure |
| `code/train_augmented_classifier.py` | Notebook 03 equivalent: real / mixed / synthetic LOSO comparison |
| `code/check_rebuild_alignment.py` | Acceptance test for a rebuild of the real arrays |
| `results/` | Validation JSON, Markdown report, comparison outputs |
| `figures/` | QA summary figure |

The archive's top-level `02_TimeGAN_Generation/` wrapper directory was stripped on import; file
contents and the internal `Fold_xx/<CLASS>/` layout are unchanged.

## Facts about the data

- **10 LOSO folds**, one held-out subject each (Fold_01 -> subject 1 ... Fold_10 -> subject 10).
- **20 generators** (FALL and NON_FALL per fold), all `completed` and `verified`.
- **45,630 synthetic samples** in total, `multiplier = 5` on the real training samples.
- Class source: FALL generators trained on `Falls_Only`, NON_FALL generators on `All_ADLs`.
  Real-data warning carried from Notebook 01: classification must use All_ADLs falls.
- Per-sample shape **32 frames x 1137 features**; the generator works on a 32-component PCA of the
  signed-log features (signed-log explained variance ~0.966).
- Class imbalance after generation: ~445 FALL vs ~4,000 NON_FALL per fold (about 1:9).

### Value space (important)

`generated_X.npz` stores values in the **raw** feature space, while `preprocessing.npz`
(`mean`, `components`, `zmin`, `zmax`, `kept`) lives in the **signed-log** space
`sign(x) * log1p(|x|)`. Projecting the saved arrays through the stored basis only reconstructs them
after applying that transform first (residual ~1e-8). Verified in `validate_timegan_output.py`;
any downstream script must apply the same transform before projecting onto the PCA basis.

Constant features (the ones dropped by `kept == False`) were refilled with `const_value` from
`preprocessing.npz`; they carry no information and match exactly.

## Reproduce the validation

```powershell
cd 02_Experiments\Next_Phase_TimeGAN_Augmentation
D:\Anaconda\python.exe code\validate_timegan_output.py
D:\Anaconda\python.exe code\make_timegan_figure.py
```

Writes `results/timegan_validation.json`, `results/timegan_validation_report.md` and
`figures/timegan_quality_summary.png`. Exit code 1 means at least one check failed.

## First validation result (2026-11-25)

- **0 failed checks** over 20 generators (integrity, checksums, metadata, subspace, diversity,
  duplication, temporal smoothness, value range); runtime 245 s.
- Every saved array is an exact inverse transform of the stored 32-component code
  (max residual ~9e-8), all latent codes are inside the generator's MinMax box, and no
  duplicate samples appear in the 300-sample audits.
- Per-generator summary statistics (n, PCA explained variance, mean alignment, diversity,
  frame correlation, joint-epoch count): see the generated table in
  `results/timegan_validation_report.md`.
- Synthetic-only LOSO proxy scores **1.000 balanced accuracy / 1.000 AUROC** on every fold.
  **Do not read that as evidence of useful synthetic fall data**: the two classes come from
  different source recordings (FALL from `Falls_Only`, NON_FALL from `All_ADLs`), so the
  classifier can separate the recording domain instead of fall dynamics. This confound is
  exactly why the real-data comparison below is still required.

![TimeGAN QA summary](figures/timegan_quality_summary.png)

## Downstream experiment harness (ready, waiting for real arrays)

`code/train_augmented_classifier.py` is the Notebook 03 equivalent. For each held-out subject it
trains three configurations and scores them on that subject's **real** windows:

| Config | Training set |
|---|---|
| `real` | real windows of the nine training subjects |
| `mixed` | the same real windows + the fold's synthetic windows |
| `synthetic` | the fold's synthetic windows only |

Every sample is first mapped into the generator's own space: aligned signed-log features projected
through the fold's `FALL` PCA basis and min-max scaled with that generator's `zmin`/`zmax`
(843 kept features, 32 components, `(n, 32, 32)` codes). A small temporal CNN then classifies them.
Real and synthetic samples therefore share one coordinate system, and the FALL basis is used for
both classes.

```powershell
D:\Anaconda\python.exe code\train_augmented_classifier.py --real-npz path\to\real_windows.npz
D:\Anaconda\python.exe code\train_augmented_classifier.py --smoke      # plumbing only
```

Expected input: an `.npz` with `X (N, 32, 1137) float32` in raw feature space, `y` (1 = fall),
`subject` (1..10). Output goes to `results/augmented_comparison/` (`summary.json`, `RESULTS.md`).
The three configurations were smoke-tested end to end on random arrays; the numbers from a smoke
run are meaningless by construction.

## Still missing for the downstream experiment

The zip contains the generators only. To train or evaluate the augmented classifiers we still need
the real arrays, and the archive does not include them:

- `All_ADLs` real array, `(1014, 32, 1137)` float32 (fall + ADL windows, real).
- `Falls_Only` real array, `(99, 32, 1137)` float32.
- `folds_summary.json` (fold -> held-out subject -> real sample indices) and the array's
  `train_index` / `fall_correspondence.csv` side files referenced by `generator_meta.json`.

### Rebuilding them from the QUIDA CSVs: what is still needed

The 1137-dimensional feature definition lives in the Notebook 01 extractor
(`explore_real_datasets.py`). Without it a rebuild is guesswork, because the layout is not
documented anywhere in the archive. What the imported files do reveal about it:

- 1137 features per frame = **3 leading columns + 162 blocks of 7**, where the value at offset 5 of
  every block (feature index 8, 15, 22, ...) is exactly zero in both classes.
- Dropping those 162 constant slots gives **975 = 3 + 162 x 6**, the `NON_FALL` kept count.
- The `FALL` generators additionally drop 132 features that are constant across the fall windows.

So a rebuild must produce that exact layout. Once a candidate rebuild exists, check it with

```powershell
D:\Anaconda\python.exe code\check_rebuild_alignment.py --fall-npz path\to\falls_only_rebuilt.npz
```

The check projects the rebuilt windows onto the generator's fitted subspace: **ALIGNED** (relative
residual < 1e-4) means the feature definition matches and the arrays can be mixed with the
synthetic data; **NOT ALIGNED** means the definitions differ and the generators would have to be
refitted. `--self-test` demonstrates that the test separates generator output (1.6e-8) from a
feature-shuffled control (0.99).

Still missing without the extractor: the feature definition itself. Without the real arrays, only
the synthetic-side QA can run.
