# tests/integration/test_faker_products.py
"""
Tests d'intégration utilisant faker pour générer des données variées.
Faker('fr_FR') génère des données localisées (accents, formats français)
ce qui augmente la robustesse des tests face aux cas limites.
"""
import pytest


@pytest.mark.integration
class TestProductsAvecFaker:

    def test_creation_donnees_faker(self, client, fake_product_data):
        """Crée un produit avec des données faker et vérifie la réponse."""
        response = client.post("/products/", json=fake_product_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == fake_product_data["name"]
        assert data["price"] == fake_product_data["price"]

    def test_liste_avec_multiple_produits(self, client, multiple_products):
        """Vérifie que les 5 produits créés apparaissent dans la liste."""
        response = client.get("/products/")
        assert response.status_code == 200
        ids_liste = [p["id"] for p in response.json()]
        for p in multiple_products:
            assert p["id"] in ids_liste

    @pytest.mark.parametrize("prix,attendu_422", [
        (0.0, True),      # prix = 0 → invalide (gt=0)
        (-1.0, True),     # prix négatif → invalide
        (0.01, False),    # prix minimal valide
        (9999.99, False), # prix élevé mais valide
    ])
    def test_validation_prix(self, client, prix, attendu_422):
        response = client.post("/products/", json={
            "name": "Test", "price": prix, "stock": 1
        })
        if attendu_422:
            assert response.status_code == 422
        else:
            assert response.status_code == 201

    def test_noms_longs(self, client):
        """Un nom de 101 chars dépasse max_length=100 → 422."""
        # 1) Créer un produit avec un nom de 101 caractères → doit retourner 422
        nom_trop_long = "A" * 101
        response_422 = client.post("/products/", json={
            "name": nom_trop_long, "price": 10.0, "stock": 1
        })
        assert response_422.status_code == 422
        # 2) Vérifier que le message d'erreur mentionne le champ 'name'
        errors = response_422.json().get("detail", [])
        noms_champs = [
            e.get("loc", [])
            for e in (errors if isinstance(errors, list) else [])
        ]
        assert any("name" in loc for loc in noms_champs)

        # 3) Créer un produit avec un nom de 100 caractères → doit réussir (201)
        nom_limite = "B" * 100
        response_201 = client.post("/products/", json={
            "name": nom_limite, "price": 10.0, "stock": 1
        })
        assert response_201.status_code == 201
