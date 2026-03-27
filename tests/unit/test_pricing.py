# tests/unit/test_pricing.py
"""
Tests unitaires du module app/services/pricing.py
Couvre :
    - calcul_prix_ttc()  → TVA 20%, arrondi, cas limite, ValueError
    - appliquer_coupon() → réductions diverses, coupon inactif, réduction invalide
    - calculer_total()   → liste vide, avec/sans coupon, plusieurs produits
"""
import pytest
from app.services.pricing import calcul_prix_ttc, appliquer_coupon, calculer_total
from app.models import Coupon, Product


# ── TESTS calcul_prix_ttc ─────────────────────────────────────────────────────

@pytest.mark.unit
class TestCalculPrixTtc:

    def test_prix_normal(self):
        """Prix HT 100€ → TTC 120€ avec TVA 20%."""
        assert calcul_prix_ttc(100.0) == 120.0

    def test_prix_zero(self):
        """Prix HT 0€ → TTC 0€."""
        assert calcul_prix_ttc(0.0) == 0.0

    def test_arrondi_deux_decimales(self):
        """Le résultat doit être arrondi à 2 décimales (pas 12.000000001)."""
        assert calcul_prix_ttc(10.0) == 12.0

    def test_prix_negatif_leve_exception(self):
        """Un prix HT négatif doit lever une ValueError avec 'invalide'."""
        with pytest.raises(ValueError, match="invalide"):
            calcul_prix_ttc(-5.0)

    def test_prix_tres_negatif(self):
        """Tout prix strictement négatif doit lever ValueError."""
        with pytest.raises(ValueError):
            calcul_prix_ttc(-0.01)

    @pytest.mark.parametrize("ht,ttc", [
        (50.0,   60.0),
        (199.99, 239.99),
        (0.01,   0.01),
    ])
    def test_parametrise(self, ht, ttc):
        """Série de cas prix HT → TTC attendu."""
        assert calcul_prix_ttc(ht) == ttc


# ── TESTS appliquer_coupon ────────────────────────────────────────────────────

@pytest.mark.unit
class TestAppliquerCoupon:

    def test_reduction_20_pourcent(self, coupon_sample):
        """Coupon PROMO20 sur 100€ → 80€."""
        result = appliquer_coupon(100.0, coupon_sample)
        assert result == 80.0

    def test_coupon_inactif_leve_exception(self):
        """Coupon inactif doit lever ValueError avec 'inactif'."""
        coupon_inactif = Coupon(code="OLD", reduction=10.0, actif=False)
        with pytest.raises(ValueError, match="inactif"):
            appliquer_coupon(100.0, coupon_inactif)

    def test_reduction_invalide_superieure_100(self):
        """Réduction > 100% est invalide → ValueError."""
        coupon_invalide = Coupon(code="BAD", reduction=150.0, actif=True)
        with pytest.raises(ValueError):
            appliquer_coupon(100.0, coupon_invalide)

    def test_reduction_invalide_zero(self):
        """Réduction = 0% est invalide (doit être > 0) → ValueError."""
        coupon_zero = Coupon(code="ZERO", reduction=0.0, actif=True)
        with pytest.raises(ValueError):
            appliquer_coupon(100.0, coupon_zero)

    def test_arrondi_deux_decimales(self, coupon_sample):
        """Le résultat doit être arrondi à 2 décimales."""
        # 133.33 * 0.80 = 106.664 → arrondi à 106.66
        result = appliquer_coupon(133.33, coupon_sample)
        assert result == round(133.33 * 0.80, 2)


# ── TESTS paramétrés appliquer_coupon ────────────────────────────────────────

@pytest.mark.unit
@pytest.mark.parametrize("reduction,prix_initial,prix_attendu", [
    (10,  100.0, 90.0),   # -10%
    (50,  200.0, 100.0),  # -50%
    (100, 50.0,  0.0),    # -100% = gratuit
    (1,   100.0, 99.0),   # -1% minimal
])
def test_coupon_reductions_diverses(reduction, prix_initial, prix_attendu):
    """Série paramétrée de cas de réduction."""
    coupon = Coupon(code=f"TEST{reduction}", reduction=float(reduction), actif=True)
    assert appliquer_coupon(prix_initial, coupon) == prix_attendu


# ── TESTS calculer_total ──────────────────────────────────────────────────────

@pytest.mark.unit
class TestCalculerTotal:

    def test_liste_vide(self):
        """Panier vide → total 0.0."""
        assert calculer_total([]) == 0.0

    def test_un_produit_sans_coupon(self):
        """1 produit à 100€ HT → 120€ TTC."""
        p = Product(name="Test", price=100.0, stock=5)
        assert calculer_total([(p, 1)]) == 120.0

    def test_plusieurs_produits_sans_coupon(self):
        """
        2 produits : 50€ et 30€ HT.
        Total HT = 80€ → TTC = 96€.
        """
        p1 = Product(name="Produit A", price=50.0, stock=5)
        p2 = Product(name="Produit B", price=30.0, stock=5)
        assert calculer_total([(p1, 1), (p2, 1)]) == 96.0

    def test_calculer_total_avec_coupon(self, coupon_sample):
        """
        2 produits : 50€ et 30€ HT + coupon PROMO20.
        Total HT = 80€ → TTC = 96€ → après -20% = 76.8€.
        """
        p1 = Product(name="Produit A", price=50.0, stock=5)
        p2 = Product(name="Produit B", price=30.0, stock=5)
        result = calculer_total([(p1, 1), (p2, 1)], coupon=coupon_sample)
        assert result == 76.8

    def test_quantite_superieure_a_1(self):
        """1 produit à 10€ HT, quantité 3 → 30€ HT → 36€ TTC."""
        p = Product(name="Article", price=10.0, stock=10)
        assert calculer_total([(p, 3)]) == 36.0
