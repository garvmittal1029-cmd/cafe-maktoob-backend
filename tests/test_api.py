from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app
from app.seed import seed_database


def create_test_client() -> TestClient:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_database(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_health_endpoints():
    client = create_test_client()

    res_api = client.get("/api/health")
    assert res_api.status_code == 200
    assert res_api.json() == {"status": "ok"}

    res_root = client.get("/health")
    assert res_root.status_code == 200
    assert res_root.json() == {"status": "ok"}


def test_menu_endpoint():
    client = create_test_client()

    res = client.get("/api/menu")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 9
    categories = {item["category"] for item in items}
    assert categories == {"coffee", "cold_brews", "pastries", "breakfast"}
    for item in items:
        assert isinstance(item["price"], (int, float))
        assert item["image_url"].startswith("https://")

    coffee_res = client.get("/api/menu?category=coffee")
    assert coffee_res.status_code == 200
    assert len(coffee_res.json()) == 3


def test_todays_special_endpoint():
    client = create_test_client()

    res = client.get("/api/todays-special")
    assert res.status_code == 200
    specials = res.json()
    assert len(specials) == 3
    assert specials[0]["name"] == "Maple Pecan Latte"
    assert specials[0]["is_featured"] is True
    assert specials[0]["available_until"] == "6 PM"
    assert isinstance(specials[0]["price"], (int, float))


def test_gallery_endpoint():
    client = create_test_client()

    res = client.get("/api/gallery")
    assert res.status_code == 200
    images = res.json()
    assert len(images) == 7
    assert all("image_url" in img and "alt_text" in img for img in images)


def test_contact_submission():
    client = create_test_client()

    res = client.post(
        "/api/contact",
        json={
            "name": "Jane Doe",
            "email": "jane@example.com",
            "message": "Do you offer oat milk?",
        },
    )
    assert res.status_code == 201
    assert res.json() == {
        "success": True,
        "message": "Thank you for reaching out! We'll get back to you soon.",
    }

    bad_res = client.post(
        "/api/contact",
        json={"name": "   ", "email": "jane@example.com", "message": "Hi"},
    )
    assert bad_res.status_code == 422


def test_newsletter_subscription_and_duplicate():
    client = create_test_client()

    res = client.post("/api/newsletter", json={"email": "Jane@Example.com"})
    assert res.status_code == 201
    assert res.json() == {
        "success": True,
        "message": "Welcome to the Coffee Club!",
    }

    dup_res = client.post("/api/newsletter", json={"email": "jane@example.com"})
    assert dup_res.status_code == 409
    assert dup_res.json() == {"detail": "This email is already subscribed."}


def test_cors_headers():
    client = create_test_client()

    for origin in ("http://localhost:5173", "https://cafe-maktoob.pages.dev"):
        res = client.options(
            "/api/menu",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == origin


def test_create_and_fetch_order():
    client = create_test_client()

    res = client.post(
        "/api/orders",
        json={
            "customer_name": "Garvit",
            "customer_email": "Garvit@Example.com",
            "customer_phone": "555-0199",
            "fulfillment_type": "pickup",
            "notes": "Oat milk please",
            "items": [
                {"name": "Espresso", "quantity": 2},
                {"name": "Maple Pecan Latte", "quantity": 1},
            ],
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["success"] is True
    assert data["order_id"] >= 1
    assert data["status"] == "confirmed"
    assert data["total_amount"] == 13.50
    assert len(data["items"]) == 2

    fetch_res = client.get(f"/api/orders/{data['order_id']}")
    assert fetch_res.status_code == 200
    assert fetch_res.json()["total_amount"] == 13.50

    bad_res = client.post(
        "/api/orders",
        json={
            "customer_name": "Garvit",
            "customer_email": "garvit@example.com",
            "items": [{"name": "Nonexistent Drink", "quantity": 1}],
        },
    )
    assert bad_res.status_code == 400
    assert "Unknown or unavailable menu item" in bad_res.json()["detail"]


