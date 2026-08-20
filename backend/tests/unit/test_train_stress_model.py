"""
Hardening tests for the stress-model training pipeline.

These exercise ml/training/train_stress_model.py (and its evaluation and
inference counterparts) end-to-end against small synthetic fixtures
generated in pytest's tmp_path — never the real models/artifacts/ or
data/ directories, and never left behind on disk. The goal is to validate
the pipeline's *mechanics* (CV splitting, the leakage/column guards,
artifact saving, and compatibility with the real inference code path) so
it is a one-command run the moment real labeled field data exists.

None of the fixtures here are, or are meant to resemble, real agronomic
ground truth. Nothing in this file trains or reports a model meant to be
deployed or cited for accuracy — see ml/training/train_stress_model.py's
own docstring for why that would be a problem.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from ml.training.train_stress_model import (
    FEATURE_COLUMNS,
    GROUP_COLUMN,
    TARGET_COLUMN,
    train,
)

STRESS_CLASSES = ["HEALTHY", "MILD_STRESS", "MODERATE_STRESS", "SEVERE_STRESS"]


def _synthetic_dataframe(n_fields: int, obs_per_field: int, seed: int = 0) -> pd.DataFrame:
    """Small synthetic test fixture — NOT real agronomic data.

    Classes are assigned round-robin (not sampled) so every fixture has
    perfectly balanced classes regardless of size, keeping the stratified
    CV splits deterministic instead of occasionally flaking on an
    under-represented class.
    """
    rng = np.random.default_rng(seed)
    rows = []
    i = 0
    for field_idx in range(n_fields):
        for _ in range(obs_per_field):
            row = {col: float(rng.normal()) for col in FEATURE_COLUMNS}
            row[GROUP_COLUMN] = f"field-{field_idx}"
            row[TARGET_COLUMN] = STRESS_CLASSES[i % len(STRESS_CLASSES)]
            rows.append(row)
            i += 1
    return pd.DataFrame(rows)


class TestTrainHappyPath:
    def test_full_round_trip_produces_valid_artifacts(self, tmp_path):
        df = _synthetic_dataframe(n_fields=8, obs_per_field=15)
        dataset_path = tmp_path / "synthetic_training.csv"
        df.to_csv(dataset_path, index=False)
        output_dir = tmp_path / "artifacts"

        train(str(dataset_path), output_dir=str(output_dir))

        model_path = output_dir / "stress_rf_v1.joblib"
        metrics_path = output_dir / "stress_rf_v1_metrics.json"
        assert model_path.exists()
        assert metrics_path.exists()

        metrics = json.loads(metrics_path.read_text())
        assert metrics["cv_n_groups"] == 8
        assert metrics["cv_n_splits"] == 5
        assert not np.isnan(metrics["cv_macro_f1_mean"])
        assert metrics["features"] == FEATURE_COLUMNS

    def test_saved_model_is_usable_by_the_real_inference_path(self, tmp_path):
        """
        The contract that actually matters: ml/inference/stress_predictor.py's
        predict_stress_ml() must load and use whatever train() produces with
        zero glue code, since that's the exact call stress_service.py makes.
        """
        import joblib

        from ml.inference.stress_predictor import predict_stress_ml

        df = _synthetic_dataframe(n_fields=8, obs_per_field=15)
        dataset_path = tmp_path / "synthetic_training.csv"
        df.to_csv(dataset_path, index=False)
        output_dir = tmp_path / "artifacts"
        train(str(dataset_path), output_dir=str(output_dir))

        model = joblib.load(output_dir / "stress_rf_v1.joblib")
        feature_vector = {col: 0.1 for col in FEATURE_COLUMNS}
        result = predict_stress_ml(model, feature_vector, FEATURE_COLUMNS)

        assert result is not None, "predict_stress_ml returned None — model/feature-list mismatch"
        assert result["stress_class"] in STRESS_CLASSES
        assert result["prediction_method"] == "RANDOM_FOREST"
        assert 0.0 <= result["confidence"] <= 1.0
        assert set(result["class_probabilities"].keys()) <= set(STRESS_CLASSES)


class TestTrainGuardRails:
    def test_refuses_when_required_column_missing(self, tmp_path, capsys):
        df = _synthetic_dataframe(n_fields=8, obs_per_field=15).drop(columns=["ndvi_mean"])
        dataset_path = tmp_path / "missing_col.csv"
        df.to_csv(dataset_path, index=False)
        output_dir = tmp_path / "artifacts"

        train(str(dataset_path), output_dir=str(output_dir))

        assert not output_dir.exists() or not any(output_dir.iterdir())
        assert "Missing columns" in capsys.readouterr().out

    def test_refuses_with_fewer_than_two_field_groups(self, tmp_path, capsys):
        df = _synthetic_dataframe(n_fields=1, obs_per_field=30)
        dataset_path = tmp_path / "one_field.csv"
        df.to_csv(dataset_path, index=False)
        output_dir = tmp_path / "artifacts"

        train(str(dataset_path), output_dir=str(output_dir))

        assert not output_dir.exists() or not any(output_dir.iterdir())
        assert "at least 2 distinct" in capsys.readouterr().out

    def test_few_field_groups_does_not_silently_produce_nan_metric(self, tmp_path, capsys):
        """
        Regression test for the bug this hardening pass found: with fewer
        than 5 field groups, StratifiedGroupKFold(n_splits=5) doesn't raise
        — it silently returns empty test folds for the excess splits, and
        f1_score() on an empty fold returns NaN, which then poisons
        cv_macro_f1_mean into NaN with no error at all. That's exactly this
        project's real near-term scenario (3 real fields today). n_splits
        must be capped to the group count instead of hardcoded to 5.
        """
        df = _synthetic_dataframe(n_fields=3, obs_per_field=25)
        dataset_path = tmp_path / "three_fields.csv"
        df.to_csv(dataset_path, index=False)
        output_dir = tmp_path / "artifacts"

        train(str(dataset_path), output_dir=str(output_dir))

        metrics = json.loads((output_dir / "stress_rf_v1_metrics.json").read_text())
        assert metrics["cv_n_splits"] == 3
        assert not np.isnan(metrics["cv_macro_f1_mean"])
        assert "Only 3 distinct field groups" in capsys.readouterr().out

    def test_missing_group_column_falls_back_to_random_split_with_warning(self, tmp_path, capsys):
        df = _synthetic_dataframe(n_fields=8, obs_per_field=15).drop(columns=[GROUP_COLUMN])
        dataset_path = tmp_path / "no_groups.csv"
        df.to_csv(dataset_path, index=False)
        output_dir = tmp_path / "artifacts"

        train(str(dataset_path), output_dir=str(output_dir))

        assert (output_dir / "stress_rf_v1.joblib").exists()
        assert "using random split" in capsys.readouterr().out


class TestEvaluateModelGuardRails:
    """
    ml/evaluation/evaluate_model.py refuses to run on anything but real,
    held-out, non-demo data. Verify those refusals actually fire, and that
    a properly labeled real-looking dataset evaluates cleanly end-to-end
    against a model this same pipeline just trained.
    """

    def test_refuses_dataset_without_is_demo_column(self, tmp_path, capsys):
        from ml.evaluation.evaluate_model import evaluate

        df = _synthetic_dataframe(n_fields=8, obs_per_field=15)
        dataset_path = tmp_path / "no_is_demo.csv"
        df.to_csv(dataset_path, index=False)

        exit_code = evaluate(model_path="unused", dataset_path=str(dataset_path))

        assert exit_code == 1
        assert "no 'is_demo' column" in capsys.readouterr().out

    def test_refuses_dataset_with_demo_rows(self, tmp_path, capsys):
        from ml.evaluation.evaluate_model import evaluate

        df = _synthetic_dataframe(n_fields=8, obs_per_field=15)
        df["is_demo"] = True
        dataset_path = tmp_path / "all_demo.csv"
        df.to_csv(dataset_path, index=False)

        exit_code = evaluate(model_path="unused", dataset_path=str(dataset_path))

        assert exit_code == 1
        assert "synthetic/demo row" in capsys.readouterr().out

    def test_evaluates_cleanly_against_a_freshly_trained_model(self, tmp_path, capsys):
        from ml.evaluation.evaluate_model import evaluate

        train_df = _synthetic_dataframe(n_fields=8, obs_per_field=15, seed=0)
        train_path = tmp_path / "train.csv"
        train_df.to_csv(train_path, index=False)
        output_dir = tmp_path / "artifacts"
        train(str(train_path), output_dir=str(output_dir))

        holdout_df = _synthetic_dataframe(n_fields=3, obs_per_field=10, seed=1)
        holdout_df["is_demo"] = False
        holdout_path = tmp_path / "holdout.csv"
        holdout_df.to_csv(holdout_path, index=False)

        exit_code = evaluate(
            model_path=str(output_dir / "stress_rf_v1.joblib"),
            dataset_path=str(holdout_path),
        )

        assert exit_code == 0
        assert "Macro F1" in capsys.readouterr().out
