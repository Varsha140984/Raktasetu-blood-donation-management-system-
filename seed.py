"""Idempotent sample data seeding for testing and initial deployment."""

from werkzeug.security import generate_password_hash
from config import Config
from database import get_db


SAMPLE_DONORS = [
    {
        "full_name": "Aarav Sharma",
        "age": 26,
        "gender": "Male",
        "blood_group": "O+",
        "phone": "+91 9876543210",
        "email": "aarav.sharma@example.com",
        "city": "Bengaluru",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 1,
    },
    {
        "full_name": "Priya Nair",
        "age": 24,
        "gender": "Female",
        "blood_group": "A+",
        "phone": "+91 9823456712",
        "email": "priya.nair@example.com",
        "city": "Bengaluru",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 0,  # Privacy test: contact hidden publicly
    },
    {
        "full_name": "Rohan Verma",
        "age": 31,
        "gender": "Male",
        "blood_group": "B+",
        "phone": "+91 9811223344",
        "email": "rohan.verma@example.com",
        "city": "Mumbai",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 1,
    },
    {
        "full_name": "Sneha Reddy",
        "age": 28,
        "gender": "Female",
        "blood_group": "AB+",
        "phone": "+91 9900112233",
        "email": "sneha.reddy@example.com",
        "city": "Hyderabad",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 0,
    },
    {
        "full_name": "Vikram Patel",
        "age": 35,
        "gender": "Male",
        "blood_group": "O-",
        "phone": "+91 9765432109",
        "email": "vikram.patel@example.com",
        "city": "Pune",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 1,
    },
    {
        "full_name": "Ananya Iyer",
        "age": 22,
        "gender": "Female",
        "blood_group": "A-",
        "phone": "+91 9445566778",
        "email": "ananya.iyer@example.com",
        "city": "Chennai",
        "password": "Donor@123",
        "is_available": 0,
        "contact_consent": 0,
    },
    {
        "full_name": "Kabir Khan",
        "age": 29,
        "gender": "Male",
        "blood_group": "B-",
        "phone": "+91 9887766554",
        "email": "kabir.khan@example.com",
        "city": "Delhi",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 1,
    },
    {
        "full_name": "Meera Joshi",
        "age": 27,
        "gender": "Female",
        "blood_group": "AB-",
        "phone": "+91 9712345678",
        "email": "meera.joshi@example.com",
        "city": "Mumbai",
        "password": "Donor@123",
        "is_available": 1,
        "contact_consent": 0,
    },
]

SAMPLE_REQUESTS = [
    {
        "patient_name": "Ramesh Kulkarni",
        "blood_group": "O+",
        "required_units": 2,
        "hospital": "Manipal Hospital",
        "city": "Bengaluru",
        "contact_details": "+91 9845011223 (Suresh K.)",
        "urgency": "Urgent",
        "notes": "Scheduled cardiac surgery tomorrow morning.",
        "status": "Pending",
    },
    {
        "patient_name": "Lakshmi Menon",
        "blood_group": "A+",
        "required_units": 3,
        "hospital": "Apollo Hospital",
        "city": "Chennai",
        "contact_details": "+91 9444099887 (Deepak M.)",
        "urgency": "Critical",
        "notes": "Emergency trauma care in ICU Ward 4.",
        "status": "Pending",
    },
    {
        "patient_name": "Arjun Deshmukh",
        "blood_group": "B+",
        "required_units": 1,
        "hospital": "Lilavati Hospital",
        "city": "Mumbai",
        "contact_details": "+91 9820123456 (Neha D.)",
        "urgency": "Normal",
        "notes": "Pre-operative blood reserve.",
        "status": "Approved",
    },
    {
        "patient_name": "Fatima Begum",
        "blood_group": "O-",
        "required_units": 2,
        "hospital": "Yashoda Hospital",
        "city": "Hyderabad",
        "contact_details": "+91 9988776655 (Imran B.)",
        "urgency": "Urgent",
        "notes": "Rare O- negative units required.",
        "status": "Approved",
    },
    {
        "patient_name": "Sandeep Gupta",
        "blood_group": "AB+",
        "required_units": 1,
        "hospital": "AIIMS Hospital",
        "city": "Delhi",
        "contact_details": "+91 9810981098 (Pooja G.)",
        "urgency": "Normal",
        "notes": "Completed transfusion successfully.",
        "status": "Fulfilled",
    },
]

