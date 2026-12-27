import hashlib
from pathlib import Path

from evals.run import field_matches, passes_gate

SET = Path(__file__).resolve().parents[1] / "evals" / "set_v1"
GATE = {"min_field_accuracy": 0.95, "max_wrong_auto_approvals": 0}


def test_frozen_set_is_unchanged():
    for line in (SET / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((SET / name).read_bytes()).hexdigest() == digest, name


def test_public_answer_keys_are_unchanged():
    folder = SET.parent / "public_v1"
    for line in (folder / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        if name.endswith(".json"):  # images are downloaded, not committed
            assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest, name


def test_scoring_counts_missing_and_extra_lines():
    expected = {"total": "10", "line_items": [{"hsn_sac": "1"}]}
    assert field_matches(expected, expected) == [True, True]
    assert field_matches(expected, None) == [False, False]
    assert field_matches({"igst": None, "line_items": []}, None) == [False]
    extra = {"total": "10", "line_items": [{"hsn_sac": "1"}, {"hsn_sac": "2"}]}
    assert field_matches(expected, extra) == [True, True, False]


def test_gate():
    assert passes_gate(0.95, 0, GATE)
    assert not passes_gate(0.949, 0, GATE)
    assert not passes_gate(1.0, 1, GATE)
