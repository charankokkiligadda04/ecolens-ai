# Computer Vision Baseline Evaluation

Generated: 2026-12-29T10:15:16Z

- Model: `runs/detect/runs/ecolens/run-20261229-101123/weights/best.pt` (5462106 bytes)
- Test images: 14
- Confidence threshold: 0.25; input size: 320
- Latency (ms, warm): mean 118.498, median 105.288, p95 162.348, max 293.141

## Overall detection metrics

| Metric | Value |
| :--- | ---: |
| Predictions | 121 |
| Ground-truth boxes | 41 |
| TP / FP / FN (IoU 0.5) | 14 / 107 / 27 |
| Precision | 0.1157 |
| Recall | 0.3415 |
| F1 | 0.1728 |
| mAP50 | 0.0589 |
| mAP50-95 | 0.0462 |

## Class-wise results

| Class | GT boxes | Precision | Recall | F1 | AP50 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| biodegradable | 2 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| recyclable | 19 | 0.1182 | 0.6842 | 0.2016 | 0.2789 |
| hazardous | 3 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| electronic | 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| residual | 16 | 0.0909 | 0.0625 | 0.0741 | 0.0156 |
