# CertGen

Certificate studio: upload certificate templates, import participants, generate personalized PDF certificates, email them, and verify them by ID.

## Stack

- **Frontend** - React + Vite (`src/`), deployed on Vercel
- **Backend** - Flask JSON API (`api/index.py`), deployed as a Vercel Python function
- **Database** - Postgres (Neon) via SQLAlchemy

## Local development

```bash
# Python dependencies
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# API on http://localhost:8000
python api/index.py

# Frontend on http://localhost:5173 (proxies /api to :8000)
npm install
npm run dev
```

Copy `.env.example` to `.env` and fill in the database and mail settings.

## Deployment

The project deploys to Vercel as one project: the Vite frontend is built to
`dist/`, and `api/index.py` runs as the Python function behind `/api/*`.

```bash
vercel link --project certgen
vercel deploy --prod
```

Set these environment variables in the Vercel project:
`DATABASE_URL` and `SECRET_KEY`.

## Project layout

```
api/index.py        Flask JSON API (single Vercel function)
src/                React app (pages, components, styles)
models.py           SQLAlchemy models
utils/              database, PDF generation, email, Excel parsing
fonts/              fonts used by the PDF generator
uploads/templates/  built-in certificate designs
```
