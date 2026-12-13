"""End-to-end verification tests for the Blood Donation Management System."""

from datetime import date, timedelta
import os
import re
import tempfile
import unittest

from app import create_app


class BloodDonationAppTests(unittest.TestCase):
    """Test core routes, auth, privacy rules, validation, and admin workflows."""

    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": self.db_path,
                "SECRET_KEY": "test-secret-key",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _extract_csrf(self, html: str) -> str:
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        self.assertIsNotNone(match, "CSRF token should be present in form HTML")
        return match.group(1)

    def test_public_pages_and_health(self):
        for path in ("/", "/about", "/find-donors", "/request-blood", "/register", "/login", "/admin/login"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"GET {path} failed")

        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "healthy")

    def test_donor_privacy_without_consent(self):
        """Donors without contact_consent must not expose phone or email publicly."""
        resp = self.client.get("/find-donors?blood_group=A%2B&city=Bengaluru")
        html = resp.get_data(as_text=True)
        self.assertIn("Priya Nair", html)
        self.assertNotIn("9823456712", html)
        self.assertNotIn("priya.nair@example.com", html)
        self.assertIn("Contact Protected", html)

        # Donor with consent=1 should show contact
        resp_public = self.client.get("/find-donors?blood_group=O%2B&city=Bengaluru")
        html_public = resp_public.get_data(as_text=True)
        self.assertIn("Aarav Sharma", html_public)
        self.assertIn("9876543210", html_public)

    def test_donor_registration_validation_and_dashboard(self):
        get_reg = self.client.get("/register")
        csrf = self._extract_csrf(get_reg.get_data(as_text=True))

        # Invalid age (<18) should return 400
        bad_resp = self.client.post(
            "/register",
            data={
                "csrf_token": csrf,
                "full_name": "Young User",
                "age": "16",
                "gender": "Other",
                "blood_group": "O+",
                "phone": "9998887776",
                "email": "young@example.com",
                "city": "Kochi",
                "password": "Password123",
                "confirm_password": "Password123",
            },
        )
        self.assertEqual(bad_resp.status_code, 400)

        # Valid registration
        ok_resp = self.client.post(
            "/register",
            data={
                "csrf_token": csrf,
                "full_name": "Kavya Menon",
                "age": "25",
                "gender": "Female",
                "blood_group": "B+",
                "phone": "+91 9988771122",
                "email": "kavya.menon@example.com",
                "city": "Kochi",
                "password": "Password123",
                "confirm_password": "Password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn("Kavya Menon", ok_resp.get_data(as_text=True))

        # Toggle availability on dashboard
        dash_csrf = self._extract_csrf(ok_resp.get_data(as_text=True))
        toggle_resp = self.client.post(
            "/donor/availability",
            data={"csrf_token": dash_csrf, "is_available": "0"},
            follow_redirects=True,
        )
        self.assertIn("Currently Unavailable", toggle_resp.get_data(as_text=True))

        # Update profile
        profile_resp = self.client.post(
            "/donor/profile",
            data={
                "csrf_token": dash_csrf,
                "full_name": "Kavya Menon Updated",
                "age": "26",
                "gender": "Female",
                "blood_group": "B+",
                "phone": "+91 9988771122",
                "city": "Trivandrum",
                "contact_consent": "on",
            },
            follow_redirects=True,
        )
        profile_html = profile_resp.get_data(as_text=True)
        self.assertIn("Kavya Menon Updated", profile_html)
        self.assertIn("Trivandrum", profile_html)

    def test_blood_request_submission_and_admin_workflow(self):
        # Submit a new blood request
        req_page = self.client.get("/request-blood")
        csrf = self._extract_csrf(req_page.get_data(as_text=True))

        submit_resp = self.client.post(
            "/request-blood",
            data={
                "csrf_token": csrf,
                "patient_name": "Mohan Rao",
                "blood_group": "AB-",
                "required_units": "2",
                "hospital": "Fortis Hospital",
                "city": "Bengaluru",
                "contact_details": "+91 9845123456",
                "urgency": "Urgent",
                "notes": "Needed by evening",
            },
            follow_redirects=True,
        )
        self.assertEqual(submit_resp.status_code, 200)
        self.assertIn("Mohan Rao", submit_resp.get_data(as_text=True))

        # Unauthenticated admin dashboard redirects to admin login
        unauth = self.client.get("/admin/dashboard")
        self.assertEqual(unauth.status_code, 302)
        self.assertIn("/admin/login", unauth.headers["Location"])

        # Donor login cannot access admin dashboard
        donor_login_page = self.client.get("/login")
        donor_csrf = self._extract_csrf(donor_login_page.get_data(as_text=True))
        self.client.post(
            "/login",
            data={
                "csrf_token": donor_csrf,
                "email": "aarav.sharma@example.com",
                "password": "Donor@123",
            },
        )
        forbidden_admin = self.client.get("/admin/dashboard")
        self.assertEqual(forbidden_admin.status_code, 302)

        # Admin login & request approval
        admin_login_page = self.client.get("/admin/login")
        admin_csrf = self._extract_csrf(admin_login_page.get_data(as_text=True))
        admin_resp = self.client.post(
            "/admin/login",
            data={
                "csrf_token": admin_csrf,
                "email": "admin@bdms.org",
                "password": "Admin@123",
            },
            follow_redirects=True,
        )
        admin_html = admin_resp.get_data(as_text=True)
        self.assertIn("Admin Dashboard", admin_html)
        self.assertIn("Total Donors", admin_html)
        self.assertIn("Mohan Rao", admin_html)

        # Approve request #6 (5 seeded + 1 created)
        dash_csrf = self._extract_csrf(admin_html)
        approve_resp = self.client.post(
            "/admin/requests/6/status",
            data={"csrf_token": dash_csrf, "status": "Approved"},
            follow_redirects=True,
        )
        self.assertIn("Request #6 marked as Approved", approve_resp.get_data(as_text=True))

    def test_donor_appointment_booking_past_duplicate_and_cancel(self):
        # Unauthenticated donor cannot access appointments
        unauth = self.client.get("/donor/appointments")
        self.assertEqual(unauth.status_code, 302)
        self.assertIn("/login", unauth.headers["Location"])

        # Login as Aarav Sharma (O+, Bengaluru)
        login_page = self.client.get("/login")
        csrf = self._extract_csrf(login_page.get_data(as_text=True))
        self.client.post(
            "/login",
            data={
                "csrf_token": csrf,
                "email": "aarav.sharma@example.com",
                "password": "Donor@123",
            },
            follow_redirects=True,
        )

        appt_page = self.client.get("/donor/appointments")
        self.assertEqual(appt_page.status_code, 200)
        html = appt_page.get_data(as_text=True)
        self.assertIn("Aarav Sharma", html)
        self.assertIn("O+", html)
        self.assertIn("9:00 AM", html)

        appt_csrf = self._extract_csrf(html)
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()

        # Past date booking should be rejected
        past_resp = self.client.post(
            "/donor/appointments",
            data={
                "csrf_token": appt_csrf,
                "contact_number": "+91 9876543210",
                "donation_centre_id": "1",
                "appointment_date": yesterday,
                "time_slot_id": "1",
            },
        )
        self.assertEqual(past_resp.status_code, 400)
        self.assertIn("cannot be in the past", past_resp.get_data(as_text=True))

        # Valid future booking succeeds
        ok_resp = self.client.post(
            "/donor/appointments",
            data={
                "csrf_token": appt_csrf,
                "contact_number": "+91 9876543210",
                "donation_centre_id": "1",
                "appointment_date": tomorrow,
                "time_slot_id": "1",
                "notes": "Morning donation",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn("Appointment confirmed", ok_resp.get_data(as_text=True))

        # API reflects reduced remaining capacity (5 -> 4)
        api_resp = self.client.get(f"/api/appointments/slots?date={tomorrow}&centre_id=1")
        self.assertEqual(api_resp.status_code, 200)
        slots_data = api_resp.get_json()["slots"]
        slot_1 = next(s for s in slots_data if s["id"] == 1)
        self.assertEqual(slot_1["remaining"], 4)

        # Duplicate booking on same date/slot is prevented
        dup_resp = self.client.post(
            "/donor/appointments",
            data={
                "csrf_token": appt_csrf,
                "contact_number": "+91 9876543210",
                "donation_centre_id": "1",
                "appointment_date": tomorrow,
                "time_slot_id": "1",
            },
        )
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn("already have an appointment", dup_resp.get_data(as_text=True))

        # Cancel appointment frees capacity back to 5
        cancel_resp = self.client.post(
            "/donor/appointments/1/cancel",
            data={"csrf_token": appt_csrf},
            follow_redirects=True,
        )
        self.assertEqual(cancel_resp.status_code, 200)
        self.assertIn("has been cancelled", cancel_resp.get_data(as_text=True))

        api_after = self.client.get(f"/api/appointments/slots?date={tomorrow}&centre_id=1")
        slot_1_after = next(s for s in api_after.get_json()["slots"] if s["id"] == 1)
        self.assertEqual(slot_1_after["remaining"], 5)

    def test_admin_time_slot_capacity_and_enforcement(self):
        # Admin logs in and sets slot #2 max_capacity = 1, and adds a new slot
        admin_login_page = self.client.get("/admin/login")
        admin_csrf = self._extract_csrf(admin_login_page.get_data(as_text=True))
        admin_resp = self.client.post(
            "/admin/login",
            data={
                "csrf_token": admin_csrf,
                "email": "admin@bdms.org",
                "password": "Admin@123",
            },
            follow_redirects=True,
        )
        dash_csrf = self._extract_csrf(admin_resp.get_data(as_text=True))

        cap_resp = self.client.post(
            "/admin/time-slots/2/update",
            data={"csrf_token": dash_csrf, "max_capacity": "1"},
            follow_redirects=True,
        )
        self.assertEqual(cap_resp.status_code, 200)
        self.assertIn("Updated time slot", cap_resp.get_data(as_text=True))

        add_slot_resp = self.client.post(
            "/admin/time-slots",
            data={
                "csrf_token": dash_csrf,
                "start_time": "16:00",
                "end_time": "17:00",
                "max_capacity": "3",
            },
            follow_redirects=True,
        )
        self.assertEqual(add_slot_resp.status_code, 200)
        self.assertIn("4:00 PM", add_slot_resp.get_data(as_text=True))

        # Donor 1 books slot #2 for future date
        tomorrow = (date.today() + timedelta(days=2)).isoformat()
        login_page = self.client.get("/login")
        d1_csrf = self._extract_csrf(login_page.get_data(as_text=True))
        self.client.post(
            "/login",
            data={
                "csrf_token": d1_csrf,
                "email": "aarav.sharma@example.com",
                "password": "Donor@123",
            },
        )
        appt_page = self.client.get("/donor/appointments")
        appt_csrf = self._extract_csrf(appt_page.get_data(as_text=True))
        book1 = self.client.post(
            "/donor/appointments",
            data={
                "csrf_token": appt_csrf,
                "contact_number": "+91 9876543210",
                "donation_centre_id": "1",
                "appointment_date": tomorrow,
                "time_slot_id": "2",
            },
            follow_redirects=True,
        )
        self.assertIn("Appointment confirmed", book1.get_data(as_text=True))

        # Donor 2 tries to book same slot #2 at centre 1 on same date -> blocked by capacity
        self.client.post("/logout", data={"csrf_token": appt_csrf})
        login_page2 = self.client.get("/login")
        d2_csrf = self._extract_csrf(login_page2.get_data(as_text=True))
        self.client.post(
            "/login",
            data={
                "csrf_token": d2_csrf,
                "email": "priya.nair@example.com",
                "password": "Donor@123",
            },
        )
        appt_page2 = self.client.get("/donor/appointments")
        appt_csrf2 = self._extract_csrf(appt_page2.get_data(as_text=True))
        book2 = self.client.post(
            "/donor/appointments",
            data={
                "csrf_token": appt_csrf2,
                "contact_number": "+91 9823456712",
                "donation_centre_id": "1",
                "appointment_date": tomorrow,
                "time_slot_id": "2",
            },
        )
        self.assertEqual(book2.status_code, 400)
        self.assertIn("already full", book2.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
