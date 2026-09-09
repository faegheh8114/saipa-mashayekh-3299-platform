# Saipa Mashayekh 3299 — Internal Automation Platform

Internal ticketing, messaging, and workflow platform for Saipa Mashayekh — Code 3299.
Flask + SQLAlchemy + Flask-Login, server-rendered with a self-contained design system
(no external JS framework, no CDN dependency). English/Persian (RTL) UI.

**This is a private, internal repository — not the public portfolio chatbot project.**

## Features

- Session auth (Flask-Login) with hashed passwords, CSRF protection
- Role-based access control (Super Admin / Admin / Manager / Employee), enforced server-side
- Ticketing: creation, lifecycle (Open → In Progress → Waiting → Resolved → Closed), priority,
  assignment, department/user routing
- Chat-style ticket conversations with attachments, internal notes, near-real-time polling
- In-app notification center
- Admin panel: users, departments, categories, activity/audit log
- Management dashboard with dependency-free canvas analytics
- Persian/RTL support with a language switcher

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python seed.py       # creates instance/*.db and seeds demo data
python app.py        # http://127.0.0.1:5000
```

## Demo credentials (seed data only — NOT production credentials)

Seeded by `seed.py` for local development. Rotate or remove before any real deployment.

- Super Admin: `manager@saipamashayekh.local` / `Admin@12345`
- All other seeded users: password `Demo@12345` (e.g. `negar.salehi@saipamashayekh.local`)

## Configuration

Environment variables (all optional, with local-dev defaults):

- `SECRET_KEY` — Flask session signing key. **Must** be set to a real random value outside local dev.
- `DATABASE_URL` — defaults to local SQLite (`instance/saipa_mashayekh.db`); point at Postgres/MySQL for production.
- `UPLOAD_FOLDER` — defaults to `instance/uploads/`.

## Tests

```bash
pytest tests/ -v
```

42 tests covering auth, RBAC boundaries, ticket lifecycle/messaging/access control,
notifications, admin CRUD, and Persian/RTL i18n.
