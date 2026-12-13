"""Server-side validation helpers for forms and user inputs."""

from datetime import date, datetime
import re
from config import Config

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_DIGITS_REGEX = re.compile(r"\D+")
TIME_24H_REGEX = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def normalize_phone(raw_phone: str) -> str:
    """Return a trimmed phone string if valid, or raw trimmed string."""
    return (raw_phone or "").strip()


def is_valid_phone(raw_phone: str) -> bool:
    """Validate that a phone number contains 10 to 15 digits."""
    digits = PHONE_DIGITS_REGEX.sub("", (raw_phone or "").strip())
    return 10 <= len(digits) <= 15


def is_valid_email(email: str) -> bool:
    """Validate email syntax."""
    return bool(EMAIL_REGEX.match((email or "").strip()))


def validate_donor_registration(form_data: dict) -> tuple[dict, list[str]]:
    """Validate donor registration fields and return (cleaned_data, errors)."""
    errors: list[str] = []

    full_name = (form_data.get("full_name") or "").strip()
    age_raw = (form_data.get("age") or "").strip()
    gender = (form_data.get("gender") or "").strip()
    blood_group = (form_data.get("blood_group") or "").strip().upper()
    phone = normalize_phone(form_data.get("phone"))
    email = (form_data.get("email") or "").strip().lower()
    city = (form_data.get("city") or "").strip()
    password = form_data.get("password") or ""
    confirm_password = form_data.get("confirm_password") or ""
    contact_consent = 1 if form_data.get("contact_consent") in ("on", "1", "true", "yes") else 0

    if len(full_name) < 2 or len(full_name) > 100:
        errors.append("Full name must be between 2 and 100 characters.")

    age = None
    try:
        age = int(age_raw)
        if age < 18 or age > 65:
            errors.append("Donor age must be between 18 and 65 years.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid numeric age (18–65).")

    if gender not in Config.GENDERS:
        errors.append("Please select a valid gender.")

    if blood_group not in Config.BLOOD_GROUPS:
        errors.append("Please select a valid blood group.")

    if not is_valid_phone(phone):
        errors.append("Phone number must contain 10 to 15 digits.")

    if not is_valid_email(email):
        errors.append("Please enter a valid email address.")

    if len(city) < 2 or len(city) > 80:
        errors.append("City must be between 2 and 80 characters.")

    if len(password) < 6:
        errors.append("Password must be at least 6 characters long.")
    elif confirm_password and password != confirm_password:
        errors.append("Password and confirm password do not match.")
    elif "confirm_password" in form_data and password != confirm_password:
        errors.append("Password and confirm password do not match.")

    cleaned = {
        "full_name": full_name,
        "age": age,
        "gender": gender,
        "blood_group": blood_group,
        "phone": phone,
        "email": email,
        "city": city,
        "password": password,
        "contact_consent": contact_consent,
    }
    return cleaned, errors


def validate_donor_profile_update(form_data: dict) -> tuple[dict, list[str]]:
    """Validate donor profile update fields (without password)."""
    errors: list[str] = []

    full_name = (form_data.get("full_name") or "").strip()
    age_raw = (form_data.get("age") or "").strip()
    gender = (form_data.get("gender") or "").strip()
    blood_group = (form_data.get("blood_group") or "").strip().upper()
    phone = normalize_phone(form_data.get("phone"))
    city = (form_data.get("city") or "").strip()
    contact_consent = 1 if form_data.get("contact_consent") in ("on", "1", "true", "yes") else 0

    if len(full_name) < 2 or len(full_name) > 100:
        errors.append("Full name must be between 2 and 100 characters.")

    age = None
    try:
        age = int(age_raw)
        if age < 18 or age > 65:
            errors.append("Donor age must be between 18 and 65 years.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid numeric age (18–65).")

    if gender not in Config.GENDERS:
        errors.append("Please select a valid gender.")

    if blood_group not in Config.BLOOD_GROUPS:
        errors.append("Please select a valid blood group.")

    if not is_valid_phone(phone):
        errors.append("Phone number must contain 10 to 15 digits.")

    if len(city) < 2 or len(city) > 80:
        errors.append("City must be between 2 and 80 characters.")

    cleaned = {
        "full_name": full_name,
        "age": age,
        "gender": gender,
        "blood_group": blood_group,
        "phone": phone,
        "city": city,
        "contact_consent": contact_consent,
    }
    return cleaned, errors


