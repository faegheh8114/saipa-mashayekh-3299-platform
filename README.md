# Saipa Mashayekh 3299 internal platform

This is an internal web app I built for the Saipa Mashayekh dealership (code 3299). It lets staff in reception, the workshop, the warehouse and the office send each other requests as tickets, talk inside each ticket, and keep track of what is still open.

It's written in Flask with SQLAlchemy and Flask-Login. The pages are rendered on the server, and the CSS and JavaScript are my own, so there is no front-end framework and nothing loaded from a CDN. The interface works in English and Persian (right to left).

All the people in the seed data are made up.

## Why I built this

The company I work at is big, and when someone needed something from another department, they usually called that person or wrote a paper note. The problem with calls is that the person on the other end is in the middle of their own work. Every call pulls them out of it, and nobody can answer several questions at the same time. And if that one person wasn't there that day, the problem just sat there.

So I made this. Instead of calling, people send each other a ticket, and the other person answers when they have a free moment. Once a ticket is picked up you can see that someone is on it, and if it gets handed to a colleague, you can still follow where it is and what happened to it. We started using it at work and it went really well. People find it easier to just write down their problem, and nothing gets lost because one person is away.

## What it does

- Login with hashed passwords and CSRF protection.
- Four roles: Super Admin, Admin, Manager and Employee. Permissions are checked on the server, not just hidden in the menu.
- Tickets with a priority, an assignee, a department or person they are sent to, and a status that moves Open → In Progress → Waiting → Resolved → Closed.
- Each user can be limited to certain request types (for example reception or warehouse requests).
- A chat-style conversation on every ticket, with file attachments and internal notes. New messages show up by polling, so there's no need to refresh.
- Notifications inside the app.
- A reminders page with a Jalali (Persian) calendar, so people can set reminders for themselves or for a colleague.
- A page where managers can search ticket messages by person, date or keyword.
- An admin panel for users, departments, categories and an activity log.
- A management dashboard. The charts are drawn on a canvas with my own small script instead of a chart library.

## Running it locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python seed.py       # creates instance/*.db and seeds demo data
python app.py        # http://127.0.0.1:5000
```

## Demo accounts

`seed.py` creates these for local testing only. They are not real accounts, and they should be changed or removed before the app is put anywhere real.

- Super Admin: `manager@saipamashayekh.local` / `Admin@12345`
- Everyone else: password `Demo@12345` (for example `negar.salehi@saipamashayekh.local`)

## Settings

All of these are optional and have defaults for local development:

- `SECRET_KEY`: signs the Flask session. Outside local development it has to be a real random value.
- `DATABASE_URL`: SQLite by default (`instance/saipa_mashayekh.db`). For production you can point it at Postgres or MySQL.
- `UPLOAD_FOLDER`: where attachments go, `instance/uploads/` by default.

## Tests

```bash
pytest tests/ -v
```

There are 92 tests. They cover login, role permissions, request-type access, the ticket lifecycle and messaging, notifications, reminders, message monitoring, the admin pages, the seed data, and the Persian translations.

## Project layout

```text
app.py              starts the app
seed.py             demo departments, users and tickets
app/
  blueprints/       auth, tickets, dashboard, admin, notifications,
                    reminders, monitoring, profile, locale, api
  models.py         database models
  jalali.py         Jalali date conversion
  translations.py   English and Persian text
  templates/        HTML pages
  static/           CSS and JavaScript
tests/              pytest suite
```
