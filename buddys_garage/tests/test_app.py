import pytest
from app import create_app
from app.extensions import db
from app.models import User, Customer, Vehicle, Invoice, InvoiceItem, Payment
from decimal import Decimal

@pytest.fixture()
def app():
    class TestConfig:
        TESTING=True
        SECRET_KEY="test-secret"
        SQLALCHEMY_DATABASE_URI="sqlite://"
        SQLALCHEMY_TRACK_MODIFICATIONS=False
        WTF_CSRF_ENABLED=False
    app=create_app(TestConfig)
    with app.app_context():
        db.drop_all(); db.create_all()
        user=User(username="admin",role="Admin"); user.set_password("long-test-password")
        db.session.add(user); db.session.commit()
        yield app
        db.session.remove(); db.drop_all()

@pytest.fixture()
def client(app):
    return app.test_client()

def test_login_and_dashboard(client):
    response=client.post("/login",data={"username":"admin","password":"long-test-password"},follow_redirects=True)
    assert response.status_code==200
    assert b"Dashboard" in response.data

def test_customer_creation(client):
    client.post("/login",data={"username":"admin","password":"long-test-password"})
    response=client.post("/customers",data={"name":"Test Customer","phone":"9000000001"},follow_redirects=True)
    assert response.status_code==200
    assert b"Test Customer" in response.data

def test_password_is_hashed(app):
    with app.app_context():
        user=User.query.filter_by(username="admin").first()
        assert user.password_hash != "long-test-password"
        assert user.check_password("long-test-password")
