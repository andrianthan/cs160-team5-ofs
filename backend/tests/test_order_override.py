from decimal import Decimal

import pytest
import stripe

from app import notifications
from app.blueprints import payments
from app.extensions import db
from app.models import Order, OrderLine, OrderOverrideAudit, Payment, Product, User
PASSWORD = "johnathanpassword123"


def login_as(client, app, role):
    with app.app_context():
        user = User(
            email=f"{role}@example.com",
            name="Test User",
            role=role
        )
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()

    response = client.post(
        "/api/auth/login",
        json={
            "email": f"{role}@example.com",
            "password": PASSWORD
        }
    )

    assert response.status_code == 200


def test_override_requires_login(client):
    response = client.post("/api/orders/1/override")

    assert response.status_code == 401
    assert response.get_json()["error"] == "unauthorized"


def test_customer_cannot_override(app, client):
    login_as(client, app, "customer")

    response = client.post("/api/orders/1/override")

    assert response.status_code == 403
    assert response.get_json()["error"] == "forbidden"


def test_employee_cannot_override(app, client):
    login_as(client, app, "employee")

    response = client.post("/api/orders/1/override")

    assert response.status_code == 403
    assert response.get_json()["error"] == "forbidden"




def test_manager_can_access_override(app, client):
    login_as(client, app, "manager")

    # Create a customer and an order.
    with app.app_context():
        customer = User(
            email="ordercustomer@example.com",
            name="Order Customer",
            role="customer"
        )
        customer.set_password(PASSWORD)
        db.session.add(customer)
        db.session.flush()

        order = Order(
            user_id=customer.id,
            status="placed",
            subtotal=Decimal("10.00"),
            delivery_fee=Decimal("2.00"),
            total=Decimal("12.00"),
            weight_lb=Decimal("2.00"),
            delivery_address="1 Main St",
            delivery_lat=37.33,
            delivery_lng=-121.89
        )

        db.session.add(order)
        db.session.commit()
        order_id = order.id

    # Manager requests cancellation.
    response = client.post(
        f"/api/orders/{order_id}/override",
        json={
            "action": "cancel",
            "reason": "Customer requested cancellation",
            "confirmed": True
        }
    )

    # Verify the API response.
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "cancelled"
    assert body["action"] == "cancel"
    assert body["reason"] == "Customer requested cancellation"


    # Verify the order was cancelled and audit record saved.
    with app.app_context():
        updated_order = db.session.get(Order, order_id)
        assert updated_order.status == "cancelled"

        audits = OrderOverrideAudit.query.filter_by(
            order_id=order_id
        ).all()

        assert len(audits) == 1

        audit = audits[0]
        assert audit.action == "cancel"
        assert audit.previous_status == "placed"
        assert audit.new_status == "cancelled"
        assert audit.reason == "Customer requested cancellation"
        assert audit.manager_id is not None
        assert audit.created_at is not None



