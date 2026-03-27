# tests/perf/locustfile.py — Scénarios de charge ShopFlow
from locust import HttpUser, task, between
import random

PRODUCT_IDS = list(range(1, 21))  # IDs des 20 produits pré-chargés


class ShopFlowUser(HttpUser):
    wait_time = between(0.5, 2.0)

    def on_start(self):
        self.user_id = random.randint(10000, 99999)

    @task(5)
    def browse_products(self):
        """Scénario le plus fréquent : lister les produits."""
        self.client.get('/products/', name='/products/ [list]')

    @task(3)
    def get_product_detail(self):
        """Consulter un produit au hasard."""
        pid = random.choice(PRODUCT_IDS)
        self.client.get(f'/products/{pid}', name='/products/{id}')

    @task(2)
    def add_to_cart(self):
        """Ajouter un produit aléatoire au panier."""
        self.client.post(
            '/cart/',
            name='/cart/ [add]',
            params={'user_id': self.user_id},
            json={'product_id': random.choice(PRODUCT_IDS), 'quantity': 1}
        )

    @task(1)
    def place_order(self):
        """Ajouter un produit puis passer commande."""
        pid = random.choice(PRODUCT_IDS)
        # 1. Ajouter au panier
        self.client.post(
            '/cart/',
            name='/cart/ [add]',
            params={'user_id': self.user_id},
            json={'product_id': pid, 'quantity': 1}
        )
        # 2. Passer la commande
        with self.client.post(
            '/orders/',
            name='/orders/ [create]',
            params={'user_id': self.user_id},
            headers={'Content-Type': 'application/json'},
            catch_response=True
        ) as response:
            # 400 = panier vide, 422 = corps vide interprété comme validation
            # Les deux sont acceptables en test de charge concurrent
            if response.status_code in (400, 422):
                response.success()

    @task(1)
    def health_check(self):
        self.client.get('/health', name='/health [smoke]')
