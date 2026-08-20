"""
Stress detection model training script.

Phase 1: Random Forest baseline.
This script should only be run when a real labeled training dataset exists.
Do NOT fabricate training data or report accuracy on synthetic data.

Usage:
    python ml/training/train_stress_model.py --dataset data/features/training_v1.csv
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
)


FEATURE_COLUMNS = [
    "ndvi_mean", "ndvi_std", "ndvi_slope", "ndvi_latest", "ndvi_change",
    "ndvi_consecutive_declines", "ndvi_rolling_mean_3",
    "gndvi_latest", "ndre_latest", "ndmi_latest", "evi_latest", "savi_latest",
    "vv_latest", "vh_latest", "vh_vv_ratio_latest",
    "ndvi_z_score", "ndmi_z_score", "ndre_z_score",
    "rainfall_cumulative_mm", "rainfall_anomaly_pct",
    "temperature_c", "days_since_sowing",
]

TARGET_COLUMN = "stress_class"
GROUP_COLUMN = "field_id"  # prevents data leakage between train/test


def train(dataset_path: str, output_dir: str = "models/artifacts") -> None:
    print(f"Loading dataset: {dataset_path}")
    df = pd.read_csv(dataset_path)

    missing_cols = [c for c in FEATURE_COLUMNS + [TARGET_COLUMN] if c not in df.columns]
    if missing_cols:
        print(f"ERROR: Missing columns: {missing_cols}")
        print("Cannot train without real labeled data. Exiting.")
        return

    # Filter to available features
    available_features = [c for c in FEATURE_COLUMNS if c in df.columns]
    print(f"Using {len(available_features)} features out of {len(FEATURE_COLUMNS)}")

    X = df[available_features].fillna(-999)  # mark missing deliberately
    y = df[TARGET_COLUMN]
    groups = df[GROUP_COLUMN] if GROUP_COLUMN in df.columns else None

    # Field-level cross-validation to prevent data leakage.
    #
    # n_splits is capped to the number of distinct fields available, not
    # hardcoded to 5: StratifiedGroupKFold doesn't error when n_splits
    # exceeds the group count, it silently returns empty test folds for the
    # excess splits. f1_score() on an empty fold returns NaN, which then
    # poisons np.mean(fold_f1s) into NaN — the exact "cross-validated
    # metric" this script's docstring says must be the only one ever
    # reported. With this project's current 3 real fields, an uncapped
    # n_splits=5 hits this silently every time.
    n_groups = df[GROUP_COLUMN].nunique() if groups is not None else len(df)
    n_splits = min(5, n_groups)
    if n_splits < 2:
        print(
            f"ERROR: Need at least 2 distinct {GROUP_COLUMN} groups for "
            f"cross-validation, found {n_groups}."
        )
        print("Cannot produce a trustworthy cross-validated metric. Exiting.")
        return
    if n_splits < 5:
        print(
            f"WARNING: Only {n_groups} distinct field groups available — using "
            f"{n_splits}-fold CV instead of 5. Metrics from fewer folds are "
            "noisier; treat cv_macro_f1_std accordingly."
        )

    if groups is not None:
        cv = StratifiedGroupKFold(n_splits=n_splits)
        splits = list(cv.split(X, y, groups=groups))
    else:
        from sklearn.model_selection import StratifiedKFold
        cv = StratifiedKFold(n_splits=n_splits)
        splits = list(cv.split(X, y))
        print("WARNING: No field_id column — using random split. This may leak data between train/test.")

    # Train Random Forest baseline
    model = Pipeline([
        ("scaler", StandardScaler()),
        ("rf", RandomForestClassifier(
            n_estimators=200,
            max_depth=None,
            min_samples_leaf=5,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )),
    ])

    fold_f1s = []
    for fold_idx, (train_idx, test_idx) in enumerate(splits):
        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        fold_f1 = f1_score(y_test, y_pred, average="macro")
        fold_f1s.append(fold_f1)
        print(f"Fold {fold_idx+1}: macro F1 = {fold_f1:.4f}")

    print(f"\nCross-validated macro F1: {np.mean(fold_f1s):.4f} ± {np.std(fold_f1s):.4f}")

    # Train final model on all data
    model.fit(X, y)
    y_final_pred = model.predict(X)

    metrics = {
        "cv_macro_f1_mean": float(np.mean(fold_f1s)),
        "cv_macro_f1_std": float(np.std(fold_f1s)),
        "cv_n_splits": n_splits,
        "cv_n_groups": n_groups,
        "n_samples": len(df),
        "n_features": len(available_features),
        "features": available_features,
        "training_date": str(date.today()),
        "note": "Field-level cross-validation prevents data leakage.",
    }

    print("\nFinal classification report (training data — use CV metrics for true performance):")
    print(classification_report(y, y_final_pred))

    # Save artifacts
    os.makedirs(output_dir, exist_ok=True)
    model_path = Path(output_dir) / "stress_rf_v1.joblib"
    metrics_path = Path(output_dir) / "stress_rf_v1_metrics.json"

    joblib.dump(model, model_path)
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)

    print(f"\nModel saved: {model_path}")
    print(f"Metrics saved: {metrics_path}")
    print("\nIMPORTANT: Report only cross-validated metrics when communicating model performance.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, help="Path to labeled training CSV")
    parser.add_argument("--output", default="models/artifacts", help="Output directory")
    args = parser.parse_args()
    train(args.dataset, args.output)
