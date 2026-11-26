# Data availability

This repository contains the raw QUIDA CSVs, the processed arrays, the results,
figures and reports for the fall-detection project.

## Raw data

- Location: `02_Experiments/Current_Phase_Data_Cleaning_and_Baselines/data_raw/`
- 10 subjects, 45 CSV files (accelerometer, radar, LiDAR, thermal infrared).
- Source: the QUIDA dataset, publicly available on the Open Science Framework:
  <https://osf.io/yjgdv/>
- Please check the OSF project for the dataset's terms of use and cite the
  QUIDA dataset paper when reusing it.

The OSF archive `03_Other/Project_Inputs/yjgdv-osfstorage-archive.zip` is not
committed: it is the compressed duplicate of `data_raw/` and its single file is
larger than GitHub's 100 MB limit.

## TimeGAN synthetic data (Notebook 02 import)

- Location: `02_Experiments/Next_Phase_TimeGAN_Augmentation/data_synthetic/`
- Source: `02_TimeGAN_Generation (1).zip` (5.36 GB), produced by the project's
  `02_timegan_generation.ipynb` on 2026-11-22 with a reference TimeGAN (TensorFlow 2.19 / Keras 3.10).
- Contents: 10 LOSO folds × {FALL, NON_FALL} = 20 verified generators, 45,630 synthetic samples of
  32 frames × 1137 features, each sample being an inverse transform of a 32-component PCA code of
  the generator's real training data.
- The generated arrays are **not redistributed** in git: they are 5.25 GB and are listed in
  `.gitignore`. Re-generate them with the Notebook 02 pipeline, or copy the folder wholesale.
- The real arrays the generators were fitted on (`All_ADLs`, `Falls_Only`, Notebook 01 output) are
  **not** part of this archive; see the phase README for the exact shapes and side files needed.

## Third-party literature

PDFs under `03_Other/Literature_And_Previous_Stage/Bibliographie_PDF/` are
publisher/arXiv copies of third-party papers and are not redistributed here.
The citation lists (`LISTE_ARTICLES.md`, `LISTE_COMPLEMENTS.md`,
`bibliographie.md`) are included.

## Running from this repository

The processed arrays in `data_processed/` are sufficient for:

```powershell
D:\Anaconda\python.exe code\verify_clean_dataset.py
D:\Anaconda\python.exe code\compare_four_models.py --protocol both
D:\Anaconda\python.exe code\report_four_models.py
D:\Anaconda\python.exe code\make_cleaning_figures.py --theme light
```

Rebuilding the processed arrays from scratch additionally uses
`code/build_clean_dataset.py --overwrite` on the included raw CSVs.
