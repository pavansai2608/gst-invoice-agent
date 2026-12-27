import hashlib
import json
from pathlib import Path

import pytest

from finetune.data.dataset import build
from finetune.data.generate import indian_grouping
from finetune.data.layouts import LAYOUTS, SPLIT_LAYOUTS, SPLIT_VENDORS

TEST_SET = Path(__file__).resolve().parents[1] / "evals" / "test_v1"


def test_splits_share_no_layout_or_vendor():
    for first, second in (("train", "test"), ("train", "validation"), ("validation", "test")):
        assert not set(SPLIT_LAYOUTS[first]) & set(SPLIT_LAYOUTS[second])
        assert not set(SPLIT_VENDORS[first]) & set(SPLIT_VENDORS[second])
    assert len(set(LAYOUTS)) == len(LAYOUTS)


def test_generated_splits_only_use_their_own_vendors(tmp_path):
    for split in SPLIT_VENDORS:
        layouts = len(SPLIT_LAYOUTS[split])
        paths = build(split, 3 * layouts, tmp_path / split)
        for position in range(layouts):  # each layout appears both digital and scanned
            assert {p.suffix for p in paths[position::layouts]} == {".pdf", ".jpg"}
        labels = [json.loads(p.with_suffix(".json").read_text()) for p in paths]
        assert {label["vendor_name"] for label in labels} <= set(SPLIT_VENDORS[split])


def test_frozen_test_set_is_unchanged_and_unseen():
    for line in (TEST_SET / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((TEST_SET / name).read_bytes()).hexdigest() == digest, name
    labels = [json.loads(p.read_text()) for p in TEST_SET.glob("synthetic_*.json")]
    assert len(labels) == 120
    assert {label["vendor_name"] for label in labels} <= set(SPLIT_VENDORS["test"])


@pytest.mark.parametrize(
    ("plain", "grouped"),
    [
        ("5.00", "5.00"),
        ("1234.50", "1,234.50"),
        ("12345678.00", "1,23,45,678.00"),
        ("-0.40", "-0.40"),
    ],
)
def test_indian_digit_grouping(plain, grouped):
    assert indian_grouping(plain) == grouped
