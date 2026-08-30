from datetime import date, datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_

from app import jalali
from app.extensions import db
from app.models import Reminder, ReminderStatus, User
from app.utils import log_activity

reminders_bp = Blueprint("reminders", __name__, url_prefix="/reminders")


def visible_reminders_query(user):
    if user.is_admin_like():
        return Reminder.query
    return Reminder.query.filter(
        or_(Reminder.assigned_user_id == user.id, Reminder.created_by_id == user.id)
    )


def _parse_time(raw):
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%H:%M").time()
    except ValueError:
        raise ValueError("زمان نامعتبر است. باید به‌صورت HH:MM باشد.")


@reminders_bp.route("/")
@login_required
def list_reminders():
    base = visible_reminders_query(current_user)
    status = request.args.get("status")
    if status in ReminderStatus.ORDER:
        base = base.filter(Reminder.status == status)
    reminders = base.order_by(Reminder.reminder_date.asc(), Reminder.reminder_time.asc()).all()
    return render_template("reminders/list.html", reminders=reminders, status=status)


@reminders_bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    assignable_users = User.query.filter_by(is_active=True).order_by(User.name).all()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        jalali_date_raw = (request.form.get("jalali_date") or "").strip()
        time_raw = (request.form.get("reminder_time") or "").strip()
        assigned_user_id = request.form.get("assigned_user_id", type=int) or current_user.id

        errors = []
        if not title:
            errors.append("عنوان الزامی است.")

        reminder_date = None
        try:
            reminder_date = jalali.parse_jalali_date(jalali_date_raw)
        except ValueError as exc:
            errors.append(str(exc))

        reminder_time = None
        try:
            reminder_time = _parse_time(time_raw)
        except ValueError as exc:
            errors.append(str(exc))

        assigned_user = db.session.get(User, assigned_user_id)
        if not assigned_user or not assigned_user.is_active:
            errors.append("کاربر انتخاب‌شده معتبر نیست.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template(
                "reminders/form.html", assignable_users=assignable_users, form=request.form,
            )

        reminder = Reminder(
            title=title,
            description=description or None,
            reminder_date=reminder_date,
            reminder_time=reminder_time,
            assigned_user_id=assigned_user.id,
            created_by_id=current_user.id,
            status=ReminderStatus.PENDING,
        )
        db.session.add(reminder)
        db.session.flush()

        log_activity(
            current_user, "reminder_created",
            f"{current_user.name} created reminder \"{title}\" for {assigned_user.name}.",
            target_type="reminder", target_id=reminder.id,
        )
        db.session.commit()
        flash("یادآور با موفقیت ثبت شد.", "success")
        return redirect(url_for("reminders.list_reminders"))

    return render_template("reminders/form.html", assignable_users=assignable_users, form={})


@reminders_bp.route("/<int:reminder_id>/complete", methods=["POST"])
@login_required
def complete(reminder_id):
    reminder = db.session.get(Reminder, reminder_id) or abort(404)
    if not reminder.can_complete(current_user):
        abort(403)

    reminder.status = ReminderStatus.COMPLETED
    reminder.completed_at = datetime.utcnow()
    log_activity(
        current_user, "reminder_completed",
        f"{current_user.name} completed reminder \"{reminder.title}\".",
        target_type="reminder", target_id=reminder.id,
    )
    db.session.commit()
    flash("یادآور تکمیل شد.", "success")
    return redirect(request.referrer or url_for("reminders.list_reminders"))


@reminders_bp.route("/<int:reminder_id>/delete", methods=["POST"])
@login_required
def delete(reminder_id):
    reminder = db.session.get(Reminder, reminder_id) or abort(404)
    if not reminder.can_delete(current_user):
        abort(403)

    log_activity(
        current_user, "reminder_deleted",
        f"{current_user.name} deleted reminder \"{reminder.title}\".",
        target_type="reminder", target_id=reminder.id,
    )
    db.session.delete(reminder)
    db.session.commit()
    flash("یادآور حذف شد.", "success")
    return redirect(request.referrer or url_for("reminders.list_reminders"))


@reminders_bp.route("/calendar")
@login_required
def calendar():
    jy = request.args.get("jy", type=int)
    jm = request.args.get("jm", type=int)
    if not jy or not jm or not (1 <= jm <= 12):
        jy, jm = jalali.current_jalali_year_month()

    day_count = jalali.jalali_month_day_count(jy, jm)
    first_day = jalali.jalali_to_gregorian(jy, jm, 1)
    last_day = jalali.jalali_to_gregorian(jy, jm, day_count)

    base = visible_reminders_query(current_user)
    reminders = base.filter(
        Reminder.reminder_date >= first_day, Reminder.reminder_date <= last_day
    ).order_by(Reminder.reminder_date.asc(), Reminder.reminder_time.asc()).all()

    by_day = {}
    for r in reminders:
        _, _, jd = jalali.gregorian_to_jalali(r.reminder_date)
        by_day.setdefault(jd, []).append(r)

    prev_jy, prev_jm = (jy - 1, 12) if jm == 1 else (jy, jm - 1)
    next_jy, next_jm = (jy + 1, 1) if jm == 12 else (jy, jm + 1)

    return render_template(
        "reminders/calendar.html",
        jalali_year=jy, jalali_month=jm, month_name=jalali.PERSIAN_MONTH_NAMES[jm - 1],
        year_label=jalali.to_persian_digits(str(jy)),
        day_count=day_count, by_day=by_day,
        prev_jy=prev_jy, prev_jm=prev_jm, next_jy=next_jy, next_jm=next_jm,
    )
