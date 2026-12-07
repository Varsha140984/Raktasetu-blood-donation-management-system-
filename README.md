# RaktaSetu — Blood Donation Management System

A full-stack, cloud-ready **Blood Donation Management System (RaktaSetu)** built with **Python Flask**, **SQLite**, **HTML5/CSS3/JavaScript**, and **Bootstrap 5**, designed for local execution and deployment on an **AWS EC2 Ubuntu** instance.

---

## Features

- **Home Page & Awareness**: Project overview, live donor/request metrics, blood donation awareness section, and a prominent **Donate Blood** call-to-action.
- **About & Compatibility Guide**: System overview, cloud architecture summary, and red-cell compatibility matrix.
- **Donor Registration**: Full input validation (client + server) for full name, age (18–65), gender, blood group, phone, email, city, password, and optional public contact consent.
- **Separate Donor & Admin Login**: Role-separated authentication (`/login` and `/admin/login`), salted password hashing (`werkzeug.security`), CSRF token validation, and Flask session management.
- **Donor Dashboard**: View profile details, update donor information and public contact consent, toggle donation availability (`Available` / `Unavailable`), and view matching active community requests.
- **Find Donors (Privacy-Preserving)**: Search donors by blood group and city. Donors' phone numbers and emails are **never exposed** unless the donor has explicitly enabled public contact consent.
- **Blood Request Portal**: Submit blood requests with patient name, blood group, required units (1–20), hospital, city, contact details, urgency level, and notes.
- **Admin Dashboard**: View total donors, total blood requests, pending requests, and approved requests; approve, fulfill, reject, or delete blood requests; toggle donor availability or remove donors.

---

## Project Structure

```text
BLOOD DONATION MANAGEMNET SYSTEM/
├── app.py                  # Flask application factory & routes
├── auth.py                 # Password hashing, CSRF protection & role decorators
├── config.py               # Environment configuration & domain constants
├── database.py             # SQLite connection lifecycle & schema creation
├── seed.py                 # Idempotent sample donors, requests & default admin
├── validators.py           # Server-side form validation helpers
├── wsgi.py                 # Gunicorn WSGI entry point for AWS EC2
├── requirements.txt        # Python dependencies
├── README.md               # Local & AWS EC2 setup instructions
├── instance/               # SQLite database storage (created at runtime)
├── static/
│   ├── css/style.css       # Red, white & light grey custom theme
│   └── js/main.js          # Client-side validation & UI helpers
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── about.html
│   ├── register.html
│   ├── login.html
│   ├── admin_login.html
│   ├── donor_dashboard.html
│   ├── find_donors.html
│   ├── request_blood.html
│   ├── admin_dashboard.html
│   └── errors/
│       ├── 403.html
│       ├── 404.html
│       └── 500.html
└── tests/
    └── test_app.py         # Automated verification test suite
```

---

## Default Sample Credentials (For Testing)

The database is automatically initialized and seeded with sample data on first run:

- **Admin Login** (`/admin/login`):
  - Email: `admin@bdms.org`
  - Password: `Admin@123`
- **Sample Donor Login** (`/login`):
  - Email: `aarav.sharma@example.com` (public contact enabled)
  - Email: `priya.nair@example.com` (public contact hidden)
  - Password: `Donor@123`

> **Note:** Change default credentials and set a strong `SECRET_KEY` environment variable before deploying to production.

---

## Running Locally

### Windows (PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

### Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Then open **http://127.0.0.1:5000** in your browser.

### Running the Automated Test Suite

```bash
python -m unittest discover -s tests -v
```

---

## Deploying on AWS EC2 (Ubuntu)

1. **Launch an EC2 Ubuntu Instance** (e.g., Ubuntu 22.04/24.04 LTS) and open inbound ports **22 (SSH)**, **80 (HTTP)**, and optionally **443 (HTTPS)** in the EC2 Security Group.

2. **Install system packages**:
   ```bash
   sudo apt update && sudo apt upgrade -y
   sudo apt install -y python3-pip python3-venv nginx git
   ```

3. **Clone / upload the project & set up the virtual environment**:
   ```bash
   cd /var/www
   sudo mkdir -p blood-donation && sudo chown $USER:$USER blood-donation
   # Copy project files into /var/www/blood-donation
   cd /var/www/blood-donation
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

4. **Test with Gunicorn**:
   ```bash
   export SECRET_KEY="replace-with-a-long-random-secret"
   gunicorn --workers 3 --bind 0.0.0.0:8000 wsgi:app
   ```

5. **Create a `systemd` service** (`/etc/systemd/system/bdms.service`):
   ```ini
   [Unit]
   Description=Gunicorn instance to serve Blood Donation Management System
   After=network.target

   [Service]
   User=www-data
   Group=www-data
   WorkingDirectory=/var/www/blood-donation
   Environment="PATH=/var/www/blood-donation/venv/bin"
   Environment="SECRET_KEY=replace-with-a-long-random-secret"
   Environment="ADMIN_EMAIL=admin@bdms.org"
   Environment="ADMIN_PASSWORD=StrongAdminPassword123!"
   ExecStart=/var/www/blood-donation/venv/bin/gunicorn --workers 3 --bind unix:bdms.sock -m 007 wsgi:app

   [Install]
   WantedBy=multi-user.target
   ```
   ```bash
   sudo chown -R www-data:www-data /var/www/blood-donation
   sudo systemctl daemon-reload
   sudo systemctl enable --now bdms
   ```

6. **Configure Nginx reverse proxy** (`/etc/nginx/sites-available/bdms`):
   ```nginx
   server {
       listen 80;
       server_name _;

       location / {
           include proxy_params;
           proxy_pass http://unix:/var/www/blood-donation/bdms.sock;
       }
   }
   ```
   ```bash
   sudo ln -s /etc/nginx/sites-available/bdms /etc/nginx/sites-enabled/
   sudo nginx -t
   sudo systemctl restart nginx
   ```

7. Visit `http://<EC2-PUBLIC-IP>/` (and `http://<EC2-PUBLIC-IP>/health` for health checks).
