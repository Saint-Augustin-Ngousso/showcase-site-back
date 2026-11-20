#!/usr/bin/env bash
# Première configuration d'un VPS Ubuntu/Debian neuf pour le site paroissial.
# À lancer une seule fois, en root :  bash server-setup.sh
# Le script est rejouable sans danger (il ne recrée pas ce qui existe déjà).
set -euo pipefail

DOMAIN="${DOMAIN:-paroisse.saint-augustin-ngousso.com}"
APP_USER=paroisse
APP_DIR=/srv/paroisse
CONF_DIR=/etc/paroisse
CONF_FILE=$CONF_DIR/paroisse.conf
SERVER_IP="$(hostname -I | awk '{print $1}')"

export DEBIAN_FRONTEND=noninteractive

echo "==> Mises à jour du système"
apt-get update -q
apt-get -y -q upgrade
apt-get install -y -q nginx postgresql python3 python3-venv python3-dev build-essential libpq-dev \
  certbot python3-certbot-nginx ufw fail2ban unattended-upgrades git curl ca-certificates

echo "==> Fuseau horaire et mises à jour de sécurité automatiques"
timedatectl set-timezone Africa/Douala || true
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> Mémoire d'échange (2 Go) si absente"
if ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> Pare-feu (SSH, HTTP, HTTPS)"
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

echo "==> Fail2ban (bannit les IP qui forcent SSH)"
cat > /etc/fail2ban/jail.d/sshd.local <<'EOF'
[sshd]
enabled = true
maxretry = 5
bantime = 1h
EOF
systemctl enable --now fail2ban
systemctl restart fail2ban

echo "==> Utilisateur applicatif et dossiers"
id "$APP_USER" >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/$APP_USER --shell /usr/sbin/nologin "$APP_USER"
mkdir -p $APP_DIR/backend $APP_DIR/frontend $APP_DIR/media $APP_DIR/static $APP_DIR/backups $CONF_DIR
chown -R $APP_USER:$APP_USER $APP_DIR
chmod 755 $APP_DIR
usermod -aG $APP_USER www-data   # Nginx lit le socket gunicorn et les fichiers envoyés

echo "==> Base PostgreSQL"
if [ ! -f "$CONF_FILE" ]; then
  DB_PASSWORD="$(openssl rand -hex 24)"
  SECRET_KEY="$(openssl rand -base64 64 | tr -d '\n=+/')"
  sudo -u postgres psql -v ON_ERROR_STOP=1 <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'paroisse') THEN
    CREATE ROLE paroisse LOGIN PASSWORD '$DB_PASSWORD';
  ELSE
    ALTER ROLE paroisse PASSWORD '$DB_PASSWORD';
  END IF;
END \$\$;
SQL
  sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='paroisse'" | grep -q 1 \
    || sudo -u postgres createdb -O paroisse paroisse

  echo "==> Fichier de configuration $CONF_FILE (secrets générés ici, jamais dans Git)"
  cat > "$CONF_FILE" <<EOF
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=$SECRET_KEY
DJANGO_ALLOWED_HOSTS=$DOMAIN,$SERVER_IP
CSRF_TRUSTED_ORIGINS=https://$DOMAIN
CORS_ALLOWED_ORIGINS=https://$DOMAIN
DATABASE_URL=postgres://paroisse:$DB_PASSWORD@127.0.0.1:5432/paroisse
MEDIA_ROOT=$APP_DIR/media
STATIC_ROOT=$APP_DIR/static
NUM_PROXIES=1
SECURE_SSL_REDIRECT=false
GOOGLE_CLIENT_ID=
BOOTSTRAP_ADMIN_EMAILS=
THROTTLE_PUBLIC_SUBMIT=20/hour
EOF
  chown root:$APP_USER "$CONF_FILE"
  chmod 640 "$CONF_FILE"
fi

echo "==> Commande d'administration : paroisse-manage <commande>"
cat > /usr/local/bin/paroisse-manage <<EOF
#!/usr/bin/env bash
set -a; . $CONF_FILE; set +a
cd $APP_DIR/backend
exec sudo -E -u $APP_USER $APP_DIR/backend/.venv/bin/python manage.py "\$@"
EOF
chmod 755 /usr/local/bin/paroisse-manage

echo "==> Sauvegarde quotidienne de la base et des fichiers (14 jours gardés)"
cat > /etc/cron.daily/paroisse-backup <<EOF
#!/usr/bin/env bash
set -e
STAMP=\$(date +%F)
sudo -u postgres pg_dump paroisse | gzip > $APP_DIR/backups/db-\$STAMP.sql.gz
tar -czf $APP_DIR/backups/media-\$STAMP.tar.gz -C $APP_DIR media
find $APP_DIR/backups -type f -mtime +14 -delete
EOF
chmod 755 /etc/cron.daily/paroisse-backup

echo "==> Terminé. Étape suivante : lancer deploy/deploy.sh depuis le poste de développement."
