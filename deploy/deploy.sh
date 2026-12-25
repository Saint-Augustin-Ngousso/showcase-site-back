#!/usr/bin/env bash
# Met en ligne la version actuelle des deux dépôts.
# À lancer depuis le dossier qui contient showcase-site et showcase-site-back :
#   SERVER=root@167.86.96.162 bash showcase-site-back/deploy/deploy.sh
# Prérequis : accès SSH par clé au serveur, server-setup.sh déjà exécuté une fois.
set -euo pipefail

SERVER="${SERVER:?Indiquez SERVER=root@adresse}"
SSH_OPTS=${SSH_OPTS:-}
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BACK="$ROOT/showcase-site-back"
FRONT="$ROOT/showcase-site"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> Construction du front-end (API sur le même domaine : /api)"
(cd "$FRONT" && npm run build)

echo "==> Préparation des archives (version commitée du backend : $(git -C "$BACK" log --oneline -1))"
git -C "$BACK" archive --format=tar.gz -o "$TMP/backend.tgz" HEAD
tar -C "$FRONT/dist" -czf "$TMP/frontend.tgz" .
tar -C "$FRONT/public" -czf "$TMP/photos.tgz" photos

echo "==> Envoi sur le serveur"
scp $SSH_OPTS "$TMP/backend.tgz" "$TMP/frontend.tgz" "$TMP/photos.tgz" "$SERVER:/tmp/"

ssh $SSH_OPTS "$SERVER" 'bash -s' <<'REMOTE'
set -euo pipefail
APP=/srv/paroisse
cd $APP

echo "==> Backend"
find backend -mindepth 1 -maxdepth 1 ! -name .venv -exec rm -rf {} +
tar -xzf /tmp/backend.tgz -C backend
mkdir -p seed && rm -rf seed/photos && tar -xzf /tmp/photos.tgz -C seed
chown -R paroisse:paroisse backend seed
[ -d backend/.venv ] || sudo -u paroisse python3 -m venv backend/.venv
sudo -u paroisse backend/.venv/bin/pip install -q --upgrade pip
sudo -u paroisse backend/.venv/bin/pip install -q -r backend/requirements.txt

echo "==> Base de données et fichiers statiques"
paroisse-manage migrate --noinput
paroisse-manage collectstatic --noinput -v 0
paroisse-manage seed_content --photos-dir $APP/seed/photos
paroisse-manage ensure_defaults --photos-dir $APP/seed/photos
paroisse-manage load_translations
paroisse-manage complete_content

echo "==> Front-end"
rm -rf frontend.new && mkdir frontend.new && tar -xzf /tmp/frontend.tgz -C frontend.new
rm -rf frontend.old && mv frontend frontend.old && mv frontend.new frontend && rm -rf frontend.old
chown -R paroisse:paroisse frontend

echo "==> Services"
cp backend/deploy/paroisse.service /etc/systemd/system/paroisse.service
systemctl daemon-reload
systemctl enable paroisse >/dev/null
systemctl restart paroisse
if [ ! -f /etc/nginx/sites-available/paroisse ]; then
  cp backend/deploy/nginx.conf /etc/nginx/sites-available/paroisse
  ln -sf /etc/nginx/sites-available/paroisse /etc/nginx/sites-enabled/paroisse
  rm -f /etc/nginx/sites-enabled/default
fi
nginx -t && systemctl reload nginx
rm -f /tmp/backend.tgz /tmp/frontend.tgz /tmp/photos.tgz

sleep 2
curl -fsS -o /dev/null -w "API : %{http_code}\n" https://paroisse.saint-augustin-ngousso.com/api/health/
REMOTE

echo "==> Déploiement terminé."
