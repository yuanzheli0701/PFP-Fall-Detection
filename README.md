# PFP - Fall Detection with QUIDA

Four-modality fall detection (accelerometer, radar, LiDAR and thermal infrared) on the
QUIDA dataset, with leave-one-subject-out (LOSO) evaluation.

**Status:** data cleaning complete; independent QA passed; preliminary baselines complete;
TimeGAN synthetic data imported and validated (downstream augmentation test pending its real arrays).

## Folder map

| Folder | Purpose |
|---|---|
| `01_Reports_and_Presentation/` | Current report, English slide deck, speech script and previous versions |
| `02_Experiments/Current_Phase_Data_Cleaning_and_Baselines/` | Current experiment: code, raw data, processed arrays, results and figures |
| `02_Experiments/Next_Phase_TimeGAN_Augmentation/` | Imported TimeGAN generation output (10 LOSO folds × 2 classes), its QA and the next experiment |
| `03_Other/` | Project inputs, literature, previous-stage material, legacy scripts and build archives |

## Current status

- **2026-11-17 experiment:** paired ACC/RADAR × CNN/LSTM comparison, with mixed-subject
  shuffled stratified window-level five-fold evaluation (no subject/clip grouping) as the main
  experiment and LOSO as supplementary evaluation.
  See `02_Experiments/Current_Phase_Data_Cleaning_and_Baselines/FOUR_MODEL_PROTOCOL.md`.

- **130 fixed 10-second clips**: 99 fall / 31 no-fall.
- **396 four-second windows**: 99 fall / 297 no-fall.
- Independent QA: **130 / 130 checks passed** after the folder reorganization.
- The 2026-11-04 report and deck record the preliminary LOSO baselines:
  **1D-CNN F1 0.952** and **radar LSTM F1 0.946**.
- A post-move verification rerun on 2026-11-05 produced slightly different preliminary
  scores because the CPU training is not bitwise deterministic. See the experiment README.

- **2026-11-25 TimeGAN import:** the Notebook 02 `02_TimeGAN_Generation` archive was imported into
  `02_Experiments/Next_Phase_TimeGAN_Augmentation/data_synthetic/` (5.25 GB, 20 verified
  generators, **45,630 synthetic windows** of 32 frames × 1137 features, multiplier 5, signed-log +
  32-component PCA basis). Independent QA: see that folder's
  `results/timegan_validation_report.md`. The augmented-comparison harness
  (`code/train_augmented_classifier.py`) is written and smoke-tested, but the real arrays it needs
  (`All_ADLs` 1014 × 32 × 1137, `Falls_Only` 99 × 32 × 1137) were not part of the archive, and
  rebuilding them from the QUIDA CSVs still needs the Notebook 01 feature extractor.

## Main deliverables

- `01_Reports_and_Presentation/Current/QUIDA_Data_Cleaning_EN_WhiteBlue.pptx`
- `01_Reports_and_Presentation/Current/Data_Cleaning_Report_QUIDA_EN_2026-11-04.md`
- `01_Reports_and_Presentation/Current/QUIDA_Progress_Speech_Script_EN_CN_2026-11-05.pdf`

## Reproduce the current experiment

Run from the experiment directory:

```powershell
cd 02_Experiments\Current_Phase_Data_Cleaning_and_Baselines
D:\Anaconda\python.exe code\build_clean_dataset.py --overwrite
D:\Anaconda\python.exe code\verify_clean_dataset.py
D:\Anaconda\python.exe code\train_preliminary_baselines.py
D:\Anaconda\python.exe code\make_cleaning_figures.py --theme light
```

`data_raw/` is treated as read-only. Generated files go to `data_processed/`,
`results/` and `figures/` inside the current experiment folder.

