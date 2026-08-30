import datetime as dt

import pytest

from tests.conftest import login


def _create_reminder(client, **overrides):
    data = {
        "title": "Follow up with vendor",
        "description": "Call about the delayed parts shipment.",
        "jalali_date": "1403/01/01",  # = 2024-03-20 (Nowruz)
        "reminder_time": "09:30",
    }
    data.update(overrides)
    return client.post("/reminders/create", data=data)


# ------------------------------------------------------------- creating reminders

def test_create_reminder_defaults_to_self_and_stores_gregorian_date(app, client):
    login(client, "employee@test.local")
    resp = _create_reminder(client)
    assert resp.status_code == 302

    from app.models import Reminder, ReminderStatus, User

    with app.app_context():
        reminder = Reminder.query.first()
        employee = User.query.filter_by(email="employee@test.local").first()
        assert reminder is not None
        assert reminder.title == "Follow up with vendor"
        assert reminder.status == ReminderStatus.PENDING
        assert reminder.reminder_date == dt.date(2024, 3, 20)
        assert reminder.reminder_time == dt.time(9, 30)
        assert reminder.assigned_user_id == employee.id
        assert reminder.created_by_id == employee.id


def test_create_reminder_can_assign_to_another_user(app, client):
    login(client, "itmanager@test.local")

    from app.models import User

    with app.app_context():
        employee_id = User.query.filter_by(email="employee@test.local").first().id

    resp = _create_reminder(client, assigned_user_id=str(employee_id))
    assert resp.status_code == 302

    from app.models import Reminder

    with app.app_context():
        reminder = Reminder.query.first()
        assert reminder.assigned_user_id == employee_id
        assert reminder.created_by_id != employee_id


def test_create_reminder_requires_title(app, client):
    login(client, "employee@test.local")
    resp = _create_reminder(client, title="")
    assert resp.status_code == 200  # re-renders the form with an error

    from app.models import Reminder

    with app.app_context():
        assert Reminder.query.count() == 0


# ----------------------------------------------------------- Jalali date handling

@pytest.mark.parametrize("bad_date", ["not-a-date", "1403/13/01", "1403/01/40", "1403/1"])
def test_create_reminder_rejects_invalid_jalali_dates(app, client, bad_date):
    login(client, "employee@test.local")
    resp = _create_reminder(client, jalali_date=bad_date)
    assert resp.status_code == 200

    from app.models import Reminder

    with app.app_context():
        assert Reminder.query.count() == 0


def test_create_reminder_accepts_persian_digits_and_dash_separator(app, client):
    login(client, "employee@test.local")
    resp = _create_reminder(client, jalali_date="۱۴۰۳-۰۱-۰۱")
    assert resp.status_code == 302

    from app.models import Reminder

    with app.app_context():
        reminder = Reminder.query.first()
        assert reminder.reminder_date == dt.date(2024, 3, 20)


def test_jalali_parse_and_display_round_trip():
    from app import jalali

    parsed = jalali.parse_jalali_date("1403/01/01")
    assert parsed == dt.date(2024, 3, 20)
    assert jalali.gregorian_to_jalali(parsed) == (1403, 1, 1)
    assert jalali.to_jalali_str(parsed, persian_digits=False) == "1403/01/01"


# ---------------------------------------------------------- completing reminders

def test_assigned_user_can_complete_reminder(app, client):
    login(client, "employee@test.local")
    _create_reminder(client)

    resp = client.post("/reminders/1/complete")
    assert resp.status_code == 302

    from app.models import Reminder, ReminderStatus

    with app.app_context():
        reminder = Reminder.query.get(1)
        assert reminder.status == ReminderStatus.COMPLETED
        assert reminder.completed_at is not None


def test_creator_can_complete_reminder_assigned_to_someone_else(app, client):
    login(client, "itmanager@test.local")

    from app.models import User

    with app.app_context():
        employee_id = User.query.filter_by(email="employee@test.local").first().id

    _create_reminder(client, assigned_user_id=str(employee_id))
    resp = client.post("/reminders/1/complete")
    assert resp.status_code == 302

    from app.models import Reminder, ReminderStatus

    with app.app_context():
        assert Reminder.query.get(1).status == ReminderStatus.COMPLETED


# --------------------------------------------------------------------- permissions

def test_unrelated_employee_cannot_complete_or_delete_reminder(client):
    login(client, "employee@test.local")
    _create_reminder(client)  # assigned to + created by employee@test.local
    client.post("/auth/logout")

    login(client, "employee2@test.local")
    resp = client.post("/reminders/1/complete")
    assert resp.status_code == 403

    resp = client.post("/reminders/1/delete")
    assert resp.status_code == 403


def test_admin_can_complete_any_reminder(app, client):
    login(client, "employee@test.local")
    _create_reminder(client)
    client.post("/auth/logout")

    login(client, "admin@test.local", "Admin@12345")
    resp = client.post("/reminders/1/complete")
    assert resp.status_code == 302

    from app.models import Reminder, ReminderStatus

    with app.app_context():
        assert Reminder.query.get(1).status == ReminderStatus.COMPLETED


def test_admin_sees_all_reminders_employee_sees_only_own(app, client):
    login(client, "employee@test.local")
    _create_reminder(client, title="Employee reminder ABC")
    client.post("/auth/logout")

    login(client, "itmanager@test.local")
    _create_reminder(client, title="Manager reminder XYZ")
    client.post("/auth/logout")

    login(client, "employee2@test.local")
    resp = client.get("/reminders/")
    assert b"Employee reminder ABC" not in resp.data
    assert b"Manager reminder XYZ" not in resp.data
    client.post("/auth/logout")

    login(client, "admin@test.local", "Admin@12345")
    resp = client.get("/reminders/")
    assert b"Employee reminder ABC" in resp.data
    assert b"Manager reminder XYZ" in resp.data

    from app.models import Reminder

    with app.app_context():
        assert Reminder.query.count() == 2


# ------------------------------------------------------------------ calendar view

def test_calendar_view_shows_reminder_on_its_jalali_day(app, client):
    login(client, "employee@test.local")
    _create_reminder(client, jalali_date="1403/01/15")

    resp = client.get("/reminders/calendar?jy=1403&jm=1")
    assert resp.status_code == 200
    assert b"Follow up with vendor" in resp.data


def test_calendar_view_does_not_show_reminder_from_another_month(app, client):
    login(client, "employee@test.local")
    _create_reminder(client, jalali_date="1403/01/15")

    resp = client.get("/reminders/calendar?jy=1403&jm=2")
    assert resp.status_code == 200
    assert b"Follow up with vendor" not in resp.data
