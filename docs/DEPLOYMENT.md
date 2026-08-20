# Deployment

## Development

```bash
docker-compose up -d postgres redis
make db-migrate
make run-backend
make run-frontend
```

## Production Checklist

- [ ] Set `APP_ENV=production`
- [ ] Set `DEBUG=false`
- [ ] Set a long random `SECRET_KEY`
- [ ] Set `DEMO_MODE=false`
- [ ] Configure `ALLOWED_ORIGINS` to your domain only
- [ ] Set `GEE_USE_DEMO_MODE=false` and configure GEE credentials
- [ ] Configure `WEATHER_API_KEY`
- [ ] Use a managed PostgreSQL instance
- [ ] Use a managed Redis instance
- [ ] Configure SMTP for alerts
- [ ] Enable HTTPS (use nginx or a cloud load balancer)
- [ ] Set up log aggregation
- [ ] Set up database backups
- [ ] Review and restrict CORS origins

## Docker Production

```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

(docker-compose.prod.yml to be created in Phase 7)

## Scaling

- Backend: Scale uvicorn workers (--workers N)
- Workers: Scale Celery workers per queue (satellite, ml, reports)
- Database: Add read replicas for heavy analytics queries
- GEE: Uses GEE server-side computation — does not scale with local workers
