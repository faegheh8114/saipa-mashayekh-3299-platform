from datetime import datetime

from flask import Blueprint, render_template, request
from flask_login import login_required

from app.decorators import roles_required
from app.models import TicketMessage, Ticket, User, Role

monitoring_bp = Blueprint("monitoring", __name__, url_prefix="/monitoring")


@monitoring_bp.route("/messages")
@login_required
@roles_required(Role.SUPER_ADMIN, Role.ADMIN, Role.MANAGER)
def messages():
    query = TicketMessage.query.join(Ticket, TicketMessage.ticket_id == Ticket.id)

    user_id = request.args.get("user_id", type=int)
    date_from_raw = (request.args.get("date_from") or "").strip()
    date_to_raw = (request.args.get("date_to") or "").strip()
    keyword = (request.args.get("q") or "").strip()

    if user_id:
        query = query.filter(TicketMessage.sender_id == user_id)

    if date_from_raw:
        try:
            date_from = datetime.strptime(date_from_raw, "%Y-%m-%d")
            query = query.filter(TicketMessage.created_at >= date_from)
        except ValueError:
            date_from_raw = ""

    if date_to_raw:
        try:
            date_to = datetime.strptime(date_to_raw, "%Y-%m-%d")
            date_to = date_to.replace(hour=23, minute=59, second=59)
            query = query.filter(TicketMessage.created_at <= date_to)
        except ValueError:
            date_to_raw = ""

    if keyword:
        query = query.filter(TicketMessage.body.ilike(f"%{keyword}%"))

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(TicketMessage.created_at.desc()).paginate(
        page=page, per_page=25, error_out=False
    )

    users = User.query.order_by(User.name).all()

    return render_template(
        "monitoring/messages.html",
        pagination=pagination,
        messages=pagination.items,
        users=users,
        selected_user_id=user_id,
        date_from=date_from_raw,
        date_to=date_to_raw,
        keyword=keyword,
    )
