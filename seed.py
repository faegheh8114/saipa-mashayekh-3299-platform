"""Seed realistic development data for Saipa Mashayekh 3299.

Usage:
    python seed.py           # wipes and recreates all tables, then seeds fresh
    python seed.py --keep    # idempotent: creates missing users/departments/categories,
                              # updates existing ones by email/name, and never drops or
                              # deletes unrelated existing data (safe to re-run repeatedly)
"""

import sys
from datetime import datetime, timedelta

from app import create_app
from app.extensions import db
from app.models import (
    User, Department, Category, Ticket, TicketMessage, Notification, ActivityLog,
    Role, TicketStatus, TicketPriority, NotificationType,
)

DEMO_PASSWORD = "Demo@12345"
ADMIN_PASSWORD = "Admin@12345"

SUPER_ADMIN_EMAIL = "manager@saipamashayekh.local"

DEPARTMENT_DEFS = [
    ("Management", "Ownership, oversight, and company-wide coordination."),
    ("Reception", "Customer intake, scheduling, and front-desk service."),
    ("Warehouse", "Parts inventory, stock, and supply handling."),
    ("Workshop", "Vehicle repair, maintenance, and technical service."),
    ("Administrative", "Paperwork, records, and general office administration."),
]

CATEGORY_NAMES = ["Warehouse request", "Reception request", "Workshop request", "Administrative request"]

# (name, email, department, position, role, accessible category names)
EMPLOYEE_DEFS = [
    ("نگار صالحی", "negar.salehi@saipamashayekh.local", "Workshop", "کارمند پذیرش", Role.EMPLOYEE,
     ["Reception request", "Workshop request", "Warehouse request"]),
    ("بهرام کیانی", "bahram.kiani@saipamashayekh.local", "Workshop", "کارمند پذیرش", Role.EMPLOYEE,
     ["Reception request", "Workshop request"]),
    ("مهدی رستمی", "mehdi.rostami@saipamashayekh.local", "Warehouse", "انباردار", Role.EMPLOYEE,
     ["Reception request"]),
    ("شیرین توکلی", "shirin.tavakoli@saipamashayekh.local", "Warehouse", "کارمند انبار", Role.EMPLOYEE,
     ["Reception request", "Workshop request", "Warehouse request"]),
    ("آیدا نوری", "aida.nouri@saipamashayekh.local", "Warehouse", "کارمند انبار", Role.EMPLOYEE,
     ["Reception request", "Workshop request", "Warehouse request"]),
    ("حمید زارعی", "hamid.zarei@saipamashayekh.local", "Warehouse", "کارمند انبار", Role.EMPLOYEE,
     ["Reception request", "Workshop request", "Warehouse request"]),
    ("مینا شریفی", "mina.sharifi@saipamashayekh.local", "Management", "مدیر", Role.ADMIN,
     ["Reception request", "Workshop request", "Warehouse request"]),
    ("کامران فرهادی", "kamran.farhadi@saipamashayekh.local", "Management", "مدیر", Role.ADMIN,
     ["Reception request", "Workshop request", "Warehouse request"]),
]


def _get_or_create_department(name, description):
    dept = Department.query.filter_by(name=name).first()
    if dept is None:
        dept = Department(name=name, description=description)
        db.session.add(dept)
        db.session.flush()
    return dept


def _get_or_create_category(name):
    category = Category.query.filter_by(name=name).first()
    if category is None:
        category = Category(name=name)
        db.session.add(category)
        db.session.flush()
    return category


