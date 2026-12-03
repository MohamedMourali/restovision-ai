# RestoVision AI (v0.2)

Plateforme SaaS de gestion de restaurant : salle, commandes, cuisine en temps réel, stock relié aux recettes, coût et marge par plat, **réservations**, **fidélité**, **prévisions**, **occupation par caméra**, **multi-sites**, interface **français / arabe (RTL)** et assistant IA.

Pile : FastAPI · SQLAlchemy · Alembic · PostgreSQL (SQLite en développement) · WebSocket · frontend HTML/JS sans build · agent caméra Python (YOLO).

## Démarrage rapide (Docker)

```bash
cp .env.example .env            # changez SECRET_KEY
docker compose up --build       # les migrations Alembic s'appliquent au démarrage
docker compose exec api python -m app.seed
```

http://localhost:8000 · API : http://localhost:8000/docs · comptes de démo (mot de passe `demo1234`) : `demo@restovision.tn` (gérant), `serveur@demo.tn`, `cuisine@demo.tn`, `caisse@demo.tn`.

## Démarrage local (sans Docker)

```bash
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed && uvicorn app.main:app --reload     # SQLite par défaut
```

## Fonctionnalités

| Domaine | Détails |
|---|---|
| Rôles | gérant, **propriétaire** (multi-sites), serveur, cuisinier, caissier ; droits contrôlés côté serveur |
| Commandes | reçue → préparation → prête → servie → payée / annulée ; déduction automatique du stock selon les recettes, restitution à l'annulation |
| Réservations | attribution automatique de la plus petite table adaptée, détection des conflits de créneau, arrivée → table occupée, **réservation publique** depuis la page du menu QR |
| Fidélité | client créé **avec consentement obligatoire**, 1 point par DT, 100 points = 5 DT de réduction, historique, **effacement** sur demande |
| Prévisions | commandes et plats attendus demain (moyenne des mêmes jours de semaine), autonomie du stock en jours, quantités d'achat conseillées, tendance des ventes. Méthode simple et annoncée comme telle |
| Caméra | l'agent envoie des **comptages** par table ; la table passe à « occupée » à l'arrivée, puis « à nettoyer » après 2 min sans personne (si aucune commande en cours). Heatmap par heure et tables les plus fréquentées |
| Multi-sites | enseigne regroupant plusieurs restaurants, copie du menu et des recettes, vue consolidée, changement de site |
| Arabe | interface RTL complète, assistant en arabe (règles ou LLM). Les messages d'erreur courants sont traduits |
| Production | migrations Alembic, Docker non-root, HTTPS automatique (Caddy), garde-fou sur `SECRET_KEY`, CI GitHub Actions |

Montants en **millimes** (1 DT = 1000) ; heures affichées en heure locale (`UTC_OFFSET_MINUTES`, 60 pour la Tunisie).

## Connecter une caméra

Principe : un petit programme (l'**agent**) tourne dans le restaurant, lit la caméra, détecte les personnes (YOLO), compte celles qui sont dans la zone de chaque table et envoie uniquement ces nombres à l'API. **Aucune image ne quitte le restaurant ni n'est stockée.**

1. **Matériel** : une caméra IP avec flux RTSP (Hikvision, Dahua, Tapo, Reolink…) ou une webcam USB. Fixez-la en hauteur, en plongée sur la salle. Un PC, mini-PC ou Raspberry Pi 5 sur le même réseau suffit (modèle `yolov8n`, quelques images par seconde).
2. **URL du flux** (varie selon la marque, voir la notice) : `rtsp://utilisateur:motdepasse@192.168.1.50:554/stream1`. Testez-la avec VLC. Webcam USB : mettre `0` dans `source`.
3. **Clé API** : onglet **Caméra** de l'application → nom de la caméra → *Créer une clé*. Elle n'est affichée qu'une fois.
4. **Installer l'agent** (sur le PC du restaurant) :
   ```bash
   cd edge && pip install -r requirements.txt
   cp config.example.json config.json    # api_url, device_key, source
   python vision_agent.py --config config.json --snapshot frame.jpg
   ```
5. **Dessiner les zones** : ouvrez `frame.jpg` dans n'importe quel visualiseur d'images, relevez les coordonnées en pixels des coins de chaque table et renseignez `zones` dans `config.json` (`table_id` = identifiant de la table dans l'application ; une zone avec `"table_id": null`, par exemple l'entrée, sert seulement aux statistiques). Vérifiez avec :
   ```bash
   python vision_agent.py --config config.json --preview preview.jpg
   ```
   L'image montre les zones et les personnes détectées. Ajustez jusqu'à ce que les comptages soient justes.
6. **Lancer** : `python vision_agent.py --config config.json` (au démarrage du PC via systemd ou le planificateur de tâches). `--simulate` envoie de faux comptages pour tester sans caméra.

L'agent lisse les comptages (médiane de 3 mesures), n'envoie que les changements (et un signal toutes les 60 s) et réessaie en cas de coupure réseau.

**Vie privée (INPDP)** : informez les clients par un affichage, ne faites aucune reconnaissance de visage, et n'enregistrez pas la vidéo. Seuls des nombres sont conservés, 14 jours.

## Déploiement en production

```bash
cp .env.prod.example .env.prod      # DOMAIN, POSTGRES_PASSWORD, SECRET_KEY (openssl rand -hex 32)
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
docker compose -f docker-compose.prod.yml exec api python -m app.seed   # optionnel (démo)
```
Caddy obtient le certificat HTTPS automatiquement pour `DOMAIN` (ports 80 et 443 ouverts, DNS configuré). Sauvegardez le volume `pgdata` (`pg_dump`).

Migrations : `cd backend && alembic upgrade head` ; après une modification des modèles : `alembic revision --autogenerate -m "description"` puis relire le fichier généré.

## Tests

```bash
cd backend && pytest -q                                   # 23 tests (SQLite)
TEST_DATABASE_URL=postgresql+psycopg2://u:p@localhost/db pytest -q   # mêmes tests sur PostgreSQL
cd edge && pytest -q test_zones.py                        # géométrie, lissage, dessin
cd frontend-tests && npm install && BASE=http://127.0.0.1:8000 npm test   # interface (serveur lancé avec le seed)
```
La CI (`.github/workflows/ci.yml`) exécute tout cela, plus la vérification modèle/migrations sur PostgreSQL et la construction de l'image Docker.

## Limites connues

- Non testé ici : construction Docker / Compose / Caddy, caméra réelle et modèle YOLO (le pipeline est testé en simulation et la géométrie par tests unitaires), exécution de la CI sur GitHub.
- Les prévisions sont des moyennes par jour de semaine : fiables seulement après plusieurs semaines d'historique.
- La traduction arabe doit être relue par un locuteur natif ; les messages d'erreur non listés restent en français.
- La limitation de fréquence des endpoints publics est en mémoire (une instance) ; le jeton est dans `localStorage`.
- Pas encore : paiement en ligne, intégration SMS/WhatsApp pour confirmer les réservations, facturation fiscale tunisienne.
