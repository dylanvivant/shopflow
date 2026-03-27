# tests/conftest.py
"""
Fixtures SQLite partagées entre tous les tests.

Hiérarchie des fixtures :
    db_engine → db_session → product_sample / coupon_sample / cart_with_items
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from faker import Faker

from app.database import Base
from app.models import Product, Cart, CartItem, Order, Coupon

fake = Faker("fr_FR")  # données en français


# ── FIXTURES BASE DE DONNÉES ──────────────────────────────────────────────────

@pytest.fixture(scope="function")
def db_engine():
    """
    Crée un moteur SQLite en mémoire pour les tests.
    scope="function" : BDD fraîche pour CHAQUE test → isolation totale.
    StaticPool : une seule connexion partagée, obligatoire avec :memory:.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    """
    Session SQLAlchemy fraîche pour chaque test.
    Le rollback() final annule toutes les écritures du test.
    """
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.rollback()
    session.close()


# ── FIXTURES DE DONNÉES ───────────────────────────────────────────────────────

@pytest.fixture
def product_sample(db_session):
    """
    Produit exemple : Laptop Pro, 999.99€ HT, stock=10.
    """
    p = Product(
        name="Laptop Pro",
        price=999.99,
        stock=10,
        active=True,
    )
    db_session.add(p)
    db_session.commit()
    db_session.refresh(p)
    return p


@pytest.fixture
def coupon_sample(db_session):
    """
    Coupon exemple : PROMO20 → 20% de réduction, actif.
    """
    c = Coupon(
        code="PROMO20",
        reduction=20.0,
        actif=True,
    )
    db_session.add(c)
    db_session.commit()
    return c


@pytest.fixture
def cart_with_items(db_session, product_sample):
    """
    Panier pour user_id=42 avec 2× Laptop Pro (999.99€).
    Sous-total = 999.99 × 2 = 1999.98€.
    """
    cart = Cart(user_id=42)
    db_session.add(cart)
    db_session.commit()
    db_session.refresh(cart)

    item = CartItem(cart_id=cart.id, product_id=product_sample.id, quantity=2)
    db_session.add(item)
    db_session.commit()
    db_session.refresh(cart)
    return cart


# ── FIXTURES FAKER ────────────────────────────────────────────────────────────

@pytest.fixture
def fake_product_data():
    """
    Génère un payload produit réaliste et aléatoire via Faker('fr_FR').
    Faker('fr_FR') génère des données localisées en français :
    noms de produits, phrases et mots en français, ce qui permet de tester
    la robustesse de l'API face aux caractères accentués (é, à, ç…).
    """
    return {
        "name": fake.catch_phrase()[:50],
        "price": round(fake.pyfloat(min_value=1, max_value=2000, right_digits=2), 2),
        "stock": fake.random_int(min=1, max=500),
        "category": fake.random_element(
            ["informatique", "peripheriques", "audio", "gaming"]
        ),
        "description": fake.sentence(nb_words=10),
    }


@pytest.fixture
def multiple_products(client):
    """
    Crée 5 produits avec faker pour tester la liste et les filtres.
    Nécessite la fixture client (intégration) — disponible via injection pytest.
    Cleanup : soft-delete les 5 produits après le test.
    """
    faker_inst = Faker()
    products = []
    for i in range(5):
        r = client.post("/products/", json={
            "name": faker_inst.word().capitalize() + f" {i}",
            "price": round(10.0 + i * 20, 2),
            "stock": 10,
        })
        assert r.status_code == 201
        products.append(r.json())
    yield products
    # Cleanup
    for p in products:
        client.delete(f"/products/{p['id']}")
