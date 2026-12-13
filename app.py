"""Main Flask application factory and route definitions."""

from datetime import date, datetime
import os
import sqlite3
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for

from auth import (
    admin_required,
    donor_required,
    get_csrf_token,
    hash_password,
    login_admin,
    login_donor,
    logout_user,
    validate_csrf,
    verify_password,
)
from config import Config
from database import get_db, init_app as init_db_app, init_db
from seed import seed_database
from validators import (
    validate_appointment_booking,
    validate_blood_request,
    validate_donor_profile_update,
    validate_donor_registration,
    validate_time_slot,
)


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    init_db_app(app)

    with app.app_context():
        init_db()
        seed_database()

    @app.before_request
    def protect_csrf():
        validate_csrf()

    @app.context_processor
    def inject_globals():
        return {
            "brand_name": app.config["BRAND_NAME"],
            "app_name": app.config["APP_NAME"],
            "blood_groups": app.config["BLOOD_GROUPS"],
            "genders": app.config["GENDERS"],
            "urgency_levels": app.config["URGENCY_LEVELS"],
            "request_statuses": app.config["REQUEST_STATUSES"],
            "appointment_statuses": app.config["APPOINTMENT_STATUSES"],
            "csrf_token": get_csrf_token,
            "current_role": session.get("user_role"),
            "current_user_name": session.get("user_name"),
        }

    def _get_slot_availability(db, date_str: str, centre_id: int | None, now: datetime | None = None) -> list[dict]:
        """Return active time slots with remaining capacity and past-time flags."""
        now_dt = now or datetime.now()
        today_str = now_dt.strftime("%Y-%m-%d")
        now_time_str = now_dt.strftime("%H:%M")

        slots = db.execute(
            "SELECT id, label, start_time, end_time, max_capacity FROM time_slots WHERE is_active = 1 ORDER BY start_time ASC"
        ).fetchall()

        counts_by_slot: dict[int, int] = {}
        if centre_id:
            rows = db.execute(
                """
                SELECT time_slot_id, COUNT(*) AS booked_count
                FROM appointments
                WHERE appointment_date = ? AND donation_centre_id = ? AND status != 'Cancelled'
                GROUP BY time_slot_id
                """,
                (date_str, centre_id),
            ).fetchall()
            counts_by_slot = {row["time_slot_id"]: row["booked_count"] for row in rows}

        is_past_date = date_str < today_str
        result = []
        for slot in slots:
            booked = counts_by_slot.get(slot["id"], 0)
            remaining = max(0, slot["max_capacity"] - booked)
            is_past = is_past_date or (date_str == today_str and now_time_str >= slot["start_time"])
            is_full = remaining <= 0
            result.append(
                {
                    "id": slot["id"],
                    "label": slot["label"],
                    "start_time": slot["start_time"],
                    "end_time": slot["end_time"],
                    "max_capacity": slot["max_capacity"],
                    "booked_count": booked,
                    "remaining": remaining,
                    "is_past": is_past,
                    "is_full": is_full,
                    "is_available": (not is_past) and (not is_full),
                }
            )
        return result

    # ------------------------------------------------------------------
    # Public Pages
    # ------------------------------------------------------------------
    @app.route("/")
    def home():
        db = get_db()
        stats = {
            "total_donors": db.execute("SELECT COUNT(*) FROM donors").fetchone()[0],
            "available_donors": db.execute(
                "SELECT COUNT(*) FROM donors WHERE is_available = 1"
            ).fetchone()[0],
            "total_requests": db.execute("SELECT COUNT(*) FROM blood_requests").fetchone()[0],
            "fulfilled_requests": db.execute(
                "SELECT COUNT(*) FROM blood_requests WHERE status = 'Fulfilled'"
            ).fetchone()[0],
        }
        return render_template("index.html", stats=stats)

    @app.route("/about")
    def about():
        return render_template("about.html")

    @app.route("/health")
    def health():
        """Lightweight health check endpoint for AWS EC2 / load balancers."""
        try:
            db = get_db()
            db.execute("SELECT 1").fetchone()
            return jsonify({"status": "healthy", "database": "connected"}), 200
        except sqlite3.Error as exc:
            return jsonify({"status": "unhealthy", "error": str(exc)}), 500

    # ------------------------------------------------------------------
    # Donor Registration
    # ------------------------------------------------------------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if session.get("user_role") == "donor":
            return redirect(url_for("donor_dashboard"))

        form_data = {}
        if request.method == "POST":
            form_data = request.form.to_dict()
            cleaned, errors = validate_donor_registration(form_data)
            db = get_db()

            if not errors:
                existing = db.execute(
                    "SELECT id FROM donors WHERE email = ?", (cleaned["email"],)
                ).fetchone()
                if existing:
                    errors.append("An account with this email address already exists.")

            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template("register.html", form_data=form_data), 400

            cursor = db.execute(
                """
                INSERT INTO donors (
                    full_name, age, gender, blood_group, phone, email,
                    city, password_hash, is_available, contact_consent
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    cleaned["full_name"],
                    cleaned["age"],
                    cleaned["gender"],
                    cleaned["blood_group"],
                    cleaned["phone"],
                    cleaned["email"],
                    cleaned["city"],
                    hash_password(cleaned["password"]),
                    cleaned["contact_consent"],
                ),
            )
            db.commit()

            donor = db.execute(
                "SELECT * FROM donors WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            login_donor(donor)
            flash("Registration successful! Welcome to your Donor Dashboard.", "success")
            return redirect(url_for("donor_dashboard"))

        return render_template("register.html", form_data=form_data)

    # ------------------------------------------------------------------
    # Separate Donor & Admin Authentication
    # ------------------------------------------------------------------
    @app.route("/login", methods=["GET", "POST"])
    def donor_login():
        if session.get("user_role") == "donor":
            return redirect(url_for("donor_dashboard"))

        email = ""
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""

            if not email or not password:
                flash("Please enter both email and password.", "danger")
                return render_template("login.html", email=email), 400

            db = get_db()
            donor = db.execute(
                "SELECT * FROM donors WHERE email = ?", (email,)
            ).fetchone()

            if donor and verify_password(donor["password_hash"], password):
                login_donor(donor)
                flash(f"Welcome back, {donor['full_name']}!", "success")
                return redirect(url_for("donor_dashboard"))

            flash("Invalid donor email or password.", "danger")
            return render_template("login.html", email=email), 401

        return render_template("login.html", email=email)

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if session.get("user_role") == "admin":
            return redirect(url_for("admin_dashboard"))

        email = ""
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""

            if not email or not password:
                flash("Please enter administrator email and password.", "danger")
                return render_template("admin_login.html", email=email), 400

            db = get_db()
            admin = db.execute(
                "SELECT * FROM admins WHERE email = ?", (email,)
            ).fetchone()

            if admin and verify_password(admin["password_hash"], password):
                login_admin(admin)
                flash("Logged in as System Administrator.", "success")
                return redirect(url_for("admin_dashboard"))

            flash("Invalid administrator credentials.", "danger")
            return render_template("admin_login.html", email=email), 401

        return render_template("admin_login.html", email=email)

    @app.route("/logout", methods=["POST", "GET"])
    def logout():
        logout_user()
        flash("You have been logged out securely.", "info")
        return redirect(url_for("home"))

    # ------------------------------------------------------------------
    # Donor Dashboard
    # ------------------------------------------------------------------
    @app.route("/donor/dashboard")
    @donor_required
    def donor_dashboard():
        db = get_db()
        donor = db.execute(
            "SELECT * FROM donors WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if not donor:
            logout_user()
            flash("Your donor account could not be found.", "warning")
            return redirect(url_for("donor_login"))

        matching_requests = db.execute(
            """
            SELECT id, patient_name, blood_group, required_units, hospital, city, urgency, status, created_at
            FROM blood_requests
            WHERE blood_group = ? AND status IN ('Pending', 'Approved')
            ORDER BY
                CASE urgency WHEN 'Critical' THEN 1 WHEN 'Urgent' THEN 2 ELSE 3 END,
                created_at DESC
            LIMIT 5
            """,
            (donor["blood_group"],),
        ).fetchall()

        upcoming_appointments = db.execute(
            """
            SELECT a.id, a.appointment_date, a.status,
                   ts.label AS slot_label, dc.name AS centre_name, dc.city AS centre_city
            FROM appointments a
            JOIN time_slots ts ON ts.id = a.time_slot_id
            JOIN donation_centres dc ON dc.id = a.donation_centre_id
            WHERE a.donor_id = ? AND a.status = 'Confirmed' AND a.appointment_date >= ?
            ORDER BY a.appointment_date ASC, ts.start_time ASC
            LIMIT 3
            """,
            (donor["id"], date.today().isoformat()),
        ).fetchall()

        return render_template(
            "donor_dashboard.html",
            donor=donor,
            matching_requests=matching_requests,
            upcoming_appointments=upcoming_appointments,
        )

    @app.route("/api/appointments/slots")
    @donor_required
    def api_appointment_slots():
        date_str = (request.args.get("date") or "").strip()
        centre_raw = (request.args.get("centre_id") or "").strip()

        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD."}), 400

        try:
            centre_id = int(centre_raw)
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid donation centre ID."}), 400

        db = get_db()
        centre = db.execute(
            "SELECT id FROM donation_centres WHERE id = ? AND is_active = 1", (centre_id,)
        ).fetchone()
        if not centre:
            return jsonify({"error": "Donation centre not found."}), 404

        slots = _get_slot_availability(db, date_str, centre_id)
        return jsonify({"date": date_str, "centre_id": centre_id, "slots": slots})

    @app.route("/donor/appointments", methods=["GET", "POST"])
    @donor_required
    def donor_appointments():
        db = get_db()
        donor = db.execute(
            "SELECT * FROM donors WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if not donor:
            logout_user()
            flash("Your donor account could not be found.", "warning")
            return redirect(url_for("donor_login"))

        centres = db.execute(
            "SELECT * FROM donation_centres WHERE is_active = 1 ORDER BY city ASC, name ASC"
        ).fetchall()

        now_dt = datetime.now()
        today_str = now_dt.strftime("%Y-%m-%d")
        default_centre_id = None
        for c in centres:
            if c["city"].lower() == (donor["city"] or "").lower():
                default_centre_id = c["id"]
                break
        if default_centre_id is None and centres:
            default_centre_id = centres[0]["id"]

        form_data = {
            "contact_number": donor["phone"],
            "appointment_date": today_str,
            "donation_centre_id": str(default_centre_id or ""),
            "time_slot_id": "",
            "notes": "",
        }

        if request.method == "POST":
            form_data = request.form.to_dict()
            cleaned, errors = validate_appointment_booking(form_data, today_date=now_dt.date())

            centre = None
            slot = None
            if not errors:
                centre = db.execute(
                    "SELECT * FROM donation_centres WHERE id = ? AND is_active = 1",
                    (cleaned["donation_centre_id"],),
                ).fetchone()
                if not centre:
                    errors.append("Selected donation centre is not available.")

                slot = db.execute(
                    "SELECT * FROM time_slots WHERE id = ? AND is_active = 1",
                    (cleaned["time_slot_id"],),
                ).fetchone()
                if not slot:
                    errors.append("Selected time slot is not available.")

            if not errors and slot is not None:
                if (
                    cleaned["appointment_date"] == today_str
                    and now_dt.strftime("%H:%M") >= slot["start_time"]
                ):
                    errors.append(
                        "The selected time slot has already passed for today. Please choose a later slot or a future date."
                    )

            if not errors:
                try:
                    db.execute("BEGIN IMMEDIATE")
                    duplicate_slot = db.execute(
                        """
                        SELECT id FROM appointments
                        WHERE donor_id = ? AND appointment_date = ? AND time_slot_id = ? AND status != 'Cancelled'
                        """,
                        (donor["id"], cleaned["appointment_date"], cleaned["time_slot_id"]),
                    ).fetchone()
                    if duplicate_slot:
                        db.rollback()
                        errors.append("You already have an appointment booked for this date and time slot.")
                    else:
                        same_day_active = db.execute(
                            """
                            SELECT id FROM appointments
                            WHERE donor_id = ? AND appointment_date = ? AND status = 'Confirmed'
                            """,
                            (donor["id"], cleaned["appointment_date"]),
                        ).fetchone()
                        if same_day_active:
                            db.rollback()
                            errors.append(
                                "You already have a confirmed appointment on this date. Cancel it first to rebook."
                            )

                    if not errors:
                        booked_count = db.execute(
                            """
                            SELECT COUNT(*) FROM appointments
                            WHERE appointment_date = ? AND time_slot_id = ? AND donation_centre_id = ? AND status != 'Cancelled'
                            """,
                            (
                                cleaned["appointment_date"],
                                cleaned["time_slot_id"],
                                cleaned["donation_centre_id"],
                            ),
                        ).fetchone()[0]

                        if booked_count >= slot["max_capacity"]:
                            db.rollback()
                            errors.append(
                                f"Sorry, the {slot['label']} slot at {centre['name']} is already full."
                            )
                        else:
                            db.execute(
                                """
                                INSERT INTO appointments (
                                    donor_id, donor_name, blood_group, contact_number,
                                    appointment_date, time_slot_id, donation_centre_id, status, notes
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?)
                                """,
                                (
                                    donor["id"],
                                    donor["full_name"],
                                    donor["blood_group"],
                                    cleaned["contact_number"],
                                    cleaned["appointment_date"],
                                    cleaned["time_slot_id"],
                                    cleaned["donation_centre_id"],
                                    cleaned["notes"],
                                ),
                            )
                            db.commit()
                            flash(
                                f"Appointment confirmed for {cleaned['appointment_date']} ({slot['label']}) at {centre['name']}.",
                                "success",
                            )
                            return redirect(url_for("donor_appointments"))
                except sqlite3.Error:
                    db.rollback()
                    errors.append("Could not complete your booking. Please try again.")

            for err in errors:
                flash(err, "danger")

        selected_date = form_data.get("appointment_date") or today_str
        try:
            datetime.strptime(selected_date, "%Y-%m-%d")
        except ValueError:
            selected_date = today_str

        try:
            selected_centre_id = int(form_data.get("donation_centre_id") or default_centre_id or 0)
        except (ValueError, TypeError):
            selected_centre_id = default_centre_id or 0

        slots = _get_slot_availability(db, selected_date, selected_centre_id, now=now_dt)

        my_appointments = db.execute(
            """
            SELECT a.*, ts.label AS slot_label, ts.start_time, ts.end_time,
                   dc.name AS centre_name, dc.city AS centre_city, dc.address AS centre_address
            FROM appointments a
            JOIN time_slots ts ON ts.id = a.time_slot_id
            JOIN donation_centres dc ON dc.id = a.donation_centre_id
            WHERE a.donor_id = ?
            ORDER BY a.appointment_date DESC, ts.start_time DESC, a.id DESC
            """,
            (donor["id"],),
        ).fetchall()

        status_code = 400 if request.method == "POST" else 200
        return (
            render_template(
                "donor_appointments.html",
                donor=donor,
                centres=centres,
                slots=slots,
                my_appointments=my_appointments,
                form_data=form_data,
                min_date=today_str,
                selected_date=selected_date,
                selected_centre_id=selected_centre_id,
            ),
            status_code,
        )

    @app.route("/donor/appointments/<int:appointment_id>/cancel", methods=["POST"])
    @donor_required
    def cancel_donor_appointment(appointment_id: int):
        db = get_db()
        appt = db.execute(
            "SELECT id, status FROM appointments WHERE id = ? AND donor_id = ?",
            (appointment_id, session["user_id"]),
        ).fetchone()
        if not appt:
            flash("Appointment not found.", "warning")
            return redirect(url_for("donor_appointments"))

        if appt["status"] != "Confirmed":
            flash("Only confirmed appointments can be cancelled.", "warning")
            return redirect(url_for("donor_appointments"))

        db.execute(
            "UPDATE appointments SET status = 'Cancelled', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (appointment_id,),
        )
        db.commit()
        flash(f"Appointment #{appointment_id} has been cancelled.", "info")
        return redirect(url_for("donor_appointments"))

    @app.route("/donor/profile", methods=["POST"])
    @donor_required
    def update_donor_profile():
        cleaned, errors = validate_donor_profile_update(request.form.to_dict())
        if errors:
            for err in errors:
                flash(err, "danger")
            return redirect(url_for("donor_dashboard"))

        db = get_db()
        db.execute(
            """
            UPDATE donors
            SET full_name = ?, age = ?, gender = ?, blood_group = ?,
                phone = ?, city = ?, contact_consent = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                cleaned["full_name"],
                cleaned["age"],
                cleaned["gender"],
                cleaned["blood_group"],
                cleaned["phone"],
                cleaned["city"],
                cleaned["contact_consent"],
                session["user_id"],
            ),
        )
        db.commit()
        session["user_name"] = cleaned["full_name"]
        flash("Your profile has been updated.", "success")
        return redirect(url_for("donor_dashboard"))

    @app.route("/donor/availability", methods=["POST"])
    @donor_required
    def toggle_donor_availability():
        db = get_db()
        donor = db.execute(
            "SELECT is_available FROM donors WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if not donor:
            logout_user()
            return redirect(url_for("donor_login"))

        requested_state = request.form.get("is_available")
        if requested_state in ("0", "1"):
            new_state = int(requested_state)
        else:
            new_state = 0 if donor["is_available"] == 1 else 1

        db.execute(
            "UPDATE donors SET is_available = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_state, session["user_id"]),
        )
        db.commit()
        status_text = "Available to Donate" if new_state == 1 else "Currently Unavailable"
        flash(f"Availability updated to: {status_text}.", "success")
        return redirect(url_for("donor_dashboard"))

    # ------------------------------------------------------------------
    # Find Donors (Privacy-Preserving)
    # ------------------------------------------------------------------
    @app.route("/find-donors")
    def find_donors():
        blood_group = (request.args.get("blood_group") or "").strip().upper()
        city = (request.args.get("city") or "").strip()
        only_available = request.args.get("only_available", "1")

        query = """
            SELECT id, full_name, age, gender, blood_group, city,
                   is_available, contact_consent,
                   CASE WHEN contact_consent = 1 THEN phone ELSE NULL END AS public_phone,
                   CASE WHEN contact_consent = 1 THEN email ELSE NULL END AS public_email
            FROM donors
            WHERE 1 = 1
        """
        params: list = []

        if blood_group and blood_group in app.config["BLOOD_GROUPS"]:
            query += " AND blood_group = ?"
            params.append(blood_group)

        if city:
            query += " AND LOWER(city) LIKE LOWER(?)"
            params.append(f"%{city}%")

        if only_available == "1":
            query += " AND is_available = 1"

        query += " ORDER BY is_available DESC, contact_consent DESC, full_name ASC"

        db = get_db()
        donors = db.execute(query, params).fetchall()

        cities_rows = db.execute(
            "SELECT DISTINCT city FROM donors ORDER BY city ASC"
        ).fetchall()
        cities = [row["city"] for row in cities_rows]

        return render_template(
            "find_donors.html",
            donors=donors,
            cities=cities,
            selected_blood_group=blood_group,
            selected_city=city,
            only_available=only_available,
        )

    # ------------------------------------------------------------------
    # Blood Request Submission
    # ------------------------------------------------------------------
    @app.route("/request-blood", methods=["GET", "POST"])
    def request_blood():
        form_data = {
            "blood_group": (request.args.get("blood_group") or "").strip().upper(),
            "city": (request.args.get("city") or "").strip(),
        }

        if request.method == "POST":
            form_data = request.form.to_dict()
            cleaned, errors = validate_blood_request(form_data)
            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template("request_blood.html", form_data=form_data), 400

            db = get_db()
            cursor = db.execute(
                """
                INSERT INTO blood_requests (
                    patient_name, blood_group, required_units, hospital,
                    city, contact_details, urgency, notes, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
                """,
                (
                    cleaned["patient_name"],
                    cleaned["blood_group"],
                    cleaned["required_units"],
                    cleaned["hospital"],
                    cleaned["city"],
                    cleaned["contact_details"],
                    cleaned["urgency"],
                    cleaned["notes"],
                ),
            )
            db.commit()
            flash(
                f"Blood request #{cursor.lastrowid} submitted successfully! Status: Pending admin review.",
                "success",
            )
            return redirect(url_for("request_blood", submitted=cursor.lastrowid))

        submitted_id = request.args.get("submitted")
        submitted_request = None
        if submitted_id and submitted_id.isdigit():
            db = get_db()
            submitted_request = db.execute(
                """
                SELECT id, patient_name, blood_group, required_units, hospital, city, urgency, status, created_at
                FROM blood_requests WHERE id = ?
                """,
                (int(submitted_id),),
            ).fetchone()

        return render_template(
            "request_blood.html",
            form_data=form_data,
            submitted_request=submitted_request,
        )

    # ------------------------------------------------------------------
    # Admin Dashboard & Management Actions
    # ------------------------------------------------------------------
    @app.route("/admin/dashboard")
    @admin_required
    def admin_dashboard():
        db = get_db()
        status_filter = (request.args.get("status") or "All").strip()
        blood_filter = (request.args.get("blood_group") or "").strip().upper()
        appt_status_filter = (request.args.get("appt_status") or "All").strip()
        appt_date_filter = (request.args.get("appt_date") or "").strip()

        counts = {
            "total_donors": db.execute("SELECT COUNT(*) FROM donors").fetchone()[0],
            "available_donors": db.execute(
                "SELECT COUNT(*) FROM donors WHERE is_available = 1"
            ).fetchone()[0],
            "total_requests": db.execute("SELECT COUNT(*) FROM blood_requests").fetchone()[0],
            "pending_requests": db.execute(
                "SELECT COUNT(*) FROM blood_requests WHERE status = 'Pending'"
            ).fetchone()[0],
            "approved_requests": db.execute(
                "SELECT COUNT(*) FROM blood_requests WHERE status = 'Approved'"
            ).fetchone()[0],
            "fulfilled_requests": db.execute(
                "SELECT COUNT(*) FROM blood_requests WHERE status = 'Fulfilled'"
            ).fetchone()[0],
            "total_appointments": db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
            "confirmed_appointments": db.execute(
                "SELECT COUNT(*) FROM appointments WHERE status = 'Confirmed'"
            ).fetchone()[0],
        }

        req_query = "SELECT * FROM blood_requests WHERE 1 = 1"
        req_params: list = []
        if status_filter in app.config["REQUEST_STATUSES"]:
            req_query += " AND status = ?"
            req_params.append(status_filter)
        if blood_filter in app.config["BLOOD_GROUPS"]:
            req_query += " AND blood_group = ?"
            req_params.append(blood_filter)
        req_query += " ORDER BY created_at DESC, id DESC"
        blood_requests = db.execute(req_query, req_params).fetchall()

        donors = db.execute(
            "SELECT * FROM donors ORDER BY created_at DESC, id DESC"
        ).fetchall()

        time_slots = db.execute(
            "SELECT * FROM time_slots ORDER BY start_time ASC"
        ).fetchall()

        appt_query = """
            SELECT a.*, ts.label AS slot_label, dc.name AS centre_name, dc.city AS centre_city
            FROM appointments a
            JOIN time_slots ts ON ts.id = a.time_slot_id
            JOIN donation_centres dc ON dc.id = a.donation_centre_id
            WHERE 1 = 1
        """
        appt_params: list = []
        if appt_status_filter in app.config["APPOINTMENT_STATUSES"]:
            appt_query += " AND a.status = ?"
            appt_params.append(appt_status_filter)
        if appt_date_filter:
            appt_query += " AND a.appointment_date = ?"
            appt_params.append(appt_date_filter)
        appt_query += " ORDER BY a.appointment_date DESC, ts.start_time ASC, a.id DESC"
        appointments = db.execute(appt_query, appt_params).fetchall()

        return render_template(
            "admin_dashboard.html",
            counts=counts,
            blood_requests=blood_requests,
            donors=donors,
            time_slots=time_slots,
            appointments=appointments,
            status_filter=status_filter,
            blood_filter=blood_filter,
            appt_status_filter=appt_status_filter,
            appt_date_filter=appt_date_filter,
        )

    @app.route("/admin/requests/<int:request_id>/status", methods=["POST"])
    @admin_required
    def admin_update_request_status(request_id: int):
        new_status = (request.form.get("status") or "").strip()
        if new_status not in app.config["REQUEST_STATUSES"]:
            flash("Invalid request status selected.", "danger")
            return redirect(url_for("admin_dashboard"))

        db = get_db()
        result = db.execute(
            "UPDATE blood_requests SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_status, request_id),
        )
        db.commit()

        if result.rowcount == 0:
            flash("Blood request not found.", "warning")
        else:
            flash(f"Request #{request_id} marked as {new_status}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/requests/<int:request_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_request(request_id: int):
        db = get_db()
        result = db.execute("DELETE FROM blood_requests WHERE id = ?", (request_id,))
        db.commit()
        if result.rowcount == 0:
            flash("Blood request not found.", "warning")
        else:
            flash(f"Blood request #{request_id} removed.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/donors/<int:donor_id>/toggle-availability", methods=["POST"])
    @admin_required
    def admin_toggle_donor_availability(donor_id: int):
        db = get_db()
        donor = db.execute(
            "SELECT id, full_name, is_available FROM donors WHERE id = ?", (donor_id,)
        ).fetchone()
        if not donor:
            flash("Donor not found.", "warning")
            return redirect(url_for("admin_dashboard"))

        new_state = 0 if donor["is_available"] == 1 else 1
        db.execute(
            "UPDATE donors SET is_available = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_state, donor_id),
        )
        db.commit()
        flash(
            f"Donor '{donor['full_name']}' marked as {'Available' if new_state else 'Unavailable'}.",
            "success",
        )
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/donors/<int:donor_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_donor(donor_id: int):
        db = get_db()
        result = db.execute("DELETE FROM donors WHERE id = ?", (donor_id,))
        db.commit()
        if result.rowcount == 0:
            flash("Donor not found.", "warning")
        else:
            flash(f"Donor #{donor_id} deleted successfully.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/time-slots", methods=["POST"])
    @admin_required
    def admin_create_time_slot():
        cleaned, errors = validate_time_slot(request.form.to_dict())
        if errors:
            for err in errors:
                flash(err, "danger")
            return redirect(url_for("admin_dashboard"))

        db = get_db()
        existing = db.execute(
            "SELECT id FROM time_slots WHERE label = ? OR (start_time = ? AND end_time = ?)",
            (cleaned["label"], cleaned["start_time"], cleaned["end_time"]),
        ).fetchone()
        if existing:
            flash("A time slot with that label or time range already exists.", "warning")
            return redirect(url_for("admin_dashboard"))

        db.execute(
            """
            INSERT INTO time_slots (label, start_time, end_time, max_capacity, is_active)
            VALUES (?, ?, ?, ?, 1)
            """,
            (cleaned["label"], cleaned["start_time"], cleaned["end_time"], cleaned["max_capacity"]),
        )
        db.commit()
        flash(f"Time slot '{cleaned['label']}' added (capacity: {cleaned['max_capacity']}).", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/time-slots/<int:slot_id>/update", methods=["POST"])
    @admin_required
    def admin_update_time_slot(slot_id: int):
        db = get_db()
        slot = db.execute("SELECT * FROM time_slots WHERE id = ?", (slot_id,)).fetchone()
        if not slot:
            flash("Time slot not found.", "warning")
            return redirect(url_for("admin_dashboard"))

        capacity_raw = (request.form.get("max_capacity") or "").strip()
        is_active_raw = request.form.get("is_active")

        new_capacity = slot["max_capacity"]
        if capacity_raw:
            try:
                parsed_cap = int(capacity_raw)
                if parsed_cap < 1 or parsed_cap > 100:
                    flash("Maximum capacity must be between 1 and 100.", "danger")
                    return redirect(url_for("admin_dashboard"))
                new_capacity = parsed_cap
            except ValueError:
                flash("Please enter a valid numeric maximum capacity.", "danger")
                return redirect(url_for("admin_dashboard"))

        new_active = slot["is_active"]
        if is_active_raw in ("0", "1"):
            new_active = int(is_active_raw)

        db.execute(
            "UPDATE time_slots SET max_capacity = ?, is_active = ? WHERE id = ?",
            (new_capacity, new_active, slot_id),
        )
        db.commit()
        flash(f"Updated time slot '{slot['label']}'.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/appointments/<int:appointment_id>/status", methods=["POST"])
    @admin_required
    def admin_update_appointment_status(appointment_id: int):
        new_status = (request.form.get("status") or "").strip()
        if new_status not in app.config["APPOINTMENT_STATUSES"]:
            flash("Invalid appointment status selected.", "danger")
            return redirect(url_for("admin_dashboard"))

        db = get_db()
        result = db.execute(
            "UPDATE appointments SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_status, appointment_id),
        )
        db.commit()
        if result.rowcount == 0:
            flash("Appointment not found.", "warning")
        else:
            flash(f"Appointment #{appointment_id} marked as {new_status}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/appointments/<int:appointment_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_appointment(appointment_id: int):
        db = get_db()
        result = db.execute("DELETE FROM appointments WHERE id = ?", (appointment_id,))
        db.commit()
        if result.rowcount == 0:
            flash("Appointment not found.", "warning")
        else:
            flash(f"Appointment #{appointment_id} deleted.", "info")
        return redirect(url_for("admin_dashboard"))

    # ------------------------------------------------------------------
    # Error Handlers
    # ------------------------------------------------------------------
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html", error=error), 403

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("errors/404.html", error=error), 404

    @app.errorhandler(500)
    def internal_error(error):
        return render_template("errors/500.html", error=error), 500

    return app


app = create_app()

if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug)
