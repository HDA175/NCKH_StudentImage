import sys

from scripts.evaluate_dataset import _metrics, main


def test_metrics_calculate_precision_recall_and_f1():
    result = _metrics(
        ["valid", "valid", "invalid", "invalid"],
        ["valid", "invalid", "valid", "invalid"],
    )
    assert result["tp"] == 1
    assert result["fp"] == 1
    assert result["fn"] == 1
    assert result["tn"] == 1
    assert result["precision"] == 0.5
    assert result["recall"] == 0.5
    assert result["f1"] == 0.5


def test_evaluation_refuses_demo_split(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["evaluate_dataset.py", "--split", "demo"])
    assert main() == 2

