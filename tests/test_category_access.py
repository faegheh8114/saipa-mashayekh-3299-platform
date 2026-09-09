"""Per-user category access control: restricts which categories a user may
use when creating tickets. An empty accessible_categories list means
"unrestricted" (the default/legacy behavior, for backward compatibility with
users that predate this feature) — see User.can_use_category."""
from tests.conftest import login


def _grant_categories(app, email, category_names):
    from app.extensions import db
    from app.models import User, Category

    with app.app_context():
        user = User.query.filter_by(email=email).first()
        user.accessible_categories = Category.query.filter(Category.name.in_(category_names)).all()
        db.session.commit()


def _create_ticket(client, **overrides):
    data = {
        "title": "Test ticket",
        "description": "Test description.",
        "category_id": "1",  # IT Support
        "priority": "medium",
        "recipient_type": "department",
        "recipient_department_id": "1",  # IT
    }
    data.update(overrides)
    return client.post("/tickets/create", data=data, content_type="multipart/form-data")


# ------------------------------------------------------------- model-level unit tests

def test_can_use_category_unrestricted_by_default(app):
    from app.models import User, Role

    with app.app_context():
        user = User.query.filter_by(email="employee@test.local").first()
        assert user.accessible_categories == []
        assert user.can_use_category(1) is True
        assert user.can_use_category(2) is True


def test_can_use_category_restricts_when_configured(app):
    _grant_categories(app, "employee@test.local", ["IT Support"])

    from app.models import User

    with app.app_context():
        user = User.query.filter_by(email="employee@test.local").first()
        it_support = next(c for c in user.accessible_categories if c.name == "IT Support")
        sales = [c for c in user.accessible_categories if c.name != "IT Support"]
        assert user.can_use_category(it_support.id) is True
        assert sales == []


def test_can_use_category_admin_like_always_bypasses(app):
    _grant_categories(app, "admin@test.local", ["IT Support"])

    from app.models import User, Category

    with app.app_context():
        admin = User.query.filter_by(email="admin@test.local").first()
        sales = Category.query.filter_by(name="Sales").first()
        # Admin was only granted "IT Support" but must still pass for "Sales" —
        # is_admin_like() always bypasses the restriction.
        assert admin.can_use_category(sales.id) is True


# ------------------------------------------------------------ ticket-creation enforcement

def test_employee_with_no_restriction_can_use_any_category(client):
    login(client, "employee@test.local")
    resp = _create_ticket(client, category_id="1")  # IT Support
    assert resp.status_code == 302


def test_employee_can_create_ticket_in_allowed_category(app, client):
    _grant_categories(app, "employee@test.local", ["IT Support"])
    login(client, "employee@test.local")
    resp = _create_ticket(client, category_id="1")  # IT Support
    assert resp.status_code == 302

    from app.models import Ticket

    with app.app_context():
        assert Ticket.query.filter_by(title="Test ticket").count() == 1


def test_employee_cannot_create_ticket_in_disallowed_category(app, client):
    _grant_categories(app, "employee@test.local", ["IT Support"])

    from app.models import Category

    with app.app_context():
        sales_id = Category.query.filter_by(name="Sales").first().id

    login(client, "employee@test.local")
    resp = _create_ticket(client, category_id=str(sales_id))
    assert resp.status_code == 200  # re-renders the form with an error

    from app.models import Ticket

    with app.app_context():
        assert Ticket.query.count() == 0


def test_admin_can_create_ticket_in_any_category_despite_restriction(app, client):
    _grant_categories(app, "admin@test.local", ["IT Support"])

    from app.models import Category

    with app.app_context():
        sales_id = Category.query.filter_by(name="Sales").first().id

    login(client, "admin@test.local", password="Admin@12345")
    resp = _create_ticket(client, category_id=str(sales_id), recipient_department_id="1")
    assert resp.status_code == 302


def test_restricted_employee_only_sees_allowed_categories_in_create_form(app, client):
    _grant_categories(app, "employee@test.local", ["IT Support"])
    login(client, "employee@test.local")
    resp = client.get("/tickets/create")

    # "Sales" is also a department name in the fixtures, so scope the
    # assertion to the category_id <select> specifically rather than the
    # whole page (the recipient-department dropdown legitimately lists it).
    html = resp.data.decode()
    category_select = html.split('id="category_id"')[1].split("</select>")[0]
    assert "IT Support" in category_select
    assert "Sales" not in category_select


# ------------------------------------------------------------------ admin user management

def test_admin_can_set_position_and_accessible_categories_on_create(app, client):
    login(client, "admin@test.local", password="Admin@12345")
    resp = client.post(
        "/admin/users/create",
        data={
            "name": "New Hire",
            "email": "newhire2@test.local",
            "role": "employee",
            "department_id": "2",
            "position": "Warehouse Keeper",
            "category_ids": ["1"],  # IT Support
            "password": "SecurePass123",
        },
    )
    assert resp.status_code == 302

    from app.models import User

    with app.app_context():
        user = User.query.filter_by(email="newhire2@test.local").first()
        assert user.position == "Warehouse Keeper"
        assert [c.name for c in user.accessible_categories] == ["IT Support"]


def test_admin_can_update_position_and_clear_accessible_categories_on_edit(app, client):
    _grant_categories(app, "employee@test.local", ["IT Support"])
    login(client, "admin@test.local", password="Admin@12345")

    from app.models import User

    with app.app_context():
        target = User.query.filter_by(email="employee@test.local").first()
        target_id = target.id

    resp = client.post(
        f"/admin/users/{target_id}/edit",
        data={
            "name": "Employee One",
            "email": "employee@test.local",
            "role": "employee",
            "department_id": "2",
            "position": "Receptionist",
            # category_ids omitted entirely -> clears the restriction
        },
    )
    assert resp.status_code == 302

    with app.app_context():
        user = User.query.filter_by(email="employee@test.local").first()
        assert user.position == "Receptionist"
        assert user.accessible_categories == []


def test_user_create_without_position_or_categories_still_works(app, client):
    """Regression: the pre-existing admin test posts without position/category_ids —
    both must stay fully optional."""
    login(client, "admin@test.local", password="Admin@12345")
    resp = client.post(
        "/admin/users/create",
        data={
            "name": "Plain Hire",
            "email": "plainhire@test.local",
            "role": "employee",
            "department_id": "2",
            "password": "SecurePass123",
        },
    )
    assert resp.status_code == 302

    from app.models import User

    with app.app_context():
        user = User.query.filter_by(email="plainhire@test.local").first()
        assert user.position is None
        assert user.accessible_categories == []
