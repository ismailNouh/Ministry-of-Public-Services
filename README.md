# Ministry of Public Services: website + backend

FastAPI + PostgreSQL backend that also serves the website and an admin panel.

## Run with Docker
    cp .env.example .env      # fill SECRET_KEY, DB_PASSWORD, ADMIN_EMAIL, ADMIN_PASSWORD
    docker compose up -d --build
Site: http://localhost:8000  Admin: http://localhost:8000/admin.html  API docs: /docs

## Run locally
    cd backend && pip install -r requirements.txt
    cp .env.example .env      # set SECRET_KEY (32+ chars), DATABASE_URL, admin email/password
    uvicorn app.main:app --reload
    python -m pytest          # 13 tests (use SQLite, no Postgres needed)

## Before going live
- Put HTTPS in front (Caddy/nginx). Tokens and passwords travel in requests.
- Change the first admin password; create editor accounts in Admin > Users.
- Replace the placeholder phone/email/address in the footer of index.html.
- Add the real photos, videos and news in the admin panel (the fake sample videos were removed).
- Rate limiting is per process and in memory; behind a proxy, forward the real client IP.
- Tables are created automatically. Add Alembic migrations before changing the schema in production.
