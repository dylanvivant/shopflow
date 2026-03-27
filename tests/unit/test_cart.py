# tests/unit/test_cart.py
"""
Tests unitaires du module app/services/cart.py
Couvre :
    - ajouter_au_panier()     → ajout normal, accumulation, produit inactif, quantité invalide
    - vider_panier()          → vide le panier, conserve le Cart, panier déjà vide
    - calculer_sous_total()   → panier vide, un article, plusieurs articles
"""
import pytest
from app.services.cart import ajouter_au_panier, vider_panier, calculer_sous_total
from app.models import Cart, CartItem, Product


# ── TESTS ajouter_au_panier ───────────────────────────────────────────────────

@pytest.mark.unit
class TestAjouterAuPanier:

    def test_ajout_produit_nouveau(self, product_sample, db_session):
        """Ajout d'un produit absent du panier → CartItem créé avec la bonne quantité."""
        cart = ajouter_au_panier(user_id=1, product=product_sample, quantite=2, session=db_session)

        item = db_session.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == product_sample.id,
        ).first()
        assert item is not None
        assert item.quantity == 2

    def test_ajout_meme_produit_accumule_quantite(self, product_sample, db_session):
        """
        Ajouter le même produit deux fois accumule la quantité
        au lieu de créer deux CartItems distincts.
        """
        ajouter_au_panier(user_id=1, product=product_sample, quantite=2, session=db_session)
        cart = ajouter_au_panier(user_id=1, product=product_sample, quantite=3, session=db_session)

        item = db_session.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == product_sample.id,
        ).first()
        assert item.quantity == 5  # 2 + 3

    def test_panier_cree_si_inexistant(self, product_sample, db_session):
        """Un panier est automatiquement créé si l'utilisateur n'en a pas."""
        ajouter_au_panier(user_id=99, product=product_sample, quantite=1, session=db_session)

        cart = db_session.query(Cart).filter(Cart.user_id == 99).first()
        assert cart is not None

    def test_produit_inactif_leve_exception(self, db_session):
        """Un produit inactif ne peut pas être ajouté au panier → ValueError."""
        produit_inactif = Product(name="Ancien produit", price=10.0, stock=5, active=False)
        db_session.add(produit_inactif)
        db_session.commit()

        with pytest.raises(ValueError):
            ajouter_au_panier(user_id=1, product=produit_inactif, quantite=1, session=db_session)

    def test_quantite_zero_leve_exception(self, product_sample, db_session):
        """Quantité = 0 est invalide → ValueError."""
        with pytest.raises(ValueError):
            ajouter_au_panier(user_id=1, product=product_sample, quantite=0, session=db_session)

    def test_quantite_negative_leve_exception(self, product_sample, db_session):
        """Quantité négative est invalide → ValueError."""
        with pytest.raises(ValueError):
            ajouter_au_panier(user_id=1, product=product_sample, quantite=-1, session=db_session)

    def test_utilisateurs_differents_paniers_separes(self, product_sample, db_session):
        """Deux utilisateurs différents ont des paniers indépendants."""
        ajouter_au_panier(user_id=1, product=product_sample, quantite=2, session=db_session)
        ajouter_au_panier(user_id=2, product=product_sample, quantite=5, session=db_session)

        cart1 = db_session.query(Cart).filter(Cart.user_id == 1).first()
        cart2 = db_session.query(Cart).filter(Cart.user_id == 2).first()

        assert cart1.id != cart2.id
        assert cart1.items[0].quantity == 2
        assert cart2.items[0].quantity == 5


# ── TESTS vider_panier ────────────────────────────────────────────────────────

@pytest.mark.unit
class TestViderPanier:

    def test_vider_panier_existant(self, cart_with_items, db_session):
        """Vider un panier existant supprime tous les CartItems."""
        vider_panier(cart_with_items, session=db_session)

        items = db_session.query(CartItem).filter(
            CartItem.cart_id == cart_with_items.id
        ).all()
        assert len(items) == 0

    def test_vider_panier_retourne_cart(self, cart_with_items, db_session):
        """vider_panier retourne l'objet Cart mis à jour."""
        result = vider_panier(cart_with_items, session=db_session)

        assert isinstance(result, Cart)

    def test_vider_panier_ne_supprime_pas_le_cart(self, cart_with_items, db_session):
        """Vider le panier supprime les items mais conserve le Cart en base."""
        cart_id = cart_with_items.id
        vider_panier(cart_with_items, session=db_session)

        cart = db_session.query(Cart).filter(Cart.id == cart_id).first()
        assert cart is not None  # Le Cart lui-même subsiste


# ── TESTS calculer_sous_total ─────────────────────────────────────────────────

@pytest.mark.unit
class TestCalculerSousTotal:

    def test_panier_vide(self, db_session):
        """Sous-total d'un panier vide = 0.0."""
        cart = Cart(user_id=1)
        db_session.add(cart)
        db_session.commit()
        db_session.refresh(cart)

        assert calculer_sous_total(cart) == 0.0

    def test_un_article(self, cart_with_items):
        """
        Panier avec 1 article : Laptop Pro (999.99€) x2.
        Sous-total = 999.99 * 2 = 1999.98€ HT.
        """
        assert calculer_sous_total(cart_with_items) == 1999.98

    def test_plusieurs_articles(self, db_session):
        """Sous-total avec plusieurs produits différents."""
        p1 = Product(name="Produit A", price=50.0, stock=10, active=True)
        p2 = Product(name="Produit B", price=30.0, stock=10, active=True)
        db_session.add_all([p1, p2])
        db_session.commit()

        cart = Cart(user_id=10)
        db_session.add(cart)
        db_session.commit()
        db_session.refresh(cart)

        item1 = CartItem(cart_id=cart.id, product_id=p1.id, quantity=1)
        item2 = CartItem(cart_id=cart.id, product_id=p2.id, quantity=2)
        db_session.add_all([item1, item2])
        db_session.commit()
        db_session.refresh(cart)

        # 50*1 + 30*2 = 110€ HT
        assert calculer_sous_total(cart) == 110.0

    def test_arrondi_deux_decimales(self, db_session):
        """Le sous-total doit être arrondi à 2 décimales."""
        p = Product(name="Produit", price=0.1, stock=10, active=True)
        db_session.add(p)
        db_session.commit()

        cart = Cart(user_id=20)
        db_session.add(cart)
        db_session.commit()
        db_session.refresh(cart)

        item = CartItem(cart_id=cart.id, product_id=p.id, quantity=3)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(cart)

        # 0.1 * 3 = 0.3 (pas 0.30000000000000004)
        assert calculer_sous_total(cart) == 0.3
