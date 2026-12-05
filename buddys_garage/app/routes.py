from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
from io import BytesIO
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, make_response, send_file
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import func
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from .extensions import db
from .models import *

ROLES = ("Admin", "Manager", "Cashier", "Mechanic")
STATUSES = ("Received", "Inspection", "In Progress", "Waiting for Parts", "Completed", "Delivered")

def roles_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return deco

def audit(action, details=""):
    db.session.add(AuditLog(user_id=current_user.id if current_user.is_authenticated else None, action=action, details=details))

def money(value):
    return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def register_routes(app):
    auth = Blueprint("auth", __name__)
    main = Blueprint("main", __name__)

    @auth.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = User.query.filter_by(username=request.form.get("username", "").strip()).first()
            if user and user.active and user.check_password(request.form.get("password", "")):
                login_user(user)
                return redirect(url_for("main.dashboard"))
            flash("Invalid username or password.", "danger")
        return render_template("login.html")

    @auth.route("/logout", methods=["POST"])
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("auth.login"))

    @auth.route("/change-password", methods=["GET", "POST"])
    @login_required
    def change_password():
        if request.method == "POST":
            old = request.form.get("old_password", "")
            new = request.form.get("new_password", "")
            if not current_user.check_password(old):
                flash("Current password is incorrect.", "danger")
            elif len(new) < 10:
                flash("Use at least 10 characters for the new password.", "danger")
            else:
                current_user.set_password(new)
                db.session.commit()
                flash("Password changed.", "success")
                return redirect(url_for("main.dashboard"))
        return render_template("change_password.html")

    @main.route("/")
    @login_required
    def dashboard():
        today = date.today()
        month_start = today.replace(day=1)
        revenue_today = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.payment_date == today).scalar()
        revenue_month = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.payment_date >= month_start).scalar()
        stats = {
            "customers": Customer.query.count(), "vehicles": Vehicle.query.count(),
            "services": Service.query.filter_by(active=True).count(),
            "appointments": Appointment.query.filter(func.date(Appointment.scheduled_at) == today).count(),
            "pending_jobs": JobCard.query.filter(JobCard.status.notin_(["Completed", "Delivered"])).count(),
            "completed_jobs": JobCard.query.filter_by(status="Completed").count(),
            "revenue_today": money(revenue_today), "revenue_month": money(revenue_month),
            "pending_payments": Invoice.query.filter(Invoice.total > Invoice.paid).count(),
            "products": Product.query.count(),
            "low_stock": Product.query.filter(Product.stock <= Product.min_stock).count()
        }
        return render_template("dashboard.html", stats=stats,
            invoices=Invoice.query.order_by(Invoice.created_at.desc()).limit(6).all(),
            jobs=JobCard.query.order_by(JobCard.created_at.desc()).limit(6).all())

    @main.route("/customers", methods=["GET", "POST"])
    @roles_required("Admin", "Manager", "Cashier")
    def customers():
        if request.method == "POST":
            name, phone = request.form.get("name", "").strip(), request.form.get("phone", "").strip()
            if not name or not phone:
                flash("Customer name and phone are required.", "danger")
            elif Customer.query.filter_by(phone=phone).first():
                flash("A customer with this phone already exists.", "danger")
            else:
                c = Customer(name=name, phone=phone, email=request.form.get("email") or None,
                    address=request.form.get("address"), city=request.form.get("city"),
                    state=request.form.get("state"), pincode=request.form.get("pincode"))
                db.session.add(c); audit("Customer created", phone); db.session.commit()
                flash("Customer created.", "success")
            return redirect(url_for("main.customers"))
        q = request.args.get("q", "")
        rows = Customer.query.filter((Customer.name.ilike(f"%{q}%")) | (Customer.phone.ilike(f"%{q}%"))).order_by(Customer.name).all() if q else Customer.query.order_by(Customer.name).all()
        return render_template("list.html", title="Customers", rows=rows, fields=["name","phone","email","city"], add_fields=[("name","Customer name","text"),("phone","Phone","text"),("email","Email","email"),("address","Address","text"),("city","City","text"),("state","State","text"),("pincode","Pincode","text")], endpoint="customers")

    @main.route("/vehicles", methods=["GET", "POST"])
    @roles_required("Admin", "Manager", "Cashier")
    def vehicles():
        if request.method == "POST":
            reg = request.form.get("registration", "").strip().upper()
            if Vehicle.query.filter_by(registration=reg).first():
                flash("Registration number already exists.", "danger")
            else:
                v = Vehicle(customer_id=int(request.form["customer_id"]), registration=reg,
                    brand=request.form["brand"], model=request.form["model"],
                    year=int(request.form.get("year") or 0) or None,
                    fuel_type=request.form.get("fuel_type"), category=request.form.get("category"),
                    odometer=int(request.form.get("odometer") or 0))
                db.session.add(v); audit("Vehicle created", reg); db.session.commit()
                flash("Vehicle created.", "success")
            return redirect(url_for("main.vehicles"))
        q=request.args.get("q","")
        rows=Vehicle.query.filter(Vehicle.registration.ilike(f"%{q}%")).all() if q else Vehicle.query.all()
        return render_template("list.html", title="Vehicles", rows=rows, fields=["registration","brand","model","customer"], add_fields=[("customer_id","Customer ID","number"),("registration","Registration","text"),("brand","Brand","text"),("model","Model","text"),("year","Year","number"),("fuel_type","Fuel type","text"),("category","Category","text"),("odometer","Odometer","number")], endpoint="vehicles")

    @main.route("/services", methods=["GET", "POST"])
    @roles_required("Admin", "Manager")
    def services():
        if request.method=="POST":
            s=Service(name=request.form["name"].strip(),description=request.form.get("description"),
                labour_charge=money(request.form.get("labour_charge")),duration=request.form.get("duration"),
                gst_rate=money(request.form.get("gst_rate") or 18))
            db.session.add(s); audit("Service created",s.name); db.session.commit()
            flash("Service created.","success"); return redirect(url_for("main.services"))
        rows=Service.query.order_by(Service.name).all()
        return render_template("list.html",title="Services",rows=rows,fields=["name","labour_charge","duration","gst_rate"],add_fields=[("name","Service name","text"),("description","Description","text"),("labour_charge","Labour charge","number"),("duration","Duration","text"),("gst_rate","GST %","number")],endpoint="services")

    @main.route("/job-cards", methods=["GET", "POST"])
    @roles_required("Admin", "Manager", "Mechanic")
    def job_cards():
        if request.method=="POST":
            number=f"JOB-{date.today():%y%m%d}-{(JobCard.query.count()+1):04d}"
            j=JobCard(number=number,customer_id=int(request.form["customer_id"]),vehicle_id=int(request.form["vehicle_id"]),
                complaint=request.form["complaint"],inspection=request.form.get("inspection"),
                expected_date=datetime.strptime(request.form["expected_date"],"%Y-%m-%d").date() if request.form.get("expected_date") else None)
            db.session.add(j); db.session.flush()
            db.session.add(JobStatusHistory(job_card_id=j.id,status="Received",note="Job card created"))
            audit("Job card created",number); db.session.commit()
            flash(f"Job card {number} created.","success"); return redirect(url_for("main.job_cards"))
        rows=JobCard.query.order_by(JobCard.created_at.desc()).all()
        return render_template("jobs.html",rows=rows,customers=Customer.query.all(),vehicles=Vehicle.query.all(),statuses=STATUSES)

    @main.route("/job-cards/<int:job_id>/status", methods=["POST"])
    @roles_required("Admin","Manager","Mechanic")
    def job_status(job_id):
        j=db.get_or_404(JobCard,job_id)
        if current_user.role=="Mechanic" and j.mechanic_id not in (None, current_user.id):
            abort(403)
        status=request.form.get("status")
        if status not in STATUSES: abort(400)
        j.status=status; j.notes=request.form.get("notes",j.notes)
        db.session.add(JobStatusHistory(job_card_id=j.id,status=status,note=j.notes))
        audit("Job status changed",f"{j.number}: {status}"); db.session.commit()
        flash("Job status updated.","success"); return redirect(url_for("main.job_cards"))

    @main.route("/inventory", methods=["GET","POST"])
    @roles_required("Admin","Manager")
    def inventory():
        if request.method=="POST":
            sku=request.form["sku"].strip()
            if Product.query.filter_by(sku=sku).first():
                flash("SKU already exists.","danger")
            else:
                p=Product(name=request.form["name"],sku=sku,category=request.form.get("category"),
                    brand=request.form.get("brand"),purchase_price=money(request.form.get("purchase_price")),
                    selling_price=money(request.form.get("selling_price")),gst_rate=money(request.form.get("gst_rate") or 18),
                    stock=int(request.form.get("stock") or 0),min_stock=int(request.form.get("min_stock") or 1))
                db.session.add(p); db.session.flush()
                if p.stock: db.session.add(StockMovement(product_id=p.id,quantity=p.stock,movement_type="IN",reference="Opening stock"))
                audit("Product created",sku); db.session.commit(); flash("Product created.","success")
            return redirect(url_for("main.inventory"))
        rows=Product.query.order_by(Product.name).all()
        return render_template("list.html",title="Inventory",rows=rows,fields=["name","sku","selling_price","stock","min_stock"],add_fields=[("name","Product name","text"),("sku","SKU","text"),("category","Category","text"),("brand","Brand","text"),("purchase_price","Purchase price","number"),("selling_price","Selling price","number"),("gst_rate","GST %","number"),("stock","Opening stock","number"),("min_stock","Minimum stock","number")],endpoint="inventory")

    @main.route("/inventory/<int:product_id>/adjust",methods=["POST"])
    @roles_required("Admin","Manager")
    def stock_adjust(product_id):
        p=db.get_or_404(Product,product_id); qty=int(request.form["quantity"]); direction=request.form["direction"]
        delta=qty if direction=="IN" else -qty
        if qty<=0 or p.stock+delta<0:
            flash("Invalid quantity: stock cannot become negative.","danger")
        else:
            p.stock+=delta; db.session.add(StockMovement(product_id=p.id,quantity=delta,movement_type=direction,reference="Manual adjustment"))
            db.session.commit(); flash("Stock updated.","success")
        return redirect(url_for("main.inventory"))

    @main.route("/suppliers",methods=["GET","POST"])
    @roles_required("Admin","Manager")
    def suppliers():
        if request.method=="POST":
            db.session.add(Supplier(name=request.form["name"],contact_person=request.form.get("contact_person"),phone=request.form.get("phone"),email=request.form.get("email"),address=request.form.get("address"),gstin=request.form.get("gstin")))
            db.session.commit(); flash("Supplier added.","success"); return redirect(url_for("main.suppliers"))
        return render_template("list.html",title="Suppliers",rows=Supplier.query.all(),fields=["name","contact_person","phone","email"],add_fields=[("name","Supplier name","text"),("contact_person","Contact person","text"),("phone","Phone","text"),("email","Email","email"),("address","Address","text"),("gstin","GSTIN","text")],endpoint="suppliers")

    @main.route("/employees",methods=["GET","POST"])
    @roles_required("Admin","Manager")
    def employees():
        if request.method=="POST":
            db.session.add(Employee(name=request.form["name"],phone=request.form.get("phone"),email=request.form.get("email"),designation=request.form.get("designation"),salary=money(request.form.get("salary"))))
            db.session.commit(); flash("Employee added.","success"); return redirect(url_for("main.employees"))
        return render_template("list.html",title="Employees",rows=Employee.query.all(),fields=["name","phone","email","designation"],add_fields=[("name","Name","text"),("phone","Phone","text"),("email","Email","email"),("designation","Designation","text"),("salary","Salary","number")],endpoint="employees")

    @main.route("/expenses",methods=["GET","POST"])
    @roles_required("Admin","Manager")
    def expenses():
        if request.method=="POST":
            db.session.add(Expense(category=request.form["category"],description=request.form.get("description"),amount=money(request.form.get("amount")),method=request.form.get("method","Cash")))
            db.session.commit(); flash("Expense recorded.","success"); return redirect(url_for("main.expenses"))
        return render_template("list.html",title="Expenses",rows=Expense.query.order_by(Expense.expense_date.desc()).all(),fields=["category","description","amount","expense_date","method"],add_fields=[("category","Category","text"),("description","Description","text"),("amount","Amount","number"),("method","Payment method","text")],endpoint="expenses")

    @main.route("/appointments",methods=["GET","POST"])
    @roles_required("Admin","Manager")
    def appointments():
        if request.method=="POST":
            dt=datetime.strptime(request.form["scheduled_at"],"%Y-%m-%dT%H:%M")
            conflict=Appointment.query.filter_by(mechanic_id=int(request.form.get("mechanic_id") or 0)).filter(Appointment.scheduled_at==dt,Appointment.status=="Booked").first() if request.form.get("mechanic_id") else None
            if dt < datetime.now(): flash("Appointment must be in the future.","danger")
            elif conflict: flash("Mechanic already has an appointment at this time.","danger")
            else:
                db.session.add(Appointment(customer_id=int(request.form["customer_id"]),vehicle_id=int(request.form["vehicle_id"]),service_id=int(request.form["service_id"]),mechanic_id=int(request.form["mechanic_id"]) if request.form.get("mechanic_id") else None,scheduled_at=dt,notes=request.form.get("notes")))
                db.session.commit(); flash("Appointment booked.","success")
            return redirect(url_for("main.appointments"))
        return render_template("appointments.html",rows=Appointment.query.order_by(Appointment.scheduled_at.desc()).all(),customers=Customer.query.all(),vehicles=Vehicle.query.all(),services=Service.query.all(),employees=Employee.query.all())

    @main.route("/invoices",methods=["GET","POST"])
    @roles_required("Admin","Manager","Cashier")
    def invoices():
        if request.method=="POST":
            try:
                customer_id=int(request.form["customer_id"]); vehicle_id=int(request.form["vehicle_id"]) if request.form.get("vehicle_id") else None
                desc=request.form["description"].strip(); qty=int(request.form.get("quantity") or 1)
                price=money(request.form["unit_price"]); rate=money(request.form.get("gst_rate") or 18); discount=money(request.form.get("discount") or 0)
                if qty<=0 or price<0 or discount<0: raise ValueError()
                subtotal=money(qty*price); taxable=max(Decimal("0.00"),subtotal-discount)
                tax=money(taxable*rate/100)
                settings=GarageSettings.query.first()
                cgst=money(tax/2) if settings.intra_state else Decimal("0.00")
                sgst=money(tax-cgst) if settings.intra_state else Decimal("0.00")
                igst=Decimal("0.00") if settings.intra_state else tax
                total=money(taxable+tax)
                number=f"{settings.invoice_prefix}-{date.today():%y%m%d}-{(Invoice.query.count()+1):04d}"
                inv=Invoice(number=number,customer_id=customer_id,vehicle_id=vehicle_id,subtotal=subtotal,discount=discount,taxable=taxable,cgst=cgst,sgst=sgst,igst=igst,total=total)
                db.session.add(inv); db.session.flush()
                db.session.add(InvoiceItem(invoice_id=inv.id,description=desc,quantity=qty,unit_price=price,gst_rate=rate,line_total=subtotal))
                db.session.commit(); flash(f"Invoice {number} created.","success")
            except (ValueError, KeyError):
                db.session.rollback(); flash("Please enter valid invoice details.","danger")
            return redirect(url_for("main.invoices"))
        return render_template("invoices.html",rows=Invoice.query.order_by(Invoice.created_at.desc()).all(),customers=Customer.query.all(),vehicles=Vehicle.query.all())

    @main.route("/invoices/<int:invoice_id>/payment",methods=["POST"])
    @roles_required("Admin","Cashier")
    def add_payment(invoice_id):
        inv=db.get_or_404(Invoice,invoice_id); amount=money(request.form.get("amount"))
        if amount<=0 or amount>money(inv.total)-money(inv.paid):
            flash("Payment must be positive and cannot exceed the balance.","danger")
        else:
            inv.paid=money(inv.paid+amount)
            inv.status="Paid" if inv.paid>=inv.total else "Partial"
            db.session.add(Payment(invoice_id=inv.id,amount=amount,method=request.form.get("method","Cash"),reference=request.form.get("reference")))
            db.session.commit(); flash("Payment recorded.","success")
        return redirect(url_for("main.invoices"))

    @main.route("/invoices/<int:invoice_id>/pdf")
    @roles_required("Admin","Manager","Cashier")
    def invoice_pdf(invoice_id):
        inv=db.get_or_404(Invoice,invoice_id); buff=BytesIO(); pdf=canvas.Canvas(buff,pagesize=A4)
        y=800
        pdf.setFont("Helvetica-Bold",18); pdf.drawString(50,y,"BUDDY'S GARAGE"); y-=30
        pdf.setFont("Helvetica",10)
        for line in [f"Invoice: {inv.number}",f"Date: {inv.invoice_date}",f"Customer: {inv.customer.name}",f"Vehicle: {inv.vehicle.registration if inv.vehicle else '-'}",""]:
            pdf.drawString(50,y,line); y-=18
        pdf.setFont("Helvetica-Bold",11); pdf.drawString(50,y,"Description"); pdf.drawString(340,y,"Qty"); pdf.drawString(400,y,"Rate"); pdf.drawString(490,y,"Amount"); y-=20
        pdf.setFont("Helvetica",10)
        for item in inv.items:
            pdf.drawString(50,y,item.description[:45]); pdf.drawRightString(375,y,str(item.quantity)); pdf.drawRightString(455,y,f"{item.unit_price:.2f}"); pdf.drawRightString(550,y,f"{item.line_total:.2f}"); y-=18
        y-=20
        for label,value in [("Subtotal",inv.subtotal),("Discount",inv.discount),("Taxable",inv.taxable),("CGST",inv.cgst),("SGST",inv.sgst),("IGST",inv.igst),("Grand total",inv.total),("Paid",inv.paid),("Balance",money(inv.total-inv.paid))]:
            pdf.drawString(350,y,label); pdf.drawRightString(550,y,f"INR {value:.2f}"); y-=18
        pdf.save(); buff.seek(0)
        return send_file(buff,as_attachment=True,download_name=f"{inv.number}.pdf",mimetype="application/pdf")

    @main.route("/reports")
    @roles_required("Admin","Manager")
    def reports():
        start=request.args.get("start"); end=request.args.get("end")
        query=Payment.query
        if start: query=query.filter(Payment.payment_date>=datetime.strptime(start,"%Y-%m-%d").date())
        if end: query=query.filter(Payment.payment_date<=datetime.strptime(end,"%Y-%m-%d").date())
        collected=money(sum((p.amount for p in query.all()),Decimal("0")))
        expenses=money(sum((e.amount for e in Expense.query.all()),Decimal("0")))
        outstanding=money(sum((i.total-i.paid for i in Invoice.query.all()),Decimal("0")))
        return render_template("reports.html",collected=collected,expenses=expenses,outstanding=outstanding,payments=query.order_by(Payment.payment_date.desc()).all())

    @main.route("/settings",methods=["GET","POST"])
    @roles_required("Admin")
    def settings():
        s=GarageSettings.query.first()
        if request.method=="POST":
            for key in ("garage_name","address","phone","email","gstin","state","invoice_prefix"):
                setattr(s,key,request.form.get(key,""))
            s.intra_state=request.form.get("intra_state")=="yes"
            db.session.commit(); flash("Settings saved.","success"); return redirect(url_for("main.settings"))
        return render_template("settings.html",s=s)

    @main.route("/admin/create-user",methods=["GET","POST"])
    @roles_required("Admin")
    def create_user():
        if request.method=="POST":
            username=request.form["username"].strip()
            password=request.form["password"]
            role=request.form["role"]
            if User.query.filter_by(username=username).first() or len(password)<10 or role not in ROLES:
                flash("Username must be unique, password at least 10 characters, and role valid.","danger")
            else:
                u=User(username=username,role=role); u.set_password(password); db.session.add(u); db.session.commit()
                flash("User created.","success")
        return render_template("users.html",users=User.query.all(),roles=ROLES)

    app.register_blueprint(auth)
    app.register_blueprint(main)
