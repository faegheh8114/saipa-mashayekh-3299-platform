"""Seed realistic development data for Saipa Mashayekh 3299.

Usage:
    python seed.py           # wipes and recreates all tables, then seeds
    python seed.py --keep    # seeds without dropping existing tables (skips if data exists)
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


def seed():
    app = create_app()
    with app.app_context():
        keep = "--keep" in sys.argv
        if keep and User.query.first():
            print("Data already present, skipping seed (--keep).")
            return

        db.drop_all()
        db.create_all()

        # ---------------------------------------------------------- Departments
        dept_names = [
            ("Management", "Ownership, oversight, and company-wide coordination."),
            ("Reception", "Customer intake, scheduling, and front-desk service."),
            ("Warehouse", "Parts inventory, stock, and supply handling."),
            ("Workshop", "Vehicle repair, maintenance, and technical service."),
            ("Administrative", "Paperwork, records, and general office administration."),
        ]
        departments = {}
        for name, desc in dept_names:
            d = Department(name=name, description=desc)
            db.session.add(d)
            departments[name] = d
        db.session.flush()

        # -------------------------------------------------------------- Categories
        category_names = [
            "Warehouse request", "Reception request", "Workshop request", "Administrative request",
        ]
        for name in category_names:
            db.session.add(Category(name=name))
        db.session.flush()
        categories = {c.name: c for c in Category.query.all()}

        # ------------------------------------------------------------------- Users
        def make_user(name, email, role, department, password=DEMO_PASSWORD):
            u = User(name=name, email=email, role=role, department_id=department.id if department else None)
            u.set_password(password)
            u.last_active_at = datetime.utcnow() - timedelta(hours=len(name))
            db.session.add(u)
            return u

        manager = make_user("مدیر", "manager@saipamashayekh.local", Role.SUPER_ADMIN,
                             departments["Management"], ADMIN_PASSWORD)

        salehi = make_user("خانم صالحی", "salehi@saipamashayekh.local", Role.EMPLOYEE, departments["Reception"])
        ghorbani = make_user("آقای قربانی", "ghorbani@saipamashayekh.local", Role.EMPLOYEE, departments["Reception"])
        kiani = make_user("آقای کیانی", "kiani@saipamashayekh.local", Role.EMPLOYEE, departments["Reception"])

        tavakoli = make_user("خانم توکلی", "tavakoli@saipamashayekh.local", Role.EMPLOYEE, departments["Warehouse"])
        rostami = make_user("آقای رستمی", "rostami@saipamashayekh.local", Role.EMPLOYEE, departments["Warehouse"])
        zarei = make_user("حمید زارعی", "zarei@saipamashayekh.local", Role.EMPLOYEE, departments["Warehouse"])

        pakzad = make_user("آقای پاکزاد", "pakzad@saipamashayekh.local", Role.EMPLOYEE, departments["Workshop"])
        ranjbar = make_user("یوسف رنجبر", "ranjbar@saipamashayekh.local", Role.EMPLOYEE, departments["Workshop"])

        db.session.flush()

        # No dedicated department managers were named for the four operational
        # departments, so the single Management account is the routing fallback
        # for tickets sent to a department rather than a specific person.
        for dept_name in ["Management", "Reception", "Warehouse", "Workshop", "Administrative"]:
            departments[dept_name].manager_id = manager.id
        db.session.flush()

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

        make_ticket(
            salehi, "Customer waiting on brake pads",
            "A customer at the front desk is waiting on brake pads for a Saipa 132. Do we have them in stock?",
            "Warehouse request", TicketPriority.HIGH, TicketStatus.WAITING,
            recipient_department=departments["Warehouse"], days_ago=2,
            conversation=[
                (rostami, "Checking the shelf now, one moment.", False),
                (salehi, "Thank you, the customer is still here.", False),
                (rostami, "Confirmed, we have 2 sets in stock. Sending them to the workshop counter.", False),
            ],
        )

        make_ticket(
            rostami, "Parts ready for pickup — job #482",
            "The ordered parts for job #482 arrived and are ready. Please send someone to collect them.",
            "Workshop request", TicketPriority.MEDIUM, TicketStatus.IN_PROGRESS,
            recipient_department=departments["Workshop"], days_ago=1,
            conversation=[
                (pakzad, "On my way to pick them up now.", False),
            ],
        )

        make_ticket(
            pakzad, "Notify customer — vehicle ready",
            "The vehicle for job #475 is finished and ready for pickup. Please call the customer.",
            "Reception request", TicketPriority.MEDIUM, TicketStatus.RESOLVED,
            recipient_department=departments["Reception"], days_ago=3,
            conversation=[
                (ghorbani, "Called the customer, they'll come by this afternoon.", False),
                (ghorbani, "Customer picked up the vehicle.", False),
            ],
        )

        make_ticket(
            ghorbani, "Missing service history file",
            "We can't find the paper service history for plate 22-B-451. Can Administrative check the archive?",
            "Administrative request", TicketPriority.LOW, TicketStatus.OPEN,
            recipient_department=departments["Administrative"], days_ago=0,
        )

        make_ticket(
            zarei, "Low stock alert — oil filters",
            "We're down to our last 3 oil filters (standard type). Requesting approval to reorder.",
            "Warehouse request", TicketPriority.URGENT, TicketStatus.OPEN,
            recipient_user=manager, days_ago=0,
        )

        make_ticket(
            ranjbar, "Workshop bay 2 lift needs inspection",
            "The hydraulic lift in bay 2 is making a grinding noise. Flagging before it's used again.",
            "Workshop request", TicketPriority.URGENT, TicketStatus.IN_PROGRESS,
            recipient_department=departments["Workshop"], days_ago=1,
            conversation=[
                (pakzad, "Taken bay 2 out of service until it's inspected.", True),
            ],
        )

        make_ticket(
            kiani, "Reception desk printer out of paper",
            "The reception printer is out of paper again, we're out of the usual stock too.",
            "Administrative request", TicketPriority.LOW, TicketStatus.CLOSED,
            recipient_department=departments["Administrative"], days_ago=10,
            conversation=[
                (manager, "Ordered a new box, should arrive tomorrow.", False),
            ],
        )

        make_ticket(
            tavakoli, "Confirm delivery for tomorrow's shipment",
            "A supplier delivery is scheduled for tomorrow morning. Can someone confirm reception will be staffed?",
            "Reception request", TicketPriority.MEDIUM, TicketStatus.WAITING,
            recipient_department=departments["Reception"], days_ago=1,
            conversation=[
                (salehi, "Confirmed, I'll be here from 8am.", False),
            ],
        )

        db.session.commit()

        print("Seed complete.")
        print(f"  Manager login: manager@saipamashayekh.local / {ADMIN_PASSWORD}")
        print(f"  All other seeded users share the password: {DEMO_PASSWORD}")
        print("  e.g. salehi@saipamashayekh.local (Reception), rostami@saipamashayekh.local (Warehouse)")


if __name__ == "__main__":
    seed()
