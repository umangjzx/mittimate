"""
Stress detection model evaluation script.

Loads a trained model artifact and reports macro F1, per-class precision/
recall, and a confusion matrix on a held-out labeled CSV.

Refuses to run on synthetic/demo data — evaluation metrics on demo rows are
meaningless and must never be reported as real model performance. A CSV is
rejected if it has an `is_demo` column with any truthy value, or if it has
no `is_demo` column at all (ambiguous provenance is treated as unsafe).

Usage (run as a module from the project root, so the `ml` package resolves):
    python -m ml.evaluation.evaluate_model \
        --model models/artifacts/stress_rf_v1.joblib \
        --dataset data/features/holdout_v1.csv
"""
from __future__ import annotations

import argparse
import sys

import joblib
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix, f1_score

from ml.training.train_stress_model import FEATURE_COLUMNS, TARGET_COLUMN

TRUTHY_STRINGS = {"true", "1", "yes", "t"}


def _is_demo_row(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in TRUTHY_STRINGS
    return False


def evaluate(model_path: str, dataset_path: str) -> int:
    """Returns process exit code (0 = success, 1 = refused/failed)."""
    print(f"Loading dataset: {dataset_path}")
    df = pd.read_csv(dataset_path)

    if "is_demo" not in df.columns:
        print(
            "ERROR: Dataset has no 'is_demo' column. Refusing to evaluate on data of "
            "unknown provenance — real held-out data must be explicitly labeled is_demo=False."
        )
        return 1

    demo_rows = df["is_demo"].apply(_is_demo_row)
    if demo_rows.any():
        print(
            f"ERROR: Dataset contains {int(demo_rows.sum())} synthetic/demo row(s) "
            "(is_demo=True). Refusing to report model metrics on synthetic data — "
            "evaluate only on real, held-out observations."
        )
        return 1

    missing_cols = [c for c in FEATURE_COLUMNS + [TARGET_COLUMN] if c not in df.columns]
    if missing_cols:
        print(f"ERROR: Missing columns: {missing_cols}")
        return 1

    available_features = [c for c in FEATURE_COLUMNS if c in df.columns]
    X = df[available_features].fillna(-999)
    y_true = df[TARGET_COLUMN]

    print(f"Loading model: {model_path}")
    model = joblib.load(model_path)

    y_pred = model.predict(X)

    macro_f1 = f1_score(y_true, y_pred, average="macro")
    labels = sorted(set(y_true) | set(y_pred))

    print(f"\nEvaluated on {len(df)} real (non-demo) samples.")
    print(f"Macro F1: {macro_f1:.4f}\n")

    print("Per-class precision / recall / F1:")
    print(classification_report(y_true, y_pred, labels=labels, zero_division=0))

    print("Confusion matrix (rows = true, columns = predicted):")
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    header = "".join(f"{lbl:>18}" for lbl in labels)
    print(f"{'':>18}{header}")
    for lbl, row in zip(labels, cm):
        row_str = "".join(f"{v:>18}" for v in row)
        print(f"{lbl:>18}{row_str}")

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="Path to trained model .joblib artifact")
    parser.add_argument("--dataset", required=True, help="Path to labeled held-out CSV (real data only)")
    args = parser.parse_args()
    sys.exit(evaluate(args.model, args.dataset))