DEFAULT_TIME_SLOTS = [
    {"label": "9:00 AM – 10:00 AM", "start_time": "09:00", "end_time": "10:00", "max_capacity": 5},
    {"label": "10:00 AM – 11:00 AM", "start_time": "10:00", "end_time": "11:00", "max_capacity": 5},
    {"label": "11:00 AM – 12:00 PM", "start_time": "11:00", "end_time": "12:00", "max_capacity": 5},
    {"label": "2:00 PM – 3:00 PM", "start_time": "14:00", "end_time": "15:00", "max_capacity": 5},
    {"label": "3:00 PM – 4:00 PM", "start_time": "15:00", "end_time": "16:00", "max_capacity": 5},
]

DEFAULT_DONATION_CENTRES = [
    {"name": "RaktaSetu Central Blood Bank", "city": "Bengaluru", "address": "MG Road, Bengaluru"},
    {"name": "Manipal Hospital Blood Centre", "city": "Bengaluru", "address": "HAL Old Airport Rd, Bengaluru"},
    {"name": "Red Cross Blood Bank", "city": "Mumbai", "address": "Fort, Mumbai"},
    {"name": "Yashoda Hospital Blood Centre", "city": "Hyderabad", "address": "Somajiguda, Hyderabad"},
    {"name": "Sahyadri Blood Bank", "city": "Pune", "address": "Deccan Gymkhana, Pune"},
    {"name": "Apollo Blood Centre", "city": "Chennai", "address": "Greams Road, Chennai"},
    {"name": "AIIMS Main Blood Bank", "city": "Delhi", "address": "Ansari Nagar, New Delhi"},
]


def seed_database() -> None:
    """Insert default admin and sample donors/requests when tables are empty."""
    db = get_db()

    admin_count = db.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if admin_count == 0:
        db.execute(
            "INSERT INTO admins (name, email, password_hash) VALUES (?, ?, ?)",
            (
                "System Administrator",
                Config.DEFAULT_ADMIN_EMAIL,
                generate_password_hash(Config.DEFAULT_ADMIN_PASSWORD),
            ),
        )

    donor_count = db.execute("SELECT COUNT(*) FROM donors").fetchone()[0]
    if donor_count == 0:
        for donor in SAMPLE_DONORS:
            db.execute(
                """
                INSERT INTO donors (
                    full_name, age, gender, blood_group, phone, email,
                    city, password_hash, is_available, contact_consent
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    donor["full_name"],
                    donor["age"],
                    donor["gender"],
                    donor["blood_group"],
                    donor["phone"],
                    donor["email"],
                    donor["city"],
                    generate_password_hash(donor["password"]),
                    donor["is_available"],
                    donor["contact_consent"],
                ),
            )

    request_count = db.execute("SELECT COUNT(*) FROM blood_requests").fetchone()[0]
    if request_count == 0:
        for req in SAMPLE_REQUESTS:
            db.execute(
                """
                INSERT INTO blood_requests (
                    patient_name, blood_group, required_units, hospital,
                    city, contact_details, urgency, notes, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    req["patient_name"],
                    req["blood_group"],
                    req["required_units"],
                    req["hospital"],
                    req["city"],
                    req["contact_details"],
                    req["urgency"],
                    req["notes"],
                    req["status"],
                ),
            )

    slot_count = db.execute("SELECT COUNT(*) FROM time_slots").fetchone()[0]
    if slot_count == 0:
        for slot in DEFAULT_TIME_SLOTS:
            db.execute(
                """
                INSERT INTO time_slots (label, start_time, end_time, max_capacity, is_active)
                VALUES (?, ?, ?, ?, 1)
                """,
                (slot["label"], slot["start_time"], slot["end_time"], slot["max_capacity"]),
            )

    centre_count = db.execute("SELECT COUNT(*) FROM donation_centres").fetchone()[0]
    if centre_count == 0:
        for centre in DEFAULT_DONATION_CENTRES:
            db.execute(
                """
                INSERT INTO donation_centres (name, city, address, is_active)
                VALUES (?, ?, ?, 1)
                """,
                (centre["name"], centre["city"], centre["address"]),
            )

    db.commit()
