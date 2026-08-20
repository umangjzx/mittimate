"""Initial schema — all tables with PostGIS geometry

Revision ID: 0001
Revises:
Create Date: 2024-08-01 00:00:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Define reusable enum objects with create_type=False so SQLAlchemy never
# tries to CREATE TYPE automatically — we handle that ourselves in upgrade().
_user_role       = sa.Enum("ADMIN", "AGRONOMIST", "FIELD_OFFICER", "FARMER", "RESEARCHER", "VIEWER", name="user_role", create_type=False)
_season          = sa.Enum("KHARIF", "RABI", "ZAID", "ANNUAL", "OTHER", name="season", create_type=False)
_field_status    = sa.Enum("ACTIVE", "INACTIVE", "FALLOW", "UNDER_REVIEW", name="field_status", create_type=False)
_stress_class    = sa.Enum("HEALTHY", "MILD_STRESS", "MODERATE_STRESS", "SEVERE_STRESS", "NO_DATA", name="stress_class", create_type=False)
_stress_driver   = sa.Enum("WATER_STRESS", "NUTRIENT_STRESS", "POSSIBLE_PEST_DISEASE", "POOR_ESTABLISHMENT", "GENERAL_VIGOR_DECLINE", "UNKNOWN", "NONE", name="stress_driver", create_type=False)
_pred_method     = sa.Enum("RULE_BASED", "RANDOM_FOREST", "GRADIENT_BOOST", "DEMO", "INSUFFICIENT_DATA", name="prediction_method", create_type=False)
_job_type        = sa.Enum("SATELLITE_ACQUISITION", "FEATURE_ENGINEERING", "STRESS_ANALYSIS", "RECOMMENDATION", "FULL_PIPELINE", "REPORT_GENERATION", "BASELINE_COMPUTATION", "DEMO_PIPELINE", name="job_type", create_type=False)
_job_status      = sa.Enum("QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", name="job_status", create_type=False)


def upgrade() -> None:

    # ---- users ----
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", _user_role, nullable=False, server_default="VIEWER"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_verified", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"])

    # ---- farmers ----
    op.create_table(
        "farmers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("district", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_farmers_user_id", "farmers", ["user_id"])
    op.create_index("ix_farmers_district", "farmers", ["district"])

    # ---- fields ----
    # Note: geometry column uses raw SQL to ensure public.geometry is schema-qualified
    # GeoAlchemy2's Geometry type in alembic op.create_table doesn't qualify the schema
    # which causes issues with transactional DDL context.
    op.create_table(
        "fields",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("farmer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field_name", sa.String(255), nullable=False),
        sa.Column("area_ha", sa.Float, nullable=True),
        sa.Column("centroid_lat", sa.Float, nullable=True),
        sa.Column("centroid_lon", sa.Float, nullable=True),
        sa.Column("crop", sa.String(100), nullable=True),
        sa.Column("crop_variety", sa.String(100), nullable=True),
        sa.Column("sowing_date", sa.Date, nullable=True),
        sa.Column("season", _season, nullable=True),
        sa.Column("district", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("taluka", sa.String(100), nullable=True),
        sa.Column("village", sa.String(100), nullable=True),
        sa.Column("soil_type", sa.String(100), nullable=True),
        sa.Column("soil_texture", sa.String(100), nullable=True),
        sa.Column("status", _field_status, nullable=False, server_default="ACTIVE"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    # Add geometry column separately with schema-qualified type
    op.execute("ALTER TABLE fields ADD COLUMN geometry public.geometry(POLYGON, 4326) NOT NULL DEFAULT ST_GeomFromText('POLYGON EMPTY', 4326)")
    op.execute("ALTER TABLE fields ALTER COLUMN geometry DROP DEFAULT")
    op.execute("CREATE INDEX idx_fields_geometry ON fields USING GIST (geometry)")
    op.create_index("ix_fields_farmer_id", "fields", ["farmer_id"])
    op.create_index("ix_fields_district", "fields", ["district"])
    op.create_index("ix_fields_crop", "fields", ["crop"])

    # ---- satellite_observations ----
    op.create_table(
        "satellite_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("observation_date", sa.Date, nullable=False),
        sa.Column("cloud_percentage", sa.Float, nullable=True),
        sa.Column("data_quality_score", sa.Float, nullable=True),
        sa.Column("ndvi", sa.Float, nullable=True),
        sa.Column("gndvi", sa.Float, nullable=True),
        sa.Column("evi", sa.Float, nullable=True),
        sa.Column("savi", sa.Float, nullable=True),
        sa.Column("ndre", sa.Float, nullable=True),
        sa.Column("ndwi", sa.Float, nullable=True),
        sa.Column("ndmi", sa.Float, nullable=True),
        sa.Column("vv", sa.Float, nullable=True),
        sa.Column("vh", sa.Float, nullable=True),
        sa.Column("vh_vv_ratio", sa.Float, nullable=True),
        sa.Column("rainfall_mm", sa.Float, nullable=True),
        sa.Column("temperature_c", sa.Float, nullable=True),
        sa.Column("rainfall_anomaly_pct", sa.Float, nullable=True),
        sa.Column("temperature_anomaly_c", sa.Float, nullable=True),
        sa.Column("pixel_count", sa.Integer, nullable=True),
        sa.Column("valid_pixel_pct", sa.Float, nullable=True),
        sa.Column("gee_image_id", sa.String(500), nullable=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("field_id", "source", "observation_date", name="uq_obs_field_source_date"),
    )
    op.create_index("ix_satobs_field_id", "satellite_observations", ["field_id"])
    op.create_index("ix_satobs_date", "satellite_observations", ["observation_date"])

    # ---- historical_baselines ----
    op.create_table(
        "historical_baselines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False),
        sa.Column("crop", sa.String(100), nullable=False),
        sa.Column("season", sa.String(50), nullable=False),
        sa.Column("growth_period", sa.String(50), nullable=False),
        sa.Column("observation_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("mean_ndvi", sa.Float, nullable=True),
        sa.Column("std_ndvi", sa.Float, nullable=True),
        sa.Column("p10_ndvi", sa.Float, nullable=True),
        sa.Column("p90_ndvi", sa.Float, nullable=True),
        sa.Column("mean_ndre", sa.Float, nullable=True),
        sa.Column("std_ndre", sa.Float, nullable=True),
        sa.Column("mean_ndmi", sa.Float, nullable=True),
        sa.Column("std_ndmi", sa.Float, nullable=True),
        sa.Column("mean_gndvi", sa.Float, nullable=True),
        sa.Column("std_gndvi", sa.Float, nullable=True),
        sa.Column("mean_evi", sa.Float, nullable=True),
        sa.Column("std_evi", sa.Float, nullable=True),
        sa.Column("mean_vh_vv", sa.Float, nullable=True),
        sa.Column("std_vh_vv", sa.Float, nullable=True),
        sa.Column("baseline_source", sa.String(50), nullable=False, server_default="'computed'"),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("field_id", "crop", "season", "growth_period", name="uq_baseline_field_crop_season_period"),
    )

    # ---- stress_predictions ----
    op.create_table(
        "stress_predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prediction_date", sa.Date, nullable=False),
        sa.Column("stress_class", _stress_class, nullable=False),
        sa.Column("stress_driver", _stress_driver, nullable=False, server_default="UNKNOWN"),
        sa.Column("severity_score", sa.Float, nullable=True),
        sa.Column("health_score", sa.Float, nullable=True),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("ndvi_z_score", sa.Float, nullable=True),
        sa.Column("ndmi_z_score", sa.Float, nullable=True),
        sa.Column("ndre_z_score", sa.Float, nullable=True),
        sa.Column("ndvi_change_pct", sa.Float, nullable=True),
        sa.Column("ndvi_consecutive_declines", sa.Integer, nullable=True),
        sa.Column("explanation", sa.Text, nullable=True),
        sa.Column("explanation_structured", postgresql.JSON, nullable=True),
        sa.Column("feature_importances", postgresql.JSON, nullable=True),
        sa.Column("prediction_method", _pred_method, nullable=False, server_default="RULE_BASED"),
        sa.Column("model_version", sa.String(100), nullable=True),
        sa.Column("feature_version", sa.String(100), nullable=True),
        sa.Column("observation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("satellite_observations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_stresspred_field_id", "stress_predictions", ["field_id"])
    op.create_index("ix_stresspred_date", "stress_predictions", ["prediction_date"])

    # ---- recommendations ----
    op.create_table(
        "recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False),
        sa.Column("current_crop", sa.String(100), nullable=False),
        sa.Column("recommended_crop", sa.String(100), nullable=False),
        sa.Column("rank", sa.Integer, nullable=False),
        sa.Column("compatibility_score", sa.Float, nullable=True),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("reason_structured", postgresql.JSON, nullable=True),
        sa.Column("expected_benefits", sa.Text, nullable=True),
        sa.Column("stress_alignment_note", sa.Text, nullable=True),
        sa.Column("score_breakdown", postgresql.JSON, nullable=True),
        sa.Column("knowledge_base_version", sa.String(50), nullable=True),
        sa.Column("model_version", sa.String(50), nullable=True),
        sa.Column("stress_prediction_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stress_predictions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_rec_field_id", "recommendations", ["field_id"])

    # ---- agronomic_rules ----
    op.create_table(
        "agronomic_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("current_crop", sa.String(100), nullable=False),
        sa.Column("companion_crop", sa.String(100), nullable=False),
        sa.Column("water_compatibility", sa.Float, nullable=True),
        sa.Column("nitrogen_benefit", sa.Float, nullable=True),
        sa.Column("root_complementarity", sa.Float, nullable=True),
        sa.Column("canopy_compatibility", sa.Float, nullable=True),
        sa.Column("pest_benefit", sa.Float, nullable=True),
        sa.Column("soil_compatibility", sa.Float, nullable=True),
        sa.Column("drought_tolerance", sa.Float, nullable=True),
        sa.Column("light_compatibility", sa.Float, nullable=True),
        sa.Column("overall_score", sa.Float, nullable=True),
        sa.Column("suitable_seasons", postgresql.JSON, nullable=True),
        sa.Column("suitable_soil_types", postgresql.JSON, nullable=True),
        sa.Column("suitable_regions", postgresql.JSON, nullable=True),
        sa.Column("min_rainfall_mm", sa.Float, nullable=True),
        sa.Column("max_rainfall_mm", sa.Float, nullable=True),
        sa.Column("agronomic_notes", sa.Text, nullable=True),
        sa.Column("source_reference", sa.Text, nullable=True),
        sa.Column("source_type", sa.String(50), nullable=True),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("knowledge_base_version", sa.String(20), nullable=False, server_default="'1.0.0'"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ---- processing_jobs ----
    op.create_table(
        "processing_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fields.id", ondelete="SET NULL"), nullable=True),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("job_type", _job_type, nullable=False),
        sa.Column("status", _job_status, nullable=False, server_default="QUEUED"),
        sa.Column("progress_pct", sa.Integer, nullable=False, server_default="0"),
        sa.Column("current_step", sa.String(255), nullable=True),
        sa.Column("step_messages", postgresql.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", postgresql.JSON, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("error_traceback", sa.Text, nullable=True),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.Column("log_entries", postgresql.JSON, nullable=True),
    )
    op.create_index("ix_jobs_field_id", "processing_jobs", ["field_id"])
    op.create_index("ix_jobs_status", "processing_jobs", ["status"])
    op.create_index("ix_jobs_created_at", "processing_jobs", ["created_at"])

    # ---- alerts ----
    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("field_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False),
        sa.Column("alert_type", sa.String(100), nullable=False),
        sa.Column("severity", sa.String(50), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("details", postgresql.JSON, nullable=True),
        sa.Column("is_read", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_sent", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("sent_channels", postgresql.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ---- model_versions ----
    op.create_table(
        "model_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("training_date", sa.Date, nullable=True),
        sa.Column("dataset_version", sa.String(50), nullable=True),
        sa.Column("feature_version", sa.String(50), nullable=True),
        sa.Column("metrics", postgresql.JSON, nullable=True),
        sa.Column("artifact_path", sa.String(500), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="'active'"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ---- audit_logs ----
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=True),
        sa.Column("resource_id", sa.String(100), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.Column("details", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_audit_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("model_versions")
    op.drop_table("alerts")
    op.drop_table("processing_jobs")
    op.drop_table("agronomic_rules")
    op.drop_table("recommendations")
    op.drop_table("stress_predictions")
    op.drop_table("historical_baselines")
    op.drop_table("satellite_observations")
    op.drop_table("fields")
    op.drop_table("farmers")
    op.drop_table("users")

    for enum_name in [
        "user_role", "season", "field_status", "stress_class",
        "stress_driver", "prediction_method", "job_type", "job_status",
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