def _upsert_employee(name, email, department, position, role, category_objs, password=DEMO_PASSWORD):
    """Create the user if the email is new, otherwise update it in place.
    Never touches any other existing user."""
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(name=name, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
    user.name = name
    user.role = role
    user.department_id = department.id
    user.position = position
    user.is_active = True
    user.accessible_categories = category_objs
    db.session.flush()
    return user


def seed():
    app = create_app()
    with app.app_context():
        keep = "--keep" in sys.argv

        if not keep:
            db.drop_all()
            db.create_all()

        # ---------------------------------------------------------- Departments
        departments = {name: _get_or_create_department(name, desc) for name, desc in DEPARTMENT_DEFS}

        # -------------------------------------------------------------- Categories
        categories = {name: _get_or_create_category(name) for name in CATEGORY_NAMES}

        # ------------------------------------------------------------- Super Admin
        # Never replaced/recreated once it exists — protects the account that
        # already administers the platform, per explicit instruction.
        manager = User.query.filter_by(email=SUPER_ADMIN_EMAIL).first()
        if manager is None:
            manager = User(name="مدیر", email=SUPER_ADMIN_EMAIL, role=Role.SUPER_ADMIN,
                            department_id=departments["Management"].id)
            manager.set_password(ADMIN_PASSWORD)
            db.session.add(manager)
            db.session.flush()

        # No dedicated department managers were named for the operational
        # departments, so the Super Admin remains the ticket-routing fallback
        # for each of them rather than inventing manager accounts.
        for dept in departments.values():
            dept.manager_id = manager.id
        db.session.flush()

        # ------------------------------------------------------------------- Staff
        employees = {}
        for name, email, dept_name, position, role, category_names in EMPLOYEE_DEFS:
            category_objs = [categories[c] for c in category_names]
            employees[email] = _upsert_employee(
                name, email, departments[dept_name], position, role, category_objs,
            )

        salehi = employees["negar.salehi@saipamashayekh.local"]
        kiani = employees["bahram.kiani@saipamashayekh.local"]
        rostami = employees["mehdi.rostami@saipamashayekh.local"]
        tavakoli = employees["shirin.tavakoli@saipamashayekh.local"]
        nouri = employees["aida.nouri@saipamashayekh.local"]
        zarei = employees["hamid.zarei@saipamashayekh.local"]
        fatemeh = employees["mina.sharifi@saipamashayekh.local"]

        # ------------------------------------------------------------------ Tickets
        def make_ticket(creator, title, description, category_name, priority, status,
                         recipient_user=None, recipient_department=None, assignee=None,
                         days_ago=0, conversation=None):
            ticket = Ticket(
                title=title, description=description,
                category_id=categories[category_name].id, priority=priority, status=status,
                creator_id=creator.id,
                recipient_user_id=recipient_user.id if recipient_user else None,
                department_id=(recipient_department.id if recipient_department else
                               (recipient_user.department_id if recipient_user else None)),
                assignee_id=assignee.id if assignee else (recipient_user.id if recipient_user else
                            (recipient_department.manager_id if recipient_department else None)),
            )
            created_at = datetime.utcnow() - timedelta(days=days_ago, hours=2)
            ticket.created_at = created_at
            ticket.updated_at = created_at
            db.session.add(ticket)
            db.session.flush()

            db.session.add(TicketMessage(ticket_id=ticket.id, sender_id=creator.id, body=description,
                                          created_at=created_at))

            if conversation:
                for i, (sender, body, is_note) in enumerate(conversation, start=1):
                    msg_time = created_at + timedelta(hours=i * 3)
                    db.session.add(TicketMessage(ticket_id=ticket.id, sender_id=sender.id, body=body,
                                                  is_internal_note=is_note, created_at=msg_time))
                    ticket.updated_at = msg_time

            if status == TicketStatus.RESOLVED:
                ticket.resolved_at = ticket.updated_at
            if status == TicketStatus.CLOSED:
                ticket.resolved_at = ticket.updated_at
                ticket.closed_at = ticket.updated_at

            recipients = [recipient_user] if recipient_user else (
                [recipient_department.manager] if recipient_department and recipient_department.manager else []
            )
            for r in recipients:
                db.session.add(Notification(
                    user_id=r.id, type=NotificationType.NEW_TICKET,
                    title=f"New request: {ticket.ticket_number}", body=title,
                    ticket_id=ticket.id, is_read=(status not in TicketStatus.ACTIVE), created_at=created_at,
                ))

            db.session.add(ActivityLog(
                actor_id=creator.id, action="ticket_created",
                description=f"{creator.name} created ticket #{1000 + ticket.id}: \"{title}\"",
                target_type="ticket", target_id=ticket.id, created_at=created_at,
            ))
            return ticket

        # Sample tickets are only (re)generated on a fresh seed, or the first
        # time --keep runs against a database with no tickets yet — never
        # duplicated on a repeated --keep run.
        if not keep or Ticket.query.count() == 0:
            make_ticket(
                salehi, "Customer waiting on brake pads",
                "A customer is waiting on brake pads for a Saipa 132. Do we have them in stock?",
                "Warehouse request", TicketPriority.HIGH, TicketStatus.WAITING,
                recipient_department=departments["Warehouse"], days_ago=2,
                conversation=[
                    (rostami, "Checking the shelf now, one moment.", False),
                    (salehi, "Thank you, the customer is still here.", False),
                    (rostami, "Confirmed, we have 2 sets in stock. Sending them over.", False),
                ],
            )

            make_ticket(
                rostami, "Parts ready for pickup — job #512",
                "The ordered parts for job #512 arrived and are ready. Please send someone to collect them.",
                "Workshop request", TicketPriority.MEDIUM, TicketStatus.IN_PROGRESS,
                recipient_department=departments["Workshop"], days_ago=1,
                conversation=[
                    (salehi, "On my way to pick them up now.", False),
                ],
            )

            make_ticket(
                kiani, "Customer asking about oil change pricing",
                "A walk-in customer wants a quote for a standard oil change before booking.",
                "Reception request", TicketPriority.LOW, TicketStatus.RESOLVED,
                recipient_department=departments["Reception"], days_ago=5,
                conversation=[
                    (manager, "Standard rate applies — quoted the customer directly.", False),
                ],
            )

            make_ticket(
                zarei, "Low stock alert — air filters",
                "We're down to our last 4 air filters (standard type). Requesting approval to reorder.",
                "Warehouse request", TicketPriority.URGENT, TicketStatus.OPEN,
                recipient_user=manager, days_ago=0,
            )

            make_ticket(
                nouri, "New shipment received — need shelf space",
                "A large shipment just arrived and we're short on shelf space in aisle 3.",
                "Warehouse request", TicketPriority.MEDIUM, TicketStatus.IN_PROGRESS,
                recipient_department=departments["Warehouse"], days_ago=1,
                conversation=[
                    (tavakoli, "I'll clear out the slow-moving stock in aisle 3 this afternoon.", False),
                ],
            )

            make_ticket(
                tavakoli, "Workshop requested extra oil filters",
                "Workshop asked for 10 extra oil filters to be set aside for this week's bookings.",
                "Workshop request", TicketPriority.LOW, TicketStatus.CLOSED,
                recipient_department=departments["Workshop"], days_ago=10,
                conversation=[
                    (salehi, "Received, thank you — that covers this week.", False),
                ],
            )

            make_ticket(
                fatemeh, "Monthly parts consumption review",
                "Requesting a summary of parts consumption for this month for the management review.",
                "Warehouse request", TicketPriority.LOW, TicketStatus.OPEN,
                recipient_department=departments["Warehouse"], days_ago=0,
            )

        db.session.commit()

        print("Seed complete.")
        print(f"  Manager login: {SUPER_ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        print(f"  All other seeded users share the password: {DEMO_PASSWORD}")
        print("  e.g. negar.salehi@saipamashayekh.local (Workshop), mehdi.rostami@saipamashayekh.local (Warehouse)")


if __name__ == "__main__":
    seed()
