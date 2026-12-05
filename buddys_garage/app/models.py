from datetime import datetime, date
from decimal import Decimal
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db

class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class User(UserMixin, TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="Manager")
    active = db.Column(db.Boolean, default=True, nullable=False)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Customer(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False, unique=True, index=True)
    email = db.Column(db.String(120))
    address = db.Column(db.String(255))
    city = db.Column(db.String(80))
    state = db.Column(db.String(80))
    pincode = db.Column(db.String(12))
    vehicles = db.relationship("Vehicle", backref="customer", cascade="all, delete-orphan")

class Vehicle(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False, index=True)
    registration = db.Column(db.String(24), unique=True, nullable=False, index=True)
    brand = db.Column(db.String(80), nullable=False)
    model = db.Column(db.String(80), nullable=False)
    year = db.Column(db.Integer)
    fuel_type = db.Column(db.String(30))
    category = db.Column(db.String(50))
    chassis_number = db.Column(db.String(80))
    engine_number = db.Column(db.String(80))
    odometer = db.Column(db.Integer, default=0)

class Service(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text)
    labour_charge = db.Column(db.Numeric(12,2), default=0)
    duration = db.Column(db.String(50))
    gst_rate = db.Column(db.Numeric(5,2), default=18)
    active = db.Column(db.Boolean, default=True)

class Employee(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    designation = db.Column(db.String(80))
    joining_date = db.Column(db.Date)
    salary = db.Column(db.Numeric(12,2), default=0)
    active = db.Column(db.Boolean, default=True)

class Product(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    category = db.Column(db.String(80))
    brand = db.Column(db.String(80))
    purchase_price = db.Column(db.Numeric(12,2), default=0)
    selling_price = db.Column(db.Numeric(12,2), default=0)
    gst_rate = db.Column(db.Numeric(5,2), default=18)
    stock = db.Column(db.Integer, default=0, nullable=False)
    min_stock = db.Column(db.Integer, default=1, nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey("supplier.id"))

class Supplier(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    contact_person = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(255))
    gstin = db.Column(db.String(20))
    notes = db.Column(db.Text)

class JobCard(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.String(30), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicle.id"), nullable=False)
    mechanic_id = db.Column(db.Integer, db.ForeignKey("employee.id"))
    complaint = db.Column(db.Text, nullable=False)
    inspection = db.Column(db.Text)
    notes = db.Column(db.Text)
    status = db.Column(db.String(30), default="Received", nullable=False)
    expected_date = db.Column(db.Date)
    customer = db.relationship("Customer")
    vehicle = db.relationship("Vehicle")
    mechanic = db.relationship("Employee")
    history = db.relationship("JobStatusHistory", backref="job", cascade="all, delete-orphan", order_by="JobStatusHistory.created_at")

class JobStatusHistory(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_card_id = db.Column(db.Integer, db.ForeignKey("job_card.id"), nullable=False)
    status = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text)

class Invoice(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.String(30), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicle.id"))
    job_card_id = db.Column(db.Integer, db.ForeignKey("job_card.id"))
    invoice_date = db.Column(db.Date, default=date.today, nullable=False)
    subtotal = db.Column(db.Numeric(12,2), nullable=False)
    discount = db.Column(db.Numeric(12,2), default=0)
    taxable = db.Column(db.Numeric(12,2), nullable=False)
    cgst = db.Column(db.Numeric(12,2), default=0)
    sgst = db.Column(db.Numeric(12,2), default=0)
    igst = db.Column(db.Numeric(12,2), default=0)
    total = db.Column(db.Numeric(12,2), nullable=False)
    paid = db.Column(db.Numeric(12,2), default=0)
    status = db.Column(db.String(20), default="Unpaid")
    customer = db.relationship("Customer")
    vehicle = db.relationship("Vehicle")
    items = db.relationship("InvoiceItem", backref="invoice", cascade="all, delete-orphan")
    payments = db.relationship("Payment", backref="invoice", cascade="all, delete-orphan")

class InvoiceItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoice.id"), nullable=False)
    description = db.Column(db.String(180), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(12,2), nullable=False)
    gst_rate = db.Column(db.Numeric(5,2), default=18)
    line_total = db.Column(db.Numeric(12,2), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"))

class Payment(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoice.id"), nullable=False)
    amount = db.Column(db.Numeric(12,2), nullable=False)
    method = db.Column(db.String(30), nullable=False)
    reference = db.Column(db.String(100))
    payment_date = db.Column(db.Date, default=date.today, nullable=False)

class StockMovement(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    movement_type = db.Column(db.String(20), nullable=False)
    reference = db.Column(db.String(80))
    product = db.relationship("Product")

class Purchase(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("supplier.id"), nullable=False)
    reference = db.Column(db.String(80), unique=True, nullable=False)
    purchase_date = db.Column(db.Date, default=date.today)
    status = db.Column(db.String(20), default="Received")
    total = db.Column(db.Numeric(12,2), default=0)
    supplier = db.relationship("Supplier")
    items = db.relationship("PurchaseItem", backref="purchase", cascade="all, delete-orphan")

class PurchaseItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey("purchase.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(12,2), nullable=False)
    product = db.relationship("Product")

class Expense(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(255))
    amount = db.Column(db.Numeric(12,2), nullable=False)
    expense_date = db.Column(db.Date, default=date.today, nullable=False)
    method = db.Column(db.String(30), default="Cash")

class Appointment(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicle.id"), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey("service.id"), nullable=False)
    mechanic_id = db.Column(db.Integer, db.ForeignKey("employee.id"))
    scheduled_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default="Booked")
    notes = db.Column(db.Text)
    customer = db.relationship("Customer")
    vehicle = db.relationship("Vehicle")
    service = db.relationship("Service")
    mechanic = db.relationship("Employee")

class GarageSettings(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    garage_name = db.Column(db.String(120), default="Buddy's Garage")
    address = db.Column(db.String(255), default="")
    phone = db.Column(db.String(20), default="")
    email = db.Column(db.String(120), default="")
    gstin = db.Column(db.String(20), default="")
    state = db.Column(db.String(80), default="Tamil Nadu")
    invoice_prefix = db.Column(db.String(12), default="BG")
    intra_state = db.Column(db.Boolean, default=True)

class AuditLog(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    action = db.Column(db.String(120), nullable=False)
    details = db.Column(db.Text)
