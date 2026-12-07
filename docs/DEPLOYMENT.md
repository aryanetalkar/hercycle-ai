# HerCycle AI — Deployment Guide & Hosting Comparison

## Hosting Options Comparison (Please Choose Before Deploying)

Because HerCycle AI uses local persistent **ChromaDB** (`backend/storage/chroma/`) and uploaded PDFs (`backend/storage/uploads/`), the backend **must** run on a host with a **persistent disk** and **1 gunicorn worker** (`gunicorn -w 1 -c gunicorn.conf.py wsgi:app`). Serverless platforms without persistent disks will lose uploaded PDFs and vector embeddings on restart.

| Option | Backend + Persistent Disk | Frontend | Managed MySQL | Typical Monthly Cost | Notes |
|---|---|---|---|---|---|
| **Render** | Web Service + Persistent Disk | Render Static Site (free) | External managed MySQL (e.g., Aiven/Railway/RDS) | ~\$7/mo (Starter Web) + ~\$0.25/GB disk + MySQL | Simple Git deploys; persistent disk mounts cleanly at `backend/storage` |
| **Railway** | Service + Volume | Static / Vite build | Railway MySQL plugin | ~\$5–\$10/mo usage-based | Built-in MySQL + persistent volume in one dashboard |
| **DigitalOcean / Hetzner VPS** | Docker or systemd + Nginx + Gunicorn | Nginx static files | Local MySQL 8 or Managed MySQL | ~\$4–\$6/mo (VPS) | Full control, lowest fixed cost, requires basic Linux maintenance |

## Production Environment Variables (`backend/.env`)

- `FLASK_ENV=production`
- `SECRET_KEY=<strong-random-secret>`
- `JWT_SECRET_KEY=<strong-random-secret>`
- `DATABASE_URL=mysql+pymysql://...` (with TLS)
- `CORS_ORIGINS=https://your-frontend-domain.com`
- `GEMINI_API_KEY=<your-paid-tier-key>`
- `GEMINI_PAID_TIER=true` (required for real users' health data per Google Gemini terms)
- `RAG_MAX_DISTANCE=0.45`

## Production Startup Steps (Linux)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
flask --app wsgi:app db upgrade
flask --app wsgi:app create-admin
gunicorn -c gunicorn.conf.py wsgi:app
```

## MySQL Backup & Restore

```bash
# Backup
mysqldump -h <HOST> -u <USER> -p --single-transaction --routines hercycle_prod > hercycle_backup_$(date +%F).sql

# Restore
mysql -h <HOST> -u <USER> -p hercycle_prod < hercycle_backup_YYYY-MM-DD.sql
```
