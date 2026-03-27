# Makefile — ShopFlow
# Commandes utilitaires pour le développement et la CI/CD

.PHONY: help install test-unit test-integration test-all coverage lint \
        bandit docker-up docker-down ci-up ci-down jenkins-password clean perf

# ── AIDE ──────────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "ShopFlow — Commandes disponibles"
	@echo "================================="
	@echo "  make install          Installer les dépendances Python"
	@echo "  make test-unit        Lancer les tests unitaires (sans coverage)"
	@echo "  make test-integration Lancer les tests d'intégration (sans coverage)"
	@echo "  make test-all         Lancer tous les tests"
	@echo "  make coverage         Lancer tous les tests avec rapport coverage"
	@echo "  make lint             Vérifier le style PEP8 (flake8)"
	@echo "  make bandit           Scan de sécurité (bandit)"
	@echo "  make perf             Tests de performance Locust (50 users, 60s)"
	@echo "  make pylint           Analyse statique (pylint)"
	@echo "  make docker-up        Démarrer l'API + Redis (dev)"
	@echo "  make docker-down      Arrêter les containers dev"
	@echo "  make ci-up            Démarrer Jenkins + SonarQube"
	@echo "  make ci-down          Arrêter la stack CI"
	@echo "  make jenkins-password Afficher le mot de passe initial Jenkins"
	@echo "  make clean            Nettoyer les fichiers générés"
	@echo ""

# ── INSTALLATION ──────────────────────────────────────────────────────────────
install:
	pip install --upgrade pip
	pip install -r requirements.txt

# ── TESTS ─────────────────────────────────────────────────────────────────────
test-unit:
	pytest tests/unit/ -v -m unit --no-cov

test-integration:
	pytest tests/integration/ -v -m integration --no-cov

test-all:
	pytest tests/ -v --no-cov

coverage:
	pytest tests/ \
		--cov=app \
		--cov-report=html:htmlcov \
		--cov-report=term-missing \
		--cov-report=xml:coverage.xml \
		--cov-fail-under=80 \
		--junitxml=junit-report.xml
	@echo ""
	@echo "Rapport HTML : htmlcov/index.html"

junit:
	pytest tests/integration/ \
		-v \
		--junitxml=junit-integration.xml \
		--no-cov
	@echo "Rapport JUnit : junit-integration.xml"

# ── QUALITE ───────────────────────────────────────────────────────────────────
lint:
	flake8 app/ --max-line-length=100 --exclude=__init__.py

pylint:
	pylint app/ --output-format=parseable --exit-zero | tee pylint-report.txt

bandit:
	bandit -r app/ -f json -o bandit-report.json --exit-zero
	@echo "Rapport Bandit : bandit-report.json"

perf:
	locust -f tests/perf/locustfile.py \
		--host=http://localhost:8000 \
		--headless \
		-u 50 -r 5 \
		--run-time 60s \
		--html=tests/perf/rapport_locust.html \
		--csv=tests/perf/resultats
	@echo "Rapport Locust : tests/perf/rapport_locust.html"

# ── DOCKER DEV ────────────────────────────────────────────────────────────────
docker-up:
	docker compose up -d
	@echo "API disponible sur http://localhost:8000"
	@echo "Docs Swagger : http://localhost:8000/docs"

docker-down:
	docker compose down

docker-build:
	docker build -t shopflow:latest .

# ── CI/CD ─────────────────────────────────────────────────────────────────────
ci-up:
	docker compose -f docker-compose.ci.yml up -d
	@echo ""
	@echo "Jenkins  : http://localhost:8080"
	@echo "SonarQube: http://localhost:9000"
	@echo "(attendre ~2 minutes pour le démarrage)"

ci-down:
	docker compose -f docker-compose.ci.yml down

jenkins-password:
	docker exec shopflow-jenkins cat /var/jenkins_home/secrets/initialAdminPassword

# ── NETTOYAGE ─────────────────────────────────────────────────────────────────
clean:
	rm -rf htmlcov/ .coverage coverage.xml
	rm -f junit-*.xml pylint-report.txt bandit-report.json
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "Nettoyage terminé"
