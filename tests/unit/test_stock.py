# tests/unit/test_stock.py
"""
Tests unitaires du module app/services/stock.py
Couvre :
    - verifier_stock()  → vérifie si le stock est suffisant (fonction pure)
    - reserver_stock()  → décrémente le stock + invalide cache Redis
    - liberer_stock()   → incrémente le stock + met à jour cache Redis

Point clé : Redis est MOCKÉ dans tous les tests qui appellent
reserver_stock() ou liberer_stock() car ces fonctions appellent
redis_client.delete() ou redis_client.set().
Sans mock → ConnectionRefusedError car Redis n'est pas démarré.
"""
import pytest
from app.services.stock import verifier_stock, reserver_stock, liberer_stock
from app.models import Product

REDIS_MOCK_PATH = "app.services.stock.redis_client"


# ── TESTS verifier_stock ──────────────────────────────────────────────────────
# Fonction pure : lit juste product.stock et retourne True/False.
# Pas besoin de mock Redis, aucun appel réseau.

@pytest.mark.unit
class TestVerifierStock:

    def test_stock_suffisant(self, product_sample):
        """Cas nominal : stock=10, demande=5 → True."""
        assert verifier_stock(product_sample, 5) is True

    def test_stock_insuffisant(self, product_sample):
        """Cas d'erreur : stock=10, demande=999 → False."""
        assert verifier_stock(product_sample, 999) is False

    def test_stock_exactement_disponible(self, product_sample):
        """Cas limite : demander exactement le stock disponible → True."""
        assert verifier_stock(product_sample, 10) is True

    def test_quantite_zero_leve_exception(self, product_sample):
        """Quantité = 0 est invalide → ValueError."""
        with pytest.raises(ValueError):
            verifier_stock(product_sample, 0)

    def test_quantite_negative_leve_exception(self, product_sample):
        """Quantité négative est invalide → ValueError."""
        with pytest.raises(ValueError):
            verifier_stock(product_sample, -1)


# ── TESTS reserver_stock ──────────────────────────────────────────────────────
# Cette fonction fait 3 choses :
#   1. Vérifie que le stock est suffisant
#   2. Décrémente product.stock en BDD (session.commit)
#   3. Invalide le cache Redis (redis_client.delete)
# → Redis DOIT être mocké pour éviter ConnectionRefusedError

@pytest.mark.unit
class TestReserverStock:

    def test_reservation_reussie(self, product_sample, db_session, mocker):
        """
        Cas nominal : réservation de 3 unités sur stock=10.
        Vérifie que le stock diminue et que Redis.delete() est appelé.
        """
        mock_redis = mocker.patch(REDIS_MOCK_PATH)
        stock_avant = product_sample.stock  # = 10

        updated = reserver_stock(product_sample, 3, db_session)

        assert updated.stock == stock_avant - 3       # 10 - 3 = 7
        mock_redis.delete.assert_called_once()

    def test_reservation_verifie_cle_redis(self, product_sample, db_session, mocker):
        """
        Vérifie que Redis.delete() est appelé avec la BONNE clé.
        Format attendu : "product:{id}:stock"
        """
        mock_redis = mocker.patch(REDIS_MOCK_PATH)
        reserver_stock(product_sample, 1, db_session)

        expected_key = f"product:{product_sample.id}:stock"
        mock_redis.delete.assert_called_once_with(expected_key)

    def test_stock_insuffisant_leve_exception(self, product_sample, db_session, mocker):
        """stock=10, demande=999 → ValueError avec 'insuffisant'."""
        mocker.patch(REDIS_MOCK_PATH)
        with pytest.raises(ValueError, match="insuffisant"):
            reserver_stock(product_sample, 999, db_session)

    def test_stock_insuffisant_ne_modifie_pas_bdd(self, product_sample, db_session, mocker):
        """Si le stock est insuffisant, la BDD ne doit PAS être modifiée."""
        mocker.patch(REDIS_MOCK_PATH)
        stock_avant = product_sample.stock  # = 10

        with pytest.raises(ValueError):
            reserver_stock(product_sample, 999, db_session)

        assert product_sample.stock == stock_avant  # stock inchangé

    def test_redis_non_appele_si_exception(self, product_sample, db_session, mocker):
        """
        Si la réservation échoue, Redis.delete() ne doit PAS être appelé.
        Aucune raison d'invalider le cache si rien n'a changé.
        """
        mock_redis = mocker.patch(REDIS_MOCK_PATH)

        with pytest.raises(ValueError):
            reserver_stock(product_sample, 999, db_session)

        mock_redis.delete.assert_not_called()

    def test_reservation_multiple(self, product_sample, db_session, mocker):
        """Deux réservations successives décrémentent correctement."""
        mocker.patch(REDIS_MOCK_PATH)
        reserver_stock(product_sample, 3, db_session)
        reserver_stock(product_sample, 2, db_session)
        assert product_sample.stock == 5  # 10 - 3 - 2


# ── TESTS liberer_stock ───────────────────────────────────────────────────────
# Cette fonction fait 3 choses :
#   1. Vérifie que la quantité est valide (> 0)
#   2. Incrémente product.stock en BDD (session.commit)
#   3. Met à jour le cache Redis (redis_client.set)
# Cas d'usage : annulation d'une commande → stock restitué

@pytest.mark.unit
class TestLibererStock:

    def test_liberation_stock(self, product_sample, db_session, mocker):
        """
        Cas nominal : libérer 2 unités → stock augmente de 2.
        Vérifie aussi que Redis.set() est bien appelé.
        """
        mock_redis = mocker.patch(REDIS_MOCK_PATH)
        stock_avant = product_sample.stock  # = 10

        updated = liberer_stock(product_sample, 2, db_session)

        assert updated.stock == stock_avant + 2          # 10 + 2 = 12
        mock_redis.set.assert_called_once()

    def test_liberation_verifie_cle_et_valeur_redis(self, product_sample, db_session, mocker):
        """
        Vérifie que Redis.set() est appelé avec la bonne clé ET la bonne valeur.
        La valeur doit être le nouveau stock après libération.
        """
        mock_redis = mocker.patch(REDIS_MOCK_PATH)
        liberer_stock(product_sample, 2, db_session)

        expected_key   = f"product:{product_sample.id}:stock"
        expected_value = product_sample.stock  # stock mis à jour = 12
        mock_redis.set.assert_called_once_with(expected_key, expected_value)

    def test_liberation_quantite_zero_leve_exception(self, product_sample, db_session, mocker):
        """Quantité = 0 lors d'une libération → ValueError."""
        mocker.patch(REDIS_MOCK_PATH)
        with pytest.raises(ValueError):
            liberer_stock(product_sample, 0, db_session)

    def test_liberation_quantite_negative_leve_exception(self, product_sample, db_session, mocker):
        """Quantité négative lors d'une libération → ValueError."""
        mocker.patch(REDIS_MOCK_PATH)
        with pytest.raises(ValueError):
            liberer_stock(product_sample, -5, db_session)
