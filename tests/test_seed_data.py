"""Validates seed.py's company roster against the Saipa Mashayekh spec, and
its idempotency guarantee (re-running --keep never creates duplicates or
drops unrelated data). Runs against its own isolated sqlite file — never the
shared in-memory test database used by the rest of the suite — since seed.py
always builds its own app via create_app()."""
import sys

import pytest

from app.config import Config

EXPECTED_USERS = {
    "manager@saipamashayekh.local": {
        "name": "مدیر", "department": "Management", "role": "super_admin",
    },
    "negar.salehi@saipamashayekh.local": {
        "name": "نگار صالحی", "department": "Workshop", "position": "کارمند پذیرش",
        "role": "employee", "categories": {"Reception request", "Workshop request", "Warehouse request"},
    },
    "bahram.kiani@saipamashayekh.local": {
        "name": "بهرام کیانی", "department": "Workshop", "position": "کارمند پذیرش",
        "role": "employee", "categories": {"Reception request", "Workshop request"},
    },
    "mehdi.rostami@saipamashayekh.local": {
        "name": "مهدی رستمی", "department": "Warehouse", "position": "انباردار",
        "role": "employee", "categories": {"Reception request"},
    },
    "shirin.tavakoli@saipamashayekh.local": {
        "name": "شیرین توکلی", "department": "Warehouse", "position": "کارمند انبار",
        "role": "employee", "categories": {"Reception request", "Workshop request", "Warehouse request"},
    },
    "aida.nouri@saipamashayekh.local": {
        "name": "آیدا نوری", "department": "Warehouse", "position": "کارمند انبار",
        "role": "employee", "categories": {"Reception request", "Workshop request", "Warehouse request"},
    },
    "hamid.zarei@saipamashayekh.local": {
        "name": "حمید زارعی", "department": "Warehouse", "position": "کارمند انبار",
        "role": "employee", "categories": {"Reception request", "Workshop request", "Warehouse request"},
    },
    "mina.sharifi@saipamashayekh.local": {
        "name": "مینا شریفی", "department": "Management", "position": "مدیر",
        "role": "admin", "categories": {"Reception request", "Workshop request", "Warehouse request"},
    },
    "kamran.farhadi@saipamashayekh.local": {
        "name": "کامران فرهادی", "department": "Management", "position": "مدیر",
        "role": "admin", "categories": {"Reception request", "Workshop request", "Warehouse request"},
    },
}


@pytest.fixture()
def seeded_db(tmp_path, monkeypatch):
    db_path = tmp_path / "seed_test.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(Config, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{db_path}")
    monkeypatch.setattr(Config, "UPLOAD_FOLDER", str(upload_dir))
    # Base Config doesn't disable CSRF (only TestConfig does) — this isolated
    # app needs it off so the login tests below can POST without a token.
    monkeypatch.setattr(Config, "WTF_CSRF_ENABLED", False, raising=False)
    monkeypatch.setattr(sys, "argv", ["seed.py", "--keep"])

    import seed
    seed.seed()

    from app import create_app
    app = create_app()
    yield app

    from app.extensions import db
    with app.app_context():
        db.session.remove()


def _dump_users(app):
    """Snapshot every user as plain dicts inside a single app_context, so the
    data survives past that context (ORM objects would go stale/detached)."""
    from app.models import User

    with app.app_context():
        return {
            u.email: {
                "name": u.name,
                "department": u.department.name if u.department else None,
                "position": u.position,
                "role": u.role,
                "is_active": u.is_active,
                "categories": {c.name for c in u.accessible_categories},
            }
            for u in User.query.all()
        }


# ------------------------------------------------------------------- roster checks

def test_all_expected_users_exist(seeded_db):
    users = _dump_users(seeded_db)
    assert set(EXPECTED_USERS) <= set(users)


def test_departments_are_correct(seeded_db):
    users = _dump_users(seeded_db)
    for email, expected in EXPECTED_USERS.items():
        assert users[email]["department"] == expected["department"], email


def test_positions_are_correct(seeded_db):
    users = _dump_users(seeded_db)
    for email, expected in EXPECTED_USERS.items():
        if "position" in expected:
            assert users[email]["position"] == expected["position"], email


def test_roles_are_correct(seeded_db):
    users = _dump_users(seeded_db)
    for email, expected in EXPECTED_USERS.items():
        assert users[email]["role"] == expected["role"], email


def test_all_seeded_users_are_active(seeded_db):
    users = _dump_users(seeded_db)
    for email in EXPECTED_USERS:
        assert users[email]["is_active"] is True, email


def test_accessible_categories_match_spec(seeded_db):
    users = _dump_users(seeded_db)
    for email, expected in EXPECTED_USERS.items():
        if "categories" not in expected:
            continue
        assert users[email]["categories"] == expected["categories"], email


def test_employee_cannot_use_category_outside_their_list(seeded_db):
    with seeded_db.app_context():
        from app.models import User, Category

        ali = User.query.filter_by(email="mehdi.rostami@saipamashayekh.local").first()
        workshop_request = Category.query.filter_by(name="Workshop request").first()
        reception_request = Category.query.filter_by(name="Reception request").first()
        # Ali (warehouse keeper) is only granted "Reception request".
        assert ali.can_use_category(reception_request.id) is True
        assert ali.can_use_category(workshop_request.id) is False


def test_admin_role_users_have_full_category_access_via_bypass(seeded_db):
    with seeded_db.app_context():
        from app.models import User, Category

        fatemeh = User.query.filter_by(email="mina.sharifi@saipamashayekh.local").first()
        admin_dept_cat = Category.query.filter_by(name="Administrative request").first()
        # Not in her explicit list, but Admin role bypasses category restrictions.
        assert fatemeh.can_use_category(admin_dept_cat.id) is True


def test_new_users_can_log_in(seeded_db):
    client = seeded_db.test_client()
    resp = client.post(
        "/auth/login",
        data={"email": "negar.salehi@saipamashayekh.local", "password": "Demo@12345"},
    )
    assert resp.status_code == 302


def test_super_admin_login_still_works(seeded_db):
    client = seeded_db.test_client()
    resp = client.post(
        "/auth/login",
        data={"email": "manager@saipamashayekh.local", "password": "Admin@12345"},
    )
    assert resp.status_code == 302


# --------------------------------------------------------------------- idempotency

def test_rerunning_seed_keep_does_not_duplicate_users(seeded_db, tmp_path, monkeypatch):
    from app.models import User

    with seeded_db.app_context():
        count_before = User.query.count()

    import seed
    seed.seed()  # re-run --keep (argv already patched by the fixture)

    from app import create_app
    app2 = create_app()
    with app2.app_context():
        from app.models import User as User2
        assert User2.query.count() == count_before


def test_rerunning_seed_keep_does_not_duplicate_tickets(seeded_db):
    from app.models import Ticket

    with seeded_db.app_context():
        count_before = Ticket.query.count()
        assert count_before > 0

    import seed
    seed.seed()

    from app import create_app
    app2 = create_app()
    with app2.app_context():
        from app.models import Ticket as Ticket2
        assert Ticket2.query.count() == count_before
