from tests.conftest import login


def _create_ticket_and_reply(client):
    client.post(
        "/tickets/create",
        data={
            "title": "Printer is broken",
            "description": "The printer on the 2nd floor is jammed.",
            "category_id": "1",
            "priority": "medium",
            "recipient_type": "department",
            "recipient_department_id": "1",  # IT
        },
        content_type="multipart/form-data",
    )
    client.post("/auth/logout")
    login(client, "itmanager@test.local")
    client.post("/tickets/1/reply", data={"body": "Looking into it, please stand by."})
    client.post("/auth/logout")


# --------------------------------------------------------------------- access control

def test_staff_employee_cannot_access_monitoring_panel(client):
    login(client, "employee@test.local")
    resp = client.get("/monitoring/messages")
    assert resp.status_code == 403


def test_manager_can_access_monitoring_panel(client):
    login(client, "itmanager@test.local")
    resp = client.get("/monitoring/messages")
    assert resp.status_code == 200


def test_admin_can_access_monitoring_panel(client):
    login(client, "admin@test.local", "Admin@12345")
    resp = client.get("/monitoring/messages")
    assert resp.status_code == 200


def test_monitoring_link_hidden_from_staff_sidebar(client):
    login(client, "employee@test.local")
    resp = client.get("/dashboard/")
    assert b"/monitoring/messages" not in resp.data


def test_monitoring_link_visible_to_manager_sidebar(client):
    login(client, "itmanager@test.local")
    resp = client.get("/dashboard/")
    assert b"/monitoring/messages" in resp.data


# ------------------------------------------------------------------ visibility of data

def test_monitoring_panel_shows_ticket_messages(client):
    login(client, "employee@test.local")
    _create_ticket_and_reply(client)

    login(client, "admin@test.local", "Admin@12345")
    resp = client.get("/monitoring/messages")
    assert resp.status_code == 200
    assert b"Looking into it, please stand by." in resp.data


def test_monitoring_panel_does_not_change_ticket_messaging_behavior(app, client):
    login(client, "employee@test.local")
    _create_ticket_and_reply(client)

    from app.models import TicketMessage

    with app.app_context():
        count_before = TicketMessage.query.count()

    login(client, "admin@test.local", "Admin@12345")
    client.get("/monitoring/messages")

    with app.app_context():
        assert TicketMessage.query.count() == count_before


# ------------------------------------------------------------------------ filtering

def test_monitoring_panel_filters_by_sender(app, client):
    login(client, "employee@test.local")
    _create_ticket_and_reply(client)

    from app.models import User

    with app.app_context():
        employee_id = User.query.filter_by(email="employee@test.local").first().id
        manager_id = User.query.filter_by(email="itmanager@test.local").first().id

    login(client, "admin@test.local", "Admin@12345")

    resp = client.get(f"/monitoring/messages?user_id={manager_id}")
    assert b"Looking into it, please stand by." in resp.data

    resp = client.get(f"/monitoring/messages?user_id={employee_id}")
    assert b"Looking into it, please stand by." not in resp.data


def test_monitoring_panel_filters_by_keyword(client):
    login(client, "employee@test.local")
    _create_ticket_and_reply(client)

    login(client, "admin@test.local", "Admin@12345")

    resp = client.get("/monitoring/messages?q=stand by")
    assert b"Looking into it, please stand by." in resp.data

    resp = client.get("/monitoring/messages?q=nonexistent_keyword_xyz")
    assert b"Looking into it, please stand by." not in resp.data


def test_monitoring_panel_filters_by_date_range_excludes_out_of_range(client):
    login(client, "employee@test.local")
    _create_ticket_and_reply(client)

    login(client, "admin@test.local", "Admin@12345")

    resp = client.get("/monitoring/messages?date_from=2099-01-01")
    assert b"Looking into it, please stand by." not in resp.data

    resp = client.get("/monitoring/messages?date_to=1999-01-01")
    assert b"Looking into it, please stand by." not in resp.data


def test_monitoring_panel_shows_related_ticket_link(client):
    login(client, "employee@test.local")
    _create_ticket_and_reply(client)

    login(client, "admin@test.local", "Admin@12345")
    resp = client.get("/monitoring/messages")
    assert b"/tickets/1" in resp.data
