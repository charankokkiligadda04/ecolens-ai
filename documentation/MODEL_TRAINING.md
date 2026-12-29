# Model Training and Evaluation

The training and evaluation framework lives in `backend/ml/`. It records real
metadata and metrics only. When `ultralytics` is missing, the scripts exit with
status 2 and a clear message instead of inventing results.

## Setup

```bash
pip install ultralytics
# Optional but recommended for GPU training: install the PyTorch build for your CUDA version.
```

Set `YOLO_MODEL_PATH` in `backend/.env` to a trained weights file to enable local
inference in the backend. The backend fuses local YOLO detections with Roboflow
and VLM results and deduplicates overlapping boxes with IoU suppression.

## 1. Prepare and split the dataset

Use your own labelled images (see [DATASET.md](DATASET.md)) or build the public
TACO baseline subset:

```bash
cd backend
python -m ml.taco_dataset --out data/taco_baseline --cache data/.cache/taco --seed 42
```

This creates `data/taco_baseline/split/data.yaml` plus a manifest.

## 2. Configure hyperparameters

- `backend/ml/config.json`: full experiment defaults (`yolo11n-seg.pt`, 100 epochs, 640px).
- `backend/ml/config.baseline.json`: small CPU baseline (`yolo11n.pt`, 8 epochs, 320px, batch 16, workers 0, seed 42).

To train a segmentation model, provide polygon labels and use the segmentation config.

## 3. Validate only (dry run)

```bash
cd backend
python -m ml.train --data data/taco_baseline/split --config ml/config.baseline.json --dry-run
```

## 4. Train

```bash
cd backend
python -m ml.train --data data/taco_baseline/split --config ml/config.baseline.json --output-dir runs/ecolens
```

The run directory gets `experiment.json` with git commit, Python/platform
versions, full config, dataset validation summary, and final metrics.

## 5. Evaluate on the test split

```bash
cd backend
python -m ml.evaluate --model runs/ecolens/run-XXXX/weights/best.pt \
  --images data/taco_baseline/split/images/test \
  --labels data/taco_baseline/split/labels/test \
  --conf 0.25 --imgsz 320 \
  --output ../reports/cv_baseline_eval.json \
  --markdown ../reports/cv_baseline_report.md \
  --experiment runs/ecolens/run-XXXX/experiment.json
```

`ml.evaluate` runs one warm-up inference before timing, then reports precision,
recall, F1, per-class AP50 and counts, mAP@0.5, mAP@0.5:0.95, confusion matrix,
latency (mean/median/p95/max), and model size. Metrics are implemented in
`ml/metrics.py` and covered by unit tests.

### Measured baseline in this workspace

The commands above were run on CPU with 97 TACO-derived images (68/15/14 split).
The result was mAP@0.5 = 0.0589, mAP@0.5:0.95 = 0.0462, precision = 0.1157,
recall = 0.3415, F1 = 0.1728, warm mean latency = 118.5 ms. Full tables and
limits are in [EVALUATION.md](EVALUATION.md) and `reports/cv_baseline_report.md`.
The low score is expected for 68 training images and 8 epochs; it is a
reproducible baseline, not a production-ready detector.

## 6. Benchmark baseline vs candidate

Use the same test set and the same ground-truth file for both systems:

```bash
cd backend
python -m ml.benchmark --gt test_gt.json \
  --baseline roboflow_preds.json --candidate yolo_preds.json \
  --baseline-name roboflow --candidate-name yolo_seg \
  --output ../reports/model_benchmark.json
```

Prediction and ground-truth JSON schema:

```json
[{"image_id": "img_001", "class_id": 0, "bbox": [x1, y1, x2, y2], "confidence": 0.92}]
```

## Notes on calibration

`CONFIDENCE_TEMPERATURE` applies temperature scaling on the log-odds of reported
confidence. The default is `1.0`, which changes nothing. To fit a value, collect
labelled validation predictions, then choose the temperature that minimises
negative log-likelihood. Do not claim calibration gains without that fit.