def test_override_missing_action(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={
            "reason": "Customer requested cancellation",
            "confirmed": True
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


def test_override_missing_reason(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={
            "action": "cancel",
            "confirmed": True
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


def test_override_missing_confirmation(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={
            "action": "cancel",
            "reason": "Customer requested cancellation"
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


def test_override_empty_json(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


def test_override_blank_reason(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={
            "action": "cancel",
            "reason": "   ",
            "confirmed": True
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


def test_override_invalid_action_type(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={
            "action": 123,
            "reason": "Customer requested cancellation",
            "confirmed": True
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


def test_override_confirmation_must_be_true(app, client):
    login_as(client, app, "manager")

    response = client.post(
        "/api/orders/1/override",
        json={
            "action": "cancel",
            "reason": "Customer requested cancellation",
            "confirmed": False
        }
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "INVALID_OVERRIDE"


# ============ refund and email on cancel ============

CANCEL = {"action": "cancel", "reason": "Customer called", "confirmed": True}


@pytest.fixture
def paid(app, client, monkeypatch):
    """A paid $12 order for 2 apples (8 left in stock), a signed-in Manager, and the emails sent."""
    login_as(client, app, "manager")
    app.config.update(STRIPE_SECRET_KEY="sk_test_x", SMTP_HOST="smtp.test")
    customer = User(email="buyer@example.com", name="Buyer", role="customer")
    customer.set_password(PASSWORD)
    product = Product(name="Apple", category="Fruit", price=Decimal("6.00"), weight_lb=Decimal("1"), stock_qty=8)
    db.session.add_all([customer, product])
    db.session.flush()
    order = Order(user_id=customer.id, status="placed", subtotal=Decimal("12.00"), delivery_fee=Decimal("0"),
                  total=Decimal("12.00"), weight_lb=Decimal("2.00"), delivery_address="1 Main St",
                  delivery_lat=37.33, delivery_lng=-121.89)
    order.lines.append(OrderLine(product_id=product.product_id, name="Apple", unit_price=Decimal("6.00"),
                                 weight_lb=Decimal("1"), quantity=2))
    db.session.add(order)
    db.session.flush()
    payment = Payment(user_id=customer.id, idempotency_key="key-12345678", stripe_payment_intent_id="pi_1",
                      amount_cents=1200, status="succeeded", order_id=order.id)
    db.session.add(payment)
    db.session.commit()
    emails = []
    monkeypatch.setattr(notifications, "_send", emails.append)
    return order, payment, product, emails


def refunds(monkeypatch, error=None):
    log = []

    def fake(intent_id, key):
        log.append((intent_id, key))
        if error:
            raise error

    monkeypatch.setattr(payments, "refund_payment_intent", fake)
    return log


def cancel(client, order):
    resp = client.post(f"/api/orders/{order.id}/override", json=CANCEL)
    db.session.expire_all()
    return resp


def test_cancel_refunds_and_emails_the_customer_once(client, paid, monkeypatch):
    order, payment, product, emails = paid
    log = refunds(monkeypatch)
    resp = cancel(client, order)
    assert resp.status_code == 200 and resp.get_json()["refunded"] is True
    assert cancel(client, order).status_code == 409
    assert log == [("pi_1", f"refund-{payment.id}")]
    assert (order.status, payment.status, product.stock_qty) == ("cancelled", "refunded", 10)
    assert [m["To"] for m in emails] == ["buyer@example.com"]
    assert "cancelled" in emails[0]["Subject"] and "payment of $12.00 refunded" in emails[0].get_content()


def assert_nothing_changed(paid):
    order, payment, product, emails = paid
    assert (order.status, payment.status, product.stock_qty) == ("placed", "succeeded", 8)
    assert OrderOverrideAudit.query.count() == 0 and emails == []


def test_failed_refund_leaves_the_order_alone_and_can_be_retried(client, paid, monkeypatch):
    refunds(monkeypatch, stripe.error.APIConnectionError("down"))
    resp = cancel(client, paid[0])
    assert resp.status_code == 502 and "not cancelled" in resp.get_json()["message"]
    assert_nothing_changed(paid)

    refunds(monkeypatch)
    assert cancel(client, paid[0]).status_code == 200


def test_cancel_refused_when_stripe_is_not_set_up(app, client, paid, monkeypatch):
    log = refunds(monkeypatch)
    app.config["STRIPE_SECRET_KEY"] = None
    assert cancel(client, paid[0]).status_code == 502 and log == []
    assert_nothing_changed(paid)


def test_cancel_accepts_a_payment_already_refunded_in_stripe(client, paid, monkeypatch):
    refunds(monkeypatch, stripe.error.InvalidRequestError("done", None, code="charge_already_refunded"))
    assert cancel(client, paid[0]).status_code == 200 and paid[1].status == "refunded"


def test_cancelling_a_demo_order_never_calls_stripe(app, client, paid, monkeypatch):
    log = refunds(monkeypatch)
    app.config["STRIPE_SECRET_KEY"] = None
    paid[1].stripe_payment_intent_id = "pi_demo_0001"
    db.session.commit()
    assert cancel(client, paid[0]).status_code == 200
    assert paid[1].status == "refunded" and log == []
