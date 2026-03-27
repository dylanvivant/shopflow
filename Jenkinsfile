// Jenkinsfile — ShopFlow CI/CD Pipeline (9 stages)
pipeline {
    agent {
        docker {
            image 'python:3.13-slim'
            args '--user root'
        }
    }

    environment {
        APP_NAME = 'shopflow'
        // IMAGE_TAG sera défini dans le stage Build Docker
    }

    stages {

        // ── 1. INSTALL ──────────────────────────────────────────────────────────
        stage('Install') {
            steps {
                sh '''
                    pip install --upgrade pip -q
                    pip install -r requirements.txt -q
                    echo "Dépendances installées"
                '''
            }
        }

        // ── 2. LINT ─────────────────────────────────────────────────────────────
        stage('Lint') {
            steps {
                sh '''
                    flake8 app/ \
                        --max-line-length=100 \
                        --exclude=__init__.py \
                        --format=default
                '''
            }
            post {
                failure {
                    echo 'Lint échoué — corriger les erreurs PEP8'
                }
            }
        }

        // ── 3. UNIT TESTS ───────────────────────────────────────────────────────
        stage('Unit Tests') {
            steps {
                sh '''
                    pytest tests/unit/ \
                        -v \
                        -m unit \
                        --junitxml=junit-unit.xml \
                        --no-cov
                '''
            }
            post {
                always {
                    junit 'junit-unit.xml'
                }
            }
        }

        // ── 4. INTEGRATION TESTS ────────────────────────────────────────────────
        stage('Integration Tests') {
            steps {
                sh '''
                    pytest tests/integration/ \
                        -v \
                        -m integration \
                        --junitxml=junit-integration.xml \
                        --no-cov
                '''
            }
            post {
                always {
                    junit 'junit-integration.xml'
                }
            }
        }

        // ── 5. COVERAGE ─────────────────────────────────────────────────────────
        // Génère coverage.xml dont SonarQube a besoin au stage suivant.
        // Doit être exécuté AVANT SonarQube Analysis.
        stage('Coverage') {
            steps {
                sh '''
                    pytest tests/ \
                        --cov=app \
                        --cov-report=xml:coverage.xml \
                        --cov-report=html:htmlcov \
                        --cov-report=term-missing \
                        --cov-fail-under=80 \
                        --junitxml=junit-report.xml
                '''
            }
            post {
                always {
                    publishHTML(target: [
                        allowMissing: false,
                        alwaysLinkToLastBuild: true,
                        keepAll: true,
                        reportDir: 'htmlcov',
                        reportFiles: 'index.html',
                        reportName: 'Coverage Report'
                    ])
                }
                failure {
                    echo 'Coverage < 80% — ajouter des tests'
                }
            }
        }

        // ── 6. STATIC ANALYSIS (Pylint + Bandit) ───────────────────────────────
        stage('Static Analysis') {
            steps {
                sh '''
                    # Pylint — code smells et conventions
                    pylint app/ \
                        --output-format=parseable \
                        --exit-zero \
                        > pylint-report.txt || true
                    echo "Pylint terminé — voir pylint-report.txt"

                    # Bandit — analyse sécurité Python (CWE/OWASP)
                    bandit -r app/ \
                        -f json \
                        -o bandit-report.json \
                        --exit-zero

                    # Échouer si vulnérabilités HIGH détectées
                    python3 -c "
import json, sys
data = json.load(open('bandit-report.json'))
high = [r for r in data.get('results', [])
        if r['issue_severity'] == 'HIGH']
if high:
    print(f'BANDIT: {len(high)} vuln HIGH détectée(s)')
    for h in high:
        print(f'  - {h[\"issue_text\"]} [{h[\"filename\"]}:{h[\"line_number\"]}]')
    sys.exit(1)
print('BANDIT: aucune vulnérabilité HIGH')
"
                '''
            }
        }

        // ── 7. SONARQUBE ANALYSIS ───────────────────────────────────────────────
        stage('SonarQube Analysis') {
            steps {
                withSonarQubeEnv('SonarQube') {
                    sh '''
                        docker run --rm \
                            --network host \
                            -v $(pwd):/usr/src \
                            -e SONAR_HOST_URL=${SONAR_HOST_URL} \
                            -e SONAR_TOKEN=${SONAR_TOKEN} \
                            sonarsource/sonar-scanner-cli \
                            sonar-scanner \
                                -Dsonar.projectKey=shopflow \
                                -Dsonar.sources=app \
                                -Dsonar.tests=tests \
                                -Dsonar.python.coverage.reportPaths=coverage.xml \
                                -Dsonar.python.pylint.reportPaths=pylint-report.txt
                    '''
                }
            }
        }

        // ── 8. QUALITY GATE ─────────────────────────────────────────────────────
        // Bloque le pipeline si coverage < 80%, bugs > 0, ou vulnérabilités > 0
        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        // ── 9. BUILD DOCKER + DEPLOY STAGING ────────────────────────────────────
        stage('Build Docker') {
            steps {
                script {
                    // TAG = SHA Git court = traçabilité parfaite
                    // Avantage rollback : docker run shopflow:abc1234 restaure
                    // exactement le commit déployé, pas une version "latest" ambiguë
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()
                    echo "Build image shopflow:${env.IMAGE_TAG}"
                    sh "docker build -t shopflow:${env.IMAGE_TAG} ."
                }
            }
        }

        stage('Deploy Staging') {
            when {
                branch 'main'  // Déploiement automatique uniquement sur la branche main
            }
            steps {
                sh '''
                    export IMAGE_TAG=${IMAGE_TAG}
                    docker compose -f docker-compose.staging.yml pull || true
                    docker compose -f docker-compose.staging.yml up -d --remove-orphans
                    docker compose -f docker-compose.staging.yml ps

                    # Smoke test sur staging
                    sleep 5
                    curl -f http://localhost:8001/health || exit 1
                    echo "Staging déployé et opérationnel"
                '''
            }
            post {
                failure {
                    sh 'docker compose -f docker-compose.staging.yml logs --tail=50'
                }
            }
        }
    }

    post {
        always {
            // Archiver les rapports pour consultation dans Jenkins
            archiveArtifacts artifacts: 'junit-*.xml,coverage.xml,bandit-report.json',
                allowEmptyArchive: true
            // Nettoyer les conteneurs Docker dangling
            sh 'docker system prune -f --filter label=stage=ci || true'
        }
        success {
            echo "Pipeline OK — ShopFlow:${env.IMAGE_TAG} déployé"
        }
        failure {
            echo "Pipeline FAILED — voir les logs ci-dessus"
            // En production : envoyer un email ou une notification Slack
            // mail to:'equipe@shopflow.io', subject:"Pipeline FAILED #${env.BUILD_NUMBER}"
        }
        unstable {
            echo 'Pipeline instable — des tests ont échoué'
        }
    }
}
