# EcoLens ML framework

Reproducible training, validation, inference, and evaluation for waste detection
and instance segmentation.

| File | Purpose |
| :--- | :--- |
| `dataset.py` | YOLO annotation checks, dHash near-duplicate grouping, leakage-free train/val/test split |
| `metrics.py` | IoU, greedy matching, AP, mAP@0.5, mAP@0.5:0.95, per-class P/R/F1, confusion matrix, latency, model size |
| `train.py` | YOLO training CLI with dry-run validation and experiment metadata |
| `evaluate.py` | YOLO evaluation CLI on a labelled split |
| `benchmark.py` | Compare two systems on the same ground-truth file |
| `inference.py` | Single-image local YOLO inference helper |
| `config.json` | Default hyperparameters |

Read `documentation/DATASET.md`, `documentation/MODEL_TRAINING.md`, and
`documentation/RESEARCH.md` before running training.

Training needs `pip install ultralytics`. The backend service starts without it.
