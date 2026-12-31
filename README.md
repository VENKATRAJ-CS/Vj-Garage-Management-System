# Buddy's Garage Management System

A Flask + SQLAlchemy garage operations application for local Windows development. It includes login and roles, customer/vehicle/service records, job cards and status history, invoices with Indian GST splits, payment collection, inventory adjustments, suppliers, purchases data models, expenses, appointments, employees, reports, garage settings and PDF invoice export.

## Requirements
- Python 3.10+
- VS Code (recommended)
- Windows 10/11

## Windows setup
Open this folder in VS Code, then run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and replace `SECRET_KEY` with a long random value. SQLite is the default and the database file is created under `instance/garage.db` on first start.

Create the first administrator (interactive; no default password is shipped):

```powershell
python init_admin.py
```

Run:

```powershell
python run.py
```

Open http://127.0.0.1:5000 and sign in with the administrator credentials you just created.

If PowerShell blocks activation, use:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## MySQL
Install/use MySQL and set a SQLAlchemy URL in `.env`:

```env
DATABASE_URL=mysql+pymysql://garage_user:your_password@localhost/garage_db?charset=utf8mb4
```

Create the database and user in MySQL first. Do not commit `.env`.

## Database migrations
For an existing deployment:
```powershell
flask --app run.py db init
flask --app run.py db migrate -m "initial"
flask --app run.py db upgrade
```
The app calls `create_all()` for convenient first-run SQLite setup. For production, use migrations and take a backup before schema changes.

## Roles
- Admin: full access, settings and user creation.
- Manager: operational records, inventory, job cards and reports.
- Cashier: customer/vehicle records, invoices and payments.
- Mechanic: job card view and status updates.

Create additional accounts from **Users** while logged in as Admin. Change your password after first login.

## Important implementation notes
- GST calculation uses Decimal and rounds to two decimal places. Garage settings choose intra-state (CGST+SGST) or inter-state (IGST).
- PDF invoices are generated with ReportLab.
- Inventory stock adjustments are validated against negative stock and logged in stock movement history.
- All mutating forms use Flask-WTF CSRF protection.
- Use HTTPS and `COOKIE_SECURE=1` behind a correctly configured TLS reverse proxy in production.

## Current scope and limitations
This ZIP is a runnable first release, not a fully audited ERP. Purchase models are present but the purchase receiving workflow and purchase UI are not yet exposed. Invoice creation currently supports one line item per invoice; inventory is not automatically deducted from invoice items yet. Customer/vehicle/service/supplier/employee/expense modules provide create/list flows; edit/delete screens, rich filtering, CSV/XLSX exports, chart visualizations, notification centre, attachment uploads, backup/restore UI, and complete audit views remain future work. The dashboard and reports show database-backed operational totals, but do not claim full accounting-grade profit/loss. Mechanic-to-user assignment currently needs a consistent employee/user mapping before enforcing per-mechanic ownership. Configure secure secrets, HTTPS, backups, and database migrations before production use.

## Tests
```powershell
pytest -q
```

## Linux deployment outline
Use a virtual environment, install requirements, configure `.env` with a production secret and MySQL URL, run migrations, then serve with Gunicorn behind Nginx:
```bash
gunicorn -w 3 -b 127.0.0.1:8000 run:app
```
Serve static files through Nginx or Flask during initial deployment. Back up the database and uploads regularly.



https://vj-garage-management-system-production.up.railway.app/

user name ; ADMIN, VENKAT
PASSWORD: Kgcas@123456789

