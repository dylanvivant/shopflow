# tests/integration/test_health.py
"""
Smoke tests — vérifient que l'API est opérationnelle après chaque déploiement.
Un smoke test est plus léger qu'un test d'intégration : il vérifie uniquement
que le service répond correctement, sans tester la logique métier.

Différence intégration vs smoke test :
- Test d'intégration : valide une fonctionnalité complète (route + service + BDD)
- Smoke test        : vérifie que l'API est "vivante" et répond aux requêtes de base

Dans Jenkins, les smoke tests s'exécutent APRÈS le déploiement pour confirmer
que le service est opérationnel AVANT de lancer les tests d'intégration complets.
"""
import pytest


@pytest.mark.integration
class TestHealth:

    def test_health_ok(self, client):
        """Smoke test — l'API doit répondre status=ok."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["db"] == "sqlite"
        assert "version" in data

    def test_root_accessible(self, client):
        response = client.get("/")
        assert response.status_code == 200

    def test_docs_swagger_accessible(self, client):
        response = client.get("/docs")
        assert response.status_code == 200

    def test_openapi_json_accessible(self, client):
        """Le schéma OpenAPI doit être disponible."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert data["info"]["title"] == "ShopFlow API"
