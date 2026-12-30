"""Build a reproducible EcoLens baseline dataset from TACO annotations.

Dataset: TACO (Trash Annotations in Context), https://github.com/pedropro/TACO
- Annotation file: data/annotations.json (downloaded from the repo, SHA-256 recorded)
- Images: hosted at img.tacodataset.org (Flickr URLs listed inside annotations.json)

TACO has 60 fine-grained litter categories. EcoLens predicts 5 disposal bins, so
this script maps each TACO category to one bin (see TACO_TO_ECOLENS). Annotations
become YOLO detection labels (class_id, x_center, y_center, width, height in 0..1).
A deterministic subset is sampled and split with leakage-free near-duplicate
grouping (`ml.dataset.split_dataset`, seed 42).

Usage:
    cd backend
    python -m ml.taco_dataset --out data/taco_baseline --seed 42 --max-per-class 40
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import random
import shutil
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.dataset import split_dataset, validate_yolo_dataset  # noqa: E402

TACO_ANNOTATIONS_URL = "https://raw.githubusercontent.com/pedropro/TACO/master/data/annotations.json"
TACO_REPO_URL = "https://github.com/pedropro/TACO"
TACO_PAPER_URL = "https://arxiv.org/abs/2003.06975"
CLASS_NAMES = ["biodegradable", "recyclable", "hazardous", "electronic", "residual"]

# Mapping from TACO category names to EcoLens bin class ids.
# Rule: clean rigid containers and dry paper/cardboard -> recyclable;
# single-use, multi-layer, soiled, foam, and sharp/broken items -> residual;
# batteries -> electronic; aerosols -> hazardous; food scraps -> biodegradable.
TACO_TO_ECOLENS: dict[str, list[str]] = {
    "bio": ["Food waste"],
    "recyclable": [
        "Aluminium foil",
        "Other plastic bottle",
        "Clear plastic bottle",
        "Glass bottle",
        "Glass jar",
        "Glass cup",
        "Food Can",
        "Drink can",
        "Plastic bottle cap",
        "Metal bottle cap",
        "Plastic lid",
        "Metal lid",
        "Pop tab",
        "Scrap metal",
        "Normal paper",
        "Magazine paper",
        "Paper bag",
        "Corrugated carton",
        "Other carton",
        "Drink carton",
        "Meal carton",
        "Egg carton",
        "Toilet tube",
        "Spread tub",
        "Tupperware",
        "Other plastic container",
    ],
    "hazardous": ["Aerosol"],
    "electronic": ["Battery"],
    "residual": [
        "Aluminium blister pack",
        "Carded blister pack",
        "Broken glass",
        "Pizza box",
        "Paper cup",
        "Disposable plastic cup",
        "Foam cup",
        "Other plastic cup",
        "Plastic film",
        "Six pack rings",
        "Garbage bag",
        "Other plastic wrapper",
        "Single-use carrier bag",
        "Polypropylene bag",
        "Crisp packet",
        "Tissues",
        "Wrapping paper",
        "Paper straw",
        "Plastic straw",
        "Plastic glooves",
        "Plastic utensils",
        "Rope & strings",
        "Shoe",
        "Squeezable tube",
        "Styrofoam piece",
        "Unlabeled litter",
        "Cigarette",
        "Plastified paper bag",
        "Disposable food container",
        "Foam food container",
        "Other plastic",
    ],
}

# Class ids match the order above; "bio" is class id 0 (biodegradable).
_CLASS_ID_ALIASES = {
    "bio": 0,
    "biodegradable": 0,
    "recyclable": 1,
    "hazardous": 2,
    "electronic": 3,
    "residual": 4,
}
CATEGORY_TO_CLASS: dict[str, int] = {
    name: _CLASS_ID_ALIASES[bucket]
    for bucket, names in TACO_TO_ECOLENS.items()
    for name in names
}


def _download(url: str, dest: Path, timeout: int = 60) -> bytes:
    if dest.exists() and dest.stat().st_size > 0:
        return dest.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "EcoLens-baseline/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return data


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_dataset(
    out_dir: Path,
    cache_dir: Path,
    seed: int = 42,
    max_per_class: int = 40,
    max_images: int = 160,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    min_image_side: int = 160,
) -> dict[str, Any]:
    out_dir = Path(out_dir)
    cache_dir = Path(cache_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    flat_images = out_dir / "flat" / "images"
    flat_labels = out_dir / "flat" / "labels"
    flat_images.mkdir(parents=True, exist_ok=True)
    flat_labels.mkdir(parents=True, exist_ok=True)

    ann_bytes = _download(TACO_ANNOTATIONS_URL, cache_dir / "annotations.json", timeout=120)
    ann_sha256 = _sha256_bytes(ann_bytes)
    taco = json.loads(ann_bytes.decode("utf-8"))

    categories = {int(c["id"]): c["name"] for c in taco["categories"]}
    cat_to_cls = {cid: CATEGORY_TO_CLASS[name] for cid, name in categories.items() if name in CATEGORY_TO_CLASS}
    unmapped = sorted({name for name in categories.values() if name not in CATEGORY_TO_CLASS})
    if unmapped:
        raise SystemExit(f"Unmapped TACO categories: {unmapped}")

    images_by_id = {int(img["id"]): img for img in taco["images"]}
    annotations_by_image: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for ann in taco["annotations"]:
        if int(ann.get("iscrowd", 0)) == 1:
            continue
        cid = int(ann["category_id"])
        if cid in cat_to_cls:
            annotations_by_image[int(ann["image_id"])].append(ann)

    # Candidate image ids per EcoLens class, sorted for deterministic sampling.
    candidates_by_class: dict[int, list[int]] = {i: [] for i in range(len(CLASS_NAMES))}
    for image_id in sorted(annotations_by_image):
        classes_here = {cat_to_cls[int(a["category_id"])] for a in annotations_by_image[image_id]}
        for cls_id in classes_here:
            candidates_by_class[cls_id].append(image_id)

    rng = random.Random(seed)
    selected: dict[int, set[int]] = {}
    for cls_id, ids in candidates_by_class.items():
        ids = list(ids)
        rng.shuffle(ids)
        selected[cls_id] = set(ids[:max_per_class])

    # Rare-class images are always kept; trim the largest classes if total exceeds max_images.
    union: set[int] = set().union(*selected.values()) if selected else set()
    if len(union) > max_images:
        priority = sorted(range(len(CLASS_NAMES)), key=lambda c: len(candidates_by_class[c]))
        keep: set[int] = set()
        for cls_id in priority:
            remaining = max_images - len(keep)
            if remaining <= 0:
                break
            for image_id in sorted(selected[cls_id]):
                if image_id in keep:
                    continue
                if len(keep) >= max_images:
                    break
                keep.add(image_id)
        union = keep
    selected_ids = sorted(union)

    downloaded = 0
    skipped_download = 0
    skipped_labels = 0
    images_meta: list[dict[str, Any]] = []
    class_ann_counts: collections.Counter[int] = collections.Counter()
    per_class_images: collections.Counter[int] = collections.Counter()

    for image_id in selected_ids:
        img_info = images_by_id.get(image_id)
        if not img_info:
            continue
        url = img_info.get("flickr_url") or ""
        if not url:
            skipped_download += 1
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 EcoLens-baseline/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
        except Exception:
            skipped_download += 1
            continue
        try:
            from PIL import Image

            with Image.open(io.BytesIO(raw)) as im:
                width, height = im.size
                im.verify()
        except Exception:
            skipped_download += 1
            continue
        if width < min_image_side or height < min_image_side:
            skipped_download += 1
            continue

        stem = f"taco_{image_id:05d}"
        (flat_images / f"{stem}.jpg").write_bytes(raw)

        lines: list[str] = []
        classes_in_image: set[int] = set()
        for ann in annotations_by_image[image_id]:
            cls_id = cat_to_cls[int(ann["category_id"])]
            bbox = ann.get("bbox") or []
            if len(bbox) != 4:
                continue
            x, y, w, h = [float(v) for v in bbox]
            if w <= 1 or h <= 1:
                continue
            x1 = max(0.0, min(float(width), x))
            y1 = max(0.0, min(float(height), y))
            x2 = max(0.0, min(float(width), x + w))
            y2 = max(0.0, min(float(height), y + h))
            if x2 - x1 <= 1 or y2 - y1 <= 1:
                continue
            cx = (x1 + x2) / 2 / width
            cy = (y1 + y2) / 2 / height
            bw = (x2 - x1) / width
            bh = (y2 - y1) / height
            if not (0.0 < bw <= 1.0 and 0.0 < bh <= 1.0 and 0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0):
                continue
            lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
            class_ann_counts[cls_id] += 1
            classes_in_image.add(cls_id)
        if not lines:
            skipped_labels += 1
            (flat_images / f"{stem}.jpg").unlink(missing_ok=True)
            continue
        (flat_labels / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for cid in classes_in_image:
            per_class_images[cid] += 1
        downloaded += 1
        images_meta.append(
            {"stem": stem, "taco_image_id": image_id, "url": url, "width": width, "height": height, "labels": len(lines)}
        )

    flat_dir = out_dir / "flat"
    validation = validate_yolo_dataset(flat_dir, num_classes=len(CLASS_NAMES))
    split_dir = out_dir / "split"
    manifest = split_dataset(
        flat_dir,
        split_dir,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
        seed=seed,
    )

    split_test_stems = {
        Path(name).stem for name in manifest["splits"]["test"]["files"]
    }
    test_source = [m for m in images_meta if m["stem"] in split_test_stems]
    manifest_summary = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset": {
            "name": "TACO (Trash Annotations in Context)",
            "repository": TACO_REPO_URL,
            "paper": TACO_PAPER_URL,
            "annotations_url": TACO_ANNOTATIONS_URL,
            "annotations_sha256": ann_sha256,
            "image_host": "https://img.tacodataset.org (Flickr URLs inside annotations.json)",
            "license_note": "TACO annotations and images follow the upstream repository terms; images come from Flickr under their original licenses.",
        },
        "mapping": {"class_names": CLASS_NAMES, "taco_to_ecolens": TACO_TO_ECOLENS},
        "sampling": {
            "seed": seed,
            "max_per_class": max_per_class,
            "max_images": max_images,
            "candidate_images_per_class": {str(k): len(v) for k, v in candidates_by_class.items()},
            "selected_images": len(selected_ids),
            "downloaded_images": downloaded,
            "skipped_download": skipped_download,
            "skipped_labels": skipped_labels,
            "min_image_side": min_image_side,
        },
        "class_annotation_counts": {str(k): class_ann_counts.get(k, 0) for k in range(len(CLASS_NAMES))},
        "class_image_counts": {str(k): per_class_images.get(k, 0) for k in range(len(CLASS_NAMES))},
        "validation_before_split": {k: v for k, v in validation.items() if k not in ("issues",)},
        "split_manifest": {k: v for k, v in manifest.items() if k not in ("image_hashes", "splits")},
        "split_counts": {
            split: {"images": manifest["splits"][split]["images"], "groups": manifest["splits"][split]["groups"]}
            for split in ("train", "val", "test")
        },
        "test_images_source": test_source,
    }
    (out_dir / "dataset_manifest.json").write_text(json.dumps(manifest_summary, indent=2), encoding="utf-8")
    # The split directory is the training/eval layout; remove intermediate flat copy to save disk.
    shutil.rmtree(flat_dir, ignore_errors=True)
    return manifest_summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a TACO baseline dataset for EcoLens")
    parser.add_argument("--out", default="data/taco_baseline")
    parser.add_argument("--cache", default="data/.cache/taco")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-per-class", type=int, default=40)
    parser.add_argument("--max-images", type=int, default=160)
    args = parser.parse_args()
    summary = build_dataset(
        out_dir=Path(args.out),
        cache_dir=Path(args.cache),
        seed=args.seed,
        max_per_class=args.max_per_class,
        max_images=args.max_images,
    )
    print(json.dumps({
        "out": str(Path(args.out).resolve()),
        "downloaded_images": summary["sampling"]["downloaded_images"],
        "skipped_download": summary["sampling"]["skipped_download"],
        "class_image_counts": summary["class_image_counts"],
        "split_counts": summary["split_counts"],
        "leakage_check": summary["split_manifest"]["leakage_check"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