def validate_blood_request(form_data: dict) -> tuple[dict, list[str]]:
    """Validate blood request submission fields."""
    errors: list[str] = []

    patient_name = (form_data.get("patient_name") or "").strip()
    blood_group = (form_data.get("blood_group") or "").strip().upper()
    units_raw = (form_data.get("required_units") or "").strip()
    hospital = (form_data.get("hospital") or "").strip()
    city = (form_data.get("city") or "").strip()
    contact_details = (form_data.get("contact_details") or "").strip()
    urgency = (form_data.get("urgency") or "Normal").strip()
    notes = (form_data.get("notes") or "").strip()

    if len(patient_name) < 2 or len(patient_name) > 100:
        errors.append("Patient name must be between 2 and 100 characters.")

    if blood_group not in Config.BLOOD_GROUPS:
        errors.append("Please select a valid blood group.")

    required_units = None
    try:
        required_units = int(units_raw)
        if required_units < 1 or required_units > 20:
            errors.append("Required units must be between 1 and 20.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid number of required units (1–20).")

    if len(hospital) < 2 or len(hospital) > 150:
        errors.append("Hospital name must be between 2 and 150 characters.")

    if len(city) < 2 or len(city) > 80:
        errors.append("City must be between 2 and 80 characters.")

    if len(contact_details) < 7 or len(contact_details) > 150:
        errors.append("Please provide valid contact details (phone number or email, min 7 chars).")

    if urgency not in Config.URGENCY_LEVELS:
        urgency = "Normal"

    if len(notes) > 500:
        errors.append("Additional notes cannot exceed 500 characters.")

    cleaned = {
        "patient_name": patient_name,
        "blood_group": blood_group,
        "required_units": required_units,
        "hospital": hospital,
        "city": city,
        "contact_details": contact_details,
        "urgency": urgency,
        "notes": notes,
    }
    return cleaned, errors


def format_time_range_label(start_time: str, end_time: str) -> str:
    """Format 24-hour HH:MM start and end times into e.g. '9:00 AM – 10:00 AM'."""
    start_dt = datetime.strptime(start_time, "%H:%M")
    end_dt = datetime.strptime(end_time, "%H:%M")
    start_str = start_dt.strftime("%I:%M %p").lstrip("0")
    end_str = end_dt.strftime("%I:%M %p").lstrip("0")
    return f"{start_str} – {end_str}"


def validate_appointment_booking(
    form_data: dict, today_date: date | None = None
) -> tuple[dict, list[str]]:
    """Validate donor appointment booking fields."""
    errors: list[str] = []
    today_val = today_date or date.today()

    contact_number = normalize_phone(form_data.get("contact_number"))
    appointment_date_raw = (form_data.get("appointment_date") or "").strip()
    time_slot_raw = (form_data.get("time_slot_id") or "").strip()
    centre_raw = (form_data.get("donation_centre_id") or "").strip()
    notes = (form_data.get("notes") or "").strip()

    if not is_valid_phone(contact_number):
        errors.append("Contact number must contain 10 to 15 digits.")

    parsed_date = None
    try:
        parsed_date = datetime.strptime(appointment_date_raw, "%Y-%m-%d").date()
        if parsed_date < today_val:
            errors.append("Appointment date cannot be in the past.")
    except ValueError:
        errors.append("Please select a valid preferred donation date.")

    time_slot_id = None
    try:
        time_slot_id = int(time_slot_raw)
        if time_slot_id <= 0:
            raise ValueError
    except (ValueError, TypeError):
        errors.append("Please select a valid time slot.")

    donation_centre_id = None
    try:
        donation_centre_id = int(centre_raw)
        if donation_centre_id <= 0:
            raise ValueError
    except (ValueError, TypeError):
        errors.append("Please select a valid donation centre.")

    if len(notes) > 300:
        errors.append("Notes cannot exceed 300 characters.")

    cleaned = {
        "contact_number": contact_number,
        "appointment_date": appointment_date_raw if parsed_date else "",
        "parsed_date": parsed_date,
        "time_slot_id": time_slot_id,
        "donation_centre_id": donation_centre_id,
        "notes": notes,
    }
    return cleaned, errors


def validate_time_slot(form_data: dict) -> tuple[dict, list[str]]:
    """Validate time slot creation fields."""
    errors: list[str] = []

    start_time = (form_data.get("start_time") or "").strip()
    end_time = (form_data.get("end_time") or "").strip()
    label = (form_data.get("label") or "").strip()
    capacity_raw = (form_data.get("max_capacity") or "").strip()

    if not TIME_24H_REGEX.match(start_time):
        errors.append("Start time must be a valid 24-hour time (HH:MM).")
    if not TIME_24H_REGEX.match(end_time):
        errors.append("End time must be a valid 24-hour time (HH:MM).")
    if TIME_24H_REGEX.match(start_time) and TIME_24H_REGEX.match(end_time) and start_time >= end_time:
        errors.append("End time must be after start time.")

    if not label and TIME_24H_REGEX.match(start_time) and TIME_24H_REGEX.match(end_time):
        label = format_time_range_label(start_time, end_time)
    elif len(label) < 3 or len(label) > 80:
        errors.append("Slot label must be between 3 and 80 characters.")

    max_capacity = None
    try:
        max_capacity = int(capacity_raw)
        if max_capacity < 1 or max_capacity > 100:
            errors.append("Maximum capacity must be between 1 and 100.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid numeric maximum capacity (1–100).")

    cleaned = {
        "label": label,
        "start_time": start_time,
        "end_time": end_time,
        "max_capacity": max_capacity,
    }
    return cleaned, errors
