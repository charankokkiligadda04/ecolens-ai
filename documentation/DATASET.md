# Dataset Preparation and Validation

EcoLens AI uses the YOLO detection/segmentation layout:

```text
dataset/
├── images/
│   ├── train/  *.jpg .png .webp
│   ├── val/
│   └── test/
├── labels/
│   ├── train/  *.txt
│   ├── val/
│   └── test/
└── data.yaml
```

YOLO label line (detection): `class_id x_center y_center width height` in `0..1`.
YOLO label line (segmentation): `class_id x1 y1 x2 y2 ...` in `0..1`.

Default 5 class ids used by `split_dataset`:
`0 biodegradable`, `1 recyclable`, `2 hazardous`, `3 electronic`, `4 residual`.

## Steps

1. Collect photos of waste items and mixed piles in different light and angles.
2. Label them with any YOLO-compatible tool (for example LabelImg, CVAT, or Roboflow export in YOLOv8 format).
3. Put images in `images/` and labels in `labels/` (flat layout is fine).
4. Validate annotations:

   ```python
   from pathlib import Path
   from ml.dataset import validate_yolo_dataset
   report = validate_yolo_dataset(Path("dataset"), num_classes=5)
   print(report["issues"], report["warnings"])
   ```

   Checks:
   - missing label files and orphan labels
   - malformed lines, odd polygon point counts
   - class ids outside the class list
   - coordinates outside `0..1`
   - empty labels (background images)
   - class imbalance warning (ratio > 10)
   - near-duplicate images (dHash distance <= 6) that must stay in one split

5. Create a leakage-free split:

   ```python
   from pathlib import Path
   from ml.dataset import split_dataset
   manifest = split_dataset(Path("dataset"), Path("dataset_split"), seed=42)
   assert manifest["leakage_check"]["passed"]
   ```

   The split groups exact duplicates (SHA-level same content) and near-duplicates (perceptual dHash) with union-find, shuffles groups with a fixed seed, and writes `data.yaml` and `split_manifest.json`.

## Limits

- The repository does not ship a labelled waste image dataset. You must supply one.
- No accuracy numbers are claimed here because no labelled test set was available in this workspace.
- dHash grouping catches small edits, crops, and web compression. It is not a guarantee against all near-duplicates.
