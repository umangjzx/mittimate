-- ============================================================
-- PostgreSQL + PostGIS initialization
-- Runs once when the container is first created.
-- ============================================================

-- Enable PostGIS extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- for text similarity search

-- Verify
SELECT PostGIS_Version();
