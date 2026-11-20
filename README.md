# showcase-site-back

Backend de la plateforme web de la paroisse Saint Augustin de Ngousso : une API REST (Django + Django REST Framework) qui rend dynamique tout le contenu du site [`showcase-site`](https://github.com/Saint-Augustin-Ngousso/showcase-site).

- Les **visiteurs**, connectés ou non, consultent tout le site.
- Une **connexion Google** (facultative) crée un compte « paroissien ».
- Seule l’**équipe pastorale** (secrétariat, prêtres, curé) modifie le contenu, depuis l’espace d’administration du front-end (`/espace`).

## Démarrage local

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS : source .venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env              # puis adapter les valeurs
python manage.py migrate
python manage.py seed_content     # charge le contenu officiel du dossier du 3 novembre 2026
python manage.py runserver 8000
```

L’API répond sur `http://localhost:8000/api/`. Lancer ensuite le front-end (`npm run dev` dans `showcase-site`).

**Tester sans Google** : avec `DJANGO_DEBUG=true` et `DEV_LOGIN_ENABLED=true`, la page `/connexion` du front-end propose un « mode test » qui connecte n’importe quelle adresse avec le rôle choisi. Ce mode est impossible en production (refusé dès que `DJANGO_DEBUG` est faux).

**Tests automatiques** : `python manage.py test tests`.

## Rôles

| Rôle | Peut faire |
|---|---|
| Visiteur (sans compte) | Tout consulter ; confier une intention, poser une question, envoyer un témoignage ou une demande |
| Paroissien | Idem, avec son nom attaché ; rôle par défaut à la première connexion Google |
| Secrétariat | Fiche de la paroisse (téléphone, adresse, WhatsApp…), horaires, sacrements, CEV, associations et leurs photos, chorales ; lit les demandes reçues ; **propose** annonces, événements, photos et documents, qui attendent la validation d’un prêtre ; importe le programme PDF |
| Prêtre | Tout le contenu : **publie, valide, modifie, supprime** ; enseignements et leurs médias ; répond aux questions sur la foi ; modère intentions et témoignages ; lit les demandes « parler à un prêtre » |
| Administrateur | Tout ce que fait un prêtre, plus **les utilisateurs et leurs rôles**, et **les comptes pour les dons** |
| Curé | Exactement les droits de l’administrateur. **Une seule personne** peut porter ce titre (contrainte en base) : pour le transmettre, on change d’abord le rôle du curé actuel |

Amorçage : les Gmail listés dans `BOOTSTRAP_ADMIN_EMAILS` deviennent administrateurs à leur première connexion (ou `python manage.py set_role adresse@gmail.com admin`). L’administrateur attribue ensuite les autres rôles depuis `/espace/utilisateurs`. Une personne doit s’être connectée une première fois pour apparaître dans la liste.

**Dons** : le site affiche les numéros Mobile Money / Orange Money et les comptes bancaires saisis par l’administration ; le fidèle paie ensuite depuis son propre téléphone ou sa banque. Aucun paiement ne transite par le site (pas d’agrégateur de paiement intégré).

## Circuit de validation

Annonces, événements, homélies, photos, documents et questions sur la foi ont un statut : **brouillon → en attente → publié**. Le public ne voit que le contenu publié. Le secrétariat envoie ses propositions « en attente » et ne peut plus modifier un contenu une fois publié. Un prêtre ou le curé publie directement, valide, dépublie ou supprime.

## Import du programme PDF

`/espace/import-agenda` : on téléverse un PDF contenant un tableau « Date | Événement | Public » (« Lieu » et « Heure » facultatifs). Le serveur lit chaque ligne datée (« Sam. 5 déc. 2026 », « 11-26 nov. 2026 », « Du 11 au 26 novembre », « 08/11/2026 »…) et affiche un aperçu modifiable avant de mettre l’agenda à jour.

- Un événement déjà présent (même date, même titre, ou un titre qui prolonge l’autre) est **mis à jour**, jamais dupliqué.
- Un événement aux mêmes dates mais formulé autrement est signalé **« doublon possible »** et décoché par défaut.
- Les lignes sans date précise (« Octobre », « Toute l’année ») sont listées comme ignorées.
- Le PDF doit contenir du texte : une photo scannée ne peut pas être lue.

Avec le dossier de contenus du 3 novembre 2026, les 22 dates de la page 6 sont lues sans erreur.

## Principaux points d’accès

| Méthode et chemin | Rôle |
|---|---|
| `GET /api/site/` | Public : tout le contenu publié, en une requête (format de `src/data/content.js`) |
| `GET/PATCH /api/settings/` | Fiche de la paroisse |
| `/api/{news,events,homilies,photos,downloads,faith-questions}/` + `…/{id}/publish/`, `…/{id}/unpublish/` | Contenu soumis à validation |
| `/api/{priests,mass-times,appointments,sacraments,sectors,cevs,descents,platforms,associations,choirs,councils,commissions,prayers,munera,projects}/` | Contenu structurel |
| `/api/donation-accounts/` | Comptes pour les dons (écriture : curé) |
| `/api/agenda-imports/`, `…/{id}/apply/` | Import PDF |
| `/api/intentions/` (+ `…/{id}/pray/`) | Mur de prière |
| `/api/testimonials/`, `/api/requests/`, `/api/faith-questions/ask/` | Envois des visiteurs |
| `/api/users/` | Utilisateurs et rôles (curé) |
| `/api/auth/google/`, `/api/auth/refresh/`, `/api/auth/me/` | Connexion |

Une administration technique Django reste disponible sur `/django-admin/` pour un superutilisateur (`python manage.py createsuperuser`).

## Connexion Google : configuration

1. [console.cloud.google.com](https://console.cloud.google.com) → nouveau projet → *API et services* → *Écran de consentement OAuth* (type Externe, nom « Paroisse Saint Augustin de Ngousso »).
2. *Identifiants* → *Créer des identifiants* → *ID client OAuth* → type **Application Web**.
3. *Origines JavaScript autorisées* : `http://localhost:5173` et l’adresse du site en production.
4. Copier l’ID client dans `GOOGLE_CLIENT_ID` (backend). Le front-end le récupère automatiquement.

## Protection anti-abus

- Formulaires publics limités à 20 envois par heure et par adresse IP (`THROTTLE_PUBLIC_SUBMIT`), plus un champ piège invisible contre les robots.
- Les intentions privées et les demandes « parler à un prêtre » ne sont lisibles que des prêtres et du curé.
- Le curé ne peut ni se retirer son propre rôle ni désactiver son propre compte.

## Mise en production

- `DJANGO_DEBUG=false`, un `DJANGO_SECRET_KEY` long et aléatoire, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` (adresse du front-end).
- PostgreSQL via `DATABASE_URL` (SQLite suffit pour les tests).
- `python manage.py collectstatic`, puis `gunicorn config.wsgi`.
- Les fichiers envoyés (photos, PDF, audio) sont dans `MEDIA_ROOT`, à servir par le serveur web (Nginx) et à sauvegarder avec la base.
