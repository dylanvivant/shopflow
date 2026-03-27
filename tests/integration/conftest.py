# tests/integration/conftest.py
"""
Fixtures spécifiques aux tests d'intégration.

- db_engine scope='module' : une BDD SQLite partagée par module de test
  (override de la fixture function-scoped du conftest racine).
- client scope='module' : TestClient FastAPI avec dependency_overrides[get_db].
- api_product / api_coupon : données créées via l'API, nettoyées après chaque test.

Pourquoi scope='module' ?
    Créer/détruire l'engine SQLite et le TestClient à chaque test serait trop
    coûteux (10-50ms/test). Le scope='module' partage le client entre tous les
    tests d'un même fichier. L'isolation est gérée par le fait que chaque test
    utilise des user_id différents et que les fixtures api_* nettoient leurs données.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.main import app


# ── FIXTURES BASE DE DONNÉES (module-scoped pour l'intégration) ───────────────

@pytest.fixture(scope="module")
def db_engine():
    """
    Moteur SQLite en mémoire partagé pour tout un module de test.
    scope='module' : une seule BDD par fichier de test d'intégration.
    Override la fixture function-scoped définie dans tests/conftest.py.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


# ── TESTCLIENT FASTAPI ─────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client(db_engine):
    """
    TestClient FastAPI avec BDD SQLite isolée par module de test.

    dependency_overrides[get_db] remplace la dépendance FastAPI get_db
    par une session pointant sur notre BDD de test en mémoire.
    Ainsi les routes utilisent la même BDD que nos fixtures de test.

    scope='module' : le client est réutilisé pour tous les tests du module
    → moins d'overhead, mais les tests partagent la même BDD.
    """
    SessionTest = sessionmaker(bind=db_engine)

    def override_get_db():
        session = SessionTest()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ── FIXTURES API ───────────────────────────────────────────────────────────────

@pytest.fixture
def api_product(client):
    """
    Crée un produit via POST /products/ et le retourne.

    Pourquoi assert dans la fixture ?
        Si la création échoue, le produit n'existe pas → tous les tests qui
        dépendent de cette fixture seraient cassés avec des erreurs confuses.
        L'assert ici transforme ce problème en erreur claire : "fixture setup failed".
    """
    response = client.post("/products/", json={
        "name": "Clavier Mécanique",
        "price": 89.99,
        "stock": 25,
        "category": "peripheriques",
    })
    assert response.status_code == 201
    data = response.json()
    yield data
    # Cleanup : soft-delete le produit après le test
    client.delete(f"/products/{data['id']}")


@pytest.fixture
def api_coupon(client):
    """
    Crée un coupon TEST10 (-10%) via POST /coupons/.
    Pas de cleanup : les coupons n'ont pas d'endpoint DELETE dans cette API.
    """
    response = client.post("/coupons/", json={
        "code": "TEST10",
        "reduction": 10.0,
        "actif": True,
    })
    # Si le coupon existe déjà (test relancé), on récupère quand même les données
    if response.status_code == 409:
        # Le coupon existe déjà, on le récupère
        get_response = client.get("/coupons/TEST10")
        assert get_response.status_code == 200
        yield get_response.json()
    else:
        assert response.status_code == 201
        yield response.json()
