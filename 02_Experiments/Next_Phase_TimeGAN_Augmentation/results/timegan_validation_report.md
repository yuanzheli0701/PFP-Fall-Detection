# TimeGAN generation output - validation

Generated 2026-11-25T19:14:31 from `02_TimeGAN_Generation (1).zip (Notebook 02 output)`.

- Generators inspected: **20**
- Synthetic samples: **45,630**
- Failed checks: **0**
- Runtime: 245.1 s

Saved value space: raw feature values; preprocessing.npz basis is sign(x)*log1p(|x|).

## Per generator

| Fold | Class | n | kept feat. | PCA expl. | latent in box | mean gap (std) | nn/scale | dup. | frame r | joint ep. |
|---|---|---|---|---|---|---|---|---|---|---|
| Fold_01 | FALL | 445 | 843 | 0.9654 | 100.0% | 0.058 | 2.063 | 0 | 0.925 | 374 |
| Fold_01 | NON_FALL | 3765 | 975 | 0.9670 | 100.0% | 0.085 | 3.262 | 0 | 0.825 | 263 |
| Fold_02 | FALL | 445 | 843 | 0.9654 | 100.0% | 0.038 | 2.024 | 0 | 0.907 | 475 |
| Fold_02 | NON_FALL | 4145 | 975 | 0.9667 | 100.0% | 0.124 | 2.741 | 0 | 0.887 | 211 |
| Fold_03 | FALL | 450 | 843 | 0.9661 | 100.0% | 0.043 | 1.658 | 0 | 0.920 | 470 |
| Fold_03 | NON_FALL | 4045 | 975 | 0.9669 | 100.0% | 0.230 | 2.738 | 0 | 0.876 | 284 |
| Fold_04 | FALL | 445 | 843 | 0.9659 | 100.0% | 0.112 | 2.179 | 0 | 0.890 | 361 |
| Fold_04 | NON_FALL | 4160 | 975 | 0.9669 | 100.0% | 0.142 | 2.804 | 0 | 0.843 | 240 |
| Fold_05 | FALL | 445 | 831 | 0.9665 | 100.0% | 0.049 | 1.911 | 0 | 0.894 | 573 |
| Fold_05 | NON_FALL | 4145 | 975 | 0.9669 | 100.0% | 0.180 | 3.077 | 0 | 0.869 | 262 |
| Fold_06 | FALL | 445 | 843 | 0.9659 | 100.0% | 0.047 | 2.430 | 0 | 0.863 | 437 |
| Fold_06 | NON_FALL | 4170 | 975 | 0.9667 | 100.0% | 0.043 | 2.915 | 0 | 0.866 | 162 |
| Fold_07 | FALL | 445 | 843 | 0.9662 | 100.0% | 0.061 | 1.922 | 0 | 0.933 | 402 |
| Fold_07 | NON_FALL | 4195 | 975 | 0.9670 | 100.0% | 0.217 | 2.645 | 0 | 0.901 | 211 |
| Fold_08 | FALL | 445 | 843 | 0.9660 | 100.0% | 0.104 | 2.291 | 0 | 0.890 | 592 |
| Fold_08 | NON_FALL | 4210 | 975 | 0.9667 | 100.0% | 0.113 | 2.834 | 0 | 0.885 | 342 |
| Fold_09 | FALL | 445 | 843 | 0.9667 | 100.0% | 0.071 | 1.873 | 0 | 0.918 | 367 |
| Fold_09 | NON_FALL | 4270 | 975 | 0.9672 | 100.0% | 0.120 | 2.971 | 0 | 0.868 | 251 |
| Fold_10 | FALL | 445 | 843 | 0.9660 | 100.0% | 0.029 | 2.113 | 0 | 0.925 | 386 |
| Fold_10 | NON_FALL | 4070 | 975 | 0.9666 | 100.0% | 0.177 | 2.675 | 0 | 0.900 | 205 |

## Cross-fold separability proxy

Protocol: leave-one-generator-fold-out, synthetic only, temporal mean/std descriptor.

| Held-out fold | accuracy | balanced acc. | F1 | AUROC |
|---|---|---|---|---|
| Fold_01 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_02 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_03 | 0.999 | 0.999 | 0.999 | 1.000 |
| Fold_04 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_05 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_06 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_07 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_08 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_09 | 1.000 | 1.000 | 1.000 | 1.000 |
| Fold_10 | 1.000 | 1.000 | 1.000 | 1.000 |
| **mean** | **1.000** | **1.000** | **1.000** | **1.000** |

> proxy for class structure of the synthetic data; NOT a real-data accuracy. Read it with care: the two classes are generated from different source sets (FALL from Falls_Only, NON_FALL from All_ADLs), so a high score can reflect the recording-domain difference rather than fall dynamics.
