# Saipa Mashayekh 3299 internal platform

Internal ticketing, messaging and workflow platform for Saipa Mashayekh (code 3299).
It uses Flask, SQLAlchemy and Flask-Login, with server-rendered pages and its own
CSS and JavaScript (no external JS framework and no CDN). The UI is in English and Persian (RTL).

All people in the seed data are fictional.

## Features

- Session login (Flask-Login) with hashed passwords and CSRF protection
- Role-based access control (Super Admin / Admin / Manager / Employee), enforced server-side
- Tickets with priority, assignment, routing to a department or user, and a lifecycle of
  Open → In Progress → Waiting → Resolved → Closed
- Chat-style conversations on each ticket, with attachments, internal notes, and polling for new messages
- In-app notification center
- Admin panel: users, departments, categories, activity/audit log
- Management dashboard with charts drawn on canvas, without a chart library
- Persian/RTL support with a language switcher

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python seed.py       # creates instance/*.db and seeds demo data
python app.py        # http://127.0.0.1:5000
```

## Demo credentials

These come from the seed data that `seed.py` creates for local development. They are not
production credentials. Change or remove them before any real deployment.

- Super Admin: `manager@saipamashayekh.local` / `Admin@12345`
- All other seeded users: password `Demo@12345` (e.g. `negar.salehi@saipamashayekh.local`)

## Configuration

Environment variables (all optional, with local-dev defaults):

- `SECRET_KEY`: Flask session signing key. Outside local development it must be set to a real random value.
- `DATABASE_URL`: defaults to local SQLite (`instance/saipa_mashayekh.db`). Point it at Postgres or MySQL for production.
- `UPLOAD_FOLDER`: defaults to `instance/uploads/`.

## Tests

```bash
pytest tests/ -v
```

There are 42 tests. They cover login, role permissions, the ticket lifecycle, messaging and
access control, notifications, admin create/edit/delete, and the Persian/RTL translations.
