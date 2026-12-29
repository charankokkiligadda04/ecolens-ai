# Model Training and Evaluation

The training and evaluation framework lives in `backend/ml/`. It records real
metadata and metrics only. When `ultralytics` is missing, the scripts exit with
status 2 and a clear message instead of inventing results.

## Manual configuration required

```bash
pip install ultralytics
# Optional but recommended for GPU training: install the PyTorch build for your CUDA version.
```

Set `YOLO_MODEL_PATH` in `backend/.env` to a trained weights file to enable local
inference in the backend. The backend fuses local YOLO detections with Roboflow
and VLM results, and deduplicates overlapping boxes with IoU suppression.

## 1. Prepare and split the dataset

See [DATASET.md](DATASET.md). Produce `dataset_split/data.yaml`.

## 2. Configure hyperparameters

Edit `backend/ml/config.json` (model, epochs, image size, batch, learning rate,
augmentations, seed). Defaults use `yolo11n-seg.pt` for instance segmentation.

## 3. Validate only (dry run)

```bash
cd backend
python -m ml.train --data ../dataset_split --config ml/config.json --dry-run
```

## 4. Train

```bash
cd backend
python -m ml.train --data ../dataset_split --config ml/config.json --output-dir runs/ecolens
```

The run directory gets `experiment.json` with git commit, Python/platform
versions, full config, dataset validation summary, and final metrics.

## 5. Evaluate on the test split

```bash
cd backend
python -m ml.evaluate --model runs/ecolens/run-XXXX/weights/best.pt \
  --images ../dataset_split/images/test --labels ../dataset_split/labels/test \
  --output ../reports/yolo_eval.json
```

Reported metrics: precision, recall, F1, per-class AP50 and counts, mAP@0.5,
mAP@0.5:0.95, confusion matrix, latency (mean/median/p95/max), and model size.
All metrics are implemented in `ml/metrics.py` and covered by unit tests.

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
