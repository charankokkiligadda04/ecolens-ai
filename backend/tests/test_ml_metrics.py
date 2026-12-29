import json
import sys
from pathlib import Path

from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.dataset import find_near_duplicate_groups, split_dataset, validate_yolo_dataset
from ml.metrics import (
    average_precision,
    box_iou,
    evaluate_detections,
    latency_stats,
    precision_recall_f1,
)


def test_iou_and_basic_metrics():
    assert box_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert box_iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    half = box_iou([0, 0, 10, 10], [5, 0, 15, 10])
    assert abs(half - (50 / 150)) < 1e-6

    prf = precision_recall_f1(tp=8, fp=2, fn=1)
    assert prf["precision"] == 0.8
    assert abs(prf["recall"] - 8 / 9) < 1e-3
    assert 0.8 < prf["f1"] < 0.9
    assert precision_recall_f1(0, 0, 0) == {"precision": 0.0, "recall": 0.0, "f1": 0.0}


def test_average_precision_perfect_and_partial():
    assert average_precision([0.9, 0.8], [True, True], total_gt=2) == 1.0
    # One TP and one FP before the second TP -> AP < 1
    ap = average_precision([0.9, 0.6, 0.5], [True, False, True], total_gt=2)
    assert 0.5 < ap < 1.0
    assert average_precision([], [], total_gt=1) == 0.0


def test_evaluate_detections_perfect_and_mistakes():
    gts = [
        {"image_id": "a", "class_id": 0, "bbox": [0, 0, 10, 10]},
        {"image_id": "a", "class_id": 1, "bbox": [20, 20, 30, 30]},
    ]
    perfect = [
        {"image_id": "a", "class_id": 0, "bbox": [0, 0, 10, 10], "confidence": 0.9},
        {"image_id": "a", "class_id": 1, "bbox": [20, 20, 30, 30], "confidence": 0.8},
    ]
    res = evaluate_detections(perfect, gts, class_names=["bio", "recyclable"])
    assert res["mAP50"] == 1.0
    assert res["mAP50_95"] == 1.0
    assert res["precision"] == 1.0 and res["recall"] == 1.0
    assert res["per_class"]["bio"]["ap50"] == 1.0
    assert res["confusion_matrix"]["bio->bio"] == 1

    wrong_class = [
        {"image_id": "a", "class_id": 1, "bbox": [0, 0, 10, 10], "confidence": 0.9},
    ]
    bad = evaluate_detections(wrong_class, gts, class_names=["bio", "recyclable"])
    assert bad["mAP50"] == 0.0
    assert bad["fp"] == 1 and bad["fn"] == 2
    assert "recyclable->background" in bad["confusion_matrix"]

    # Low-confidence predictions are filtered out.
    low_conf = [
        {"image_id": "a", "class_id": 0, "bbox": [0, 0, 10, 10], "confidence": 0.1},
    ]
    filtered = evaluate_detections(low_conf, gts, conf_threshold=0.25)
    assert filtered["predictions"] == 0


def test_latency_stats():
    stats = latency_stats([10, 20, 30, 40, 50])
    assert stats["count"] == 5
    assert stats["mean_ms"] == 30.0
    assert stats["median_ms"] == 30.0
    assert stats["max_ms"] == 50.0
    assert stats["p95_ms"] == 50.0
    assert latency_stats([])["count"] == 0


def _write_image(path: Path, seed: int):
    import random

    rng = random.Random(seed)
    raw = bytes(rng.randrange(256) for _ in range(64 * 64 * 3))
    img = Image.frombytes("RGB", (64, 64), raw)
    img.save(path, format="PNG")


def test_dataset_validation_and_leakage_free_split(tmp_path):
    dataset = tmp_path / "dataset"
    (dataset / "images").mkdir(parents=True)
    (dataset / "labels").mkdir(parents=True)
    for i in range(10):
        name = f"img{i}"
        _write_image(dataset / "images" / f"{name}.png", seed=i + 1)
        (dataset / "labels" / f"{name}.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    # Exact duplicate image + label (should stay in the same split).
    _write_image(dataset / "images" / "dup0.png", seed=1)
    (dataset / "labels" / "dup0.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    # Bad label to check annotation validation.
    (dataset / "labels" / "img9.txt").write_text("0 1.5 0.5 0.2 0.2\n", encoding="utf-8")
    (dataset / "labels" / "orphan.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

    report = validate_yolo_dataset(dataset, num_classes=5)
    assert report["images"] == 11
    assert report["out_of_range"] == 1
    assert report["valid"] is False
    assert any("no matching image" in issue for issue in report["issues"])

    # Fix the bad label and remove the orphan for a clean split test.
    (dataset / "labels" / "img9.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    (dataset / "labels" / "orphan.txt").unlink()
    clean = validate_yolo_dataset(dataset, num_classes=5)
    assert clean["valid"] is True

    out = tmp_path / "split"
    manifest = split_dataset(dataset, out, seed=7)
    assert manifest["leakage_check"]["passed"] is True
    assert manifest["leakage_check"]["groups_in_multiple_splits"] == 0
    total = sum(s["images"] for s in manifest["splits"].values())
    assert total == 11
    assert manifest["splits"]["train"]["images"] >= 1
    assert manifest["splits"]["test"]["images"] >= 1
    # Duplicate images must be in the same split.
    split_names = {
        name: split for split, data in manifest["splits"].items() for name in data["files"]
    }
    assert split_names["img0.png"] == split_names["dup0.png"]
    assert (out / "data.yaml").exists()
    written_manifest = json.loads((out / "split_manifest.json").read_text(encoding="utf-8"))
    assert written_manifest["seed"] == 7


def test_near_duplicate_grouping():
    groups = find_near_duplicate_groups({"a": "ffffffff", "b": "ffffffff", "c": "00000000"}, max_distance=2)
    assert groups["a"] == groups["b"]
    assert groups["a"] != groups["c"]
