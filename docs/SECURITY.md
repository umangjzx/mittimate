# Security

## Authentication

JWT Bearer tokens (python-jose + passlib/bcrypt).

Access tokens expire in 60 minutes (configurable).
Refresh tokens expire in 7 days (configurable).

Never set SECRET_KEY to the default value in production.

## Roles

| Role | Access |
|------|--------|
| ADMIN | Full access |
| AGRONOMIST | All fields, models, knowledge base |
| FIELD_OFFICER | All fields, analysis, reports |
| FARMER | Own fields only (row-level isolation) |
| RESEARCHER | Read-only + model evaluation |
| VIEWER | Read-only |

## Row-Level Security

Farmers can only access fields where `fields.farmer_id = farmer.id` 
and `farmer.user_id = current_user.id`.

## Secrets Management

- All secrets in environment variables
- `.env` file is gitignored
- `.env.example` contains placeholders only
- GEE service account key must never be committed
- Docker Compose reads from `.env` file

## Audit Logging

All mutations (field create/update/delete, user management) are logged to `audit_logs` table.

## Rate Limiting

Configurable via `RATE_LIMIT_PER_MINUTE` (default: 60 requests/min).
Applied per IP address.

## Input Validation

All inputs validated via Pydantic v2 schemas.
GeoJSON geometry validated for:
- Valid polygon ring (minimum 4 coordinate pairs)
- Supported CRS (WGS84)
