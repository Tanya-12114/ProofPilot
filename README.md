# SiteCheck Saathi

Stack: HTML/JS front end, FastAPI, SQLite, Pillow, Claude vision API.

## Run
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=your-key TECH_PASSWORD=choose-one SUP_PASSWORD=choose-another
    uvicorn app:app --reload
    # Windows PowerShell: $env:ANTHROPIC_API_KEY="your-key" (same for the others)

Open http://localhost:8000 and sign in as `tech` or `supervisor`.
Without an API key the app works, and photos are flagged "Not machine-checked".
Without password variables, random passwords are printed on first run.

## Test
    pytest -q

## Docker
    docker build -t saathi .
    docker run -p 8000:8000 -e ANTHROPIC_API_KEY -e TECH_PASSWORD -e SUP_PASSWORD -v saathi-data:/app/data saathi

Phones need HTTPS for the microphone. Behind HTTPS, set COOKIE_SECURE=1.

## Not included yet
Offline sync, login rate limiting, user management, PostgreSQL, accuracy evaluation.

## Production (one server)
Point a domain at the server, create `.env` with DOMAIN, ANTHROPIC_API_KEY and SUP_PASSWORD (12+ characters), then:

    docker compose up -d --build
    docker compose exec app python backup.py data/backups   # then copy off the server

Sign in as `supervisor` and add technicians under Settings.

## Before real customers
Offline capture, field accuracy testing, a security review, a data retention and consent policy
(India's DPDP Act), error monitoring, and PostgreSQL plus object storage if you need more than one server.
