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

## Steps for your own images

1. Collect photos of waste items and mixed piles in different light and angles.
2. Label them with any YOLO-compatible tool (LabelImg, CVAT, or Roboflow YOLOv8 export).
3. Put images in `images/` and labels in `labels/` (flat layout is fine).
4. Validate annotations:

   ```python
   from pathlib import Path
   from ml.dataset import validate_yolo_dataset
   report = validate_yolo_dataset(Path("dataset"), num_classes=5)
   print(report["issues"], report["warnings"])
   ```

   Checks: missing labels and orphan labels, malformed lines, odd polygon point counts, class ids outside the list, coordinates outside `0..1`, empty labels, class imbalance (>10x), and near-duplicate images (dHash distance <= 6).
5. Create a leakage-free split:

   ```python
   from pathlib import Path
   from ml.dataset import split_dataset
   manifest = split_dataset(Path("dataset"), Path("dataset_split"), seed=42)
   assert manifest["leakage_check"]["passed"]
   ```

## Reproducible public baseline: TACO subset

`backend/ml/taco_dataset.py` builds a small, documented baseline dataset from
TACO (Trash Annotations in Context):
- Repository: `https://github.com/pedropro/TACO` (MIT license)
- Paper: `https://arxiv.org/abs/2003.06975`
- Annotation file: `https://raw.githubusercontent.com/pedropro/TACO/master/data/annotations.json`
  (SHA-256 recorded in the manifest)
- Images: downloaded from the Flickr URLs inside `annotations.json` (`img.tacodataset.org`)

Command:

```bash
cd backend
python -m ml.taco_dataset --out data/taco_baseline --cache data/.cache/taco \
  --seed 42 --max-per-class 40 --max-images 160
```

TACO has 60 fine-grained litter categories. The script maps each one to an
EcoLens bin (`TACO_TO_ECOLENS` in `backend/ml/taco_dataset.py`): clean rigid
containers and dry paper/cardboard to `recyclable`, food waste to
`biodegradable`, batteries to `electronic`, aerosols to `hazardous`, and
single-use, multi-layer, foam, soiled, and broken items to `residual`. Bounding
boxes become YOLO detection labels.

Actual result of the seed-42 run in this workspace:
- 97 images downloaded, 0 skipped; split into 68 train / 15 val / 14 test images.
- Leakage check: 0 groups in multiple splits (`passed: true`).
- Class annotation counts over the 97 images: biodegradable 8, recyclable 155,
  hazardous 10, electronic 2, residual 193.
- Manifest: `reports/cv_dataset_manifest.json` (source URLs, mapping, counts,
  split summary, SHA-256 of annotations).

Limit: TACO is imbalanced for the EcoLens bins. Electronical and hazardous
items are rare, and TACO images come from Flickr under their original licenses.
The generated images are not committed; run the command to recreate the dataset.

## Limits

- The generated TACO dataset lives in `backend/data/taco_baseline/` (ignored by Git).
- dHash grouping catches small edits, crops, and web compression. It is not a
  guarantee against all near-duplicates.
