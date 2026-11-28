#!/usr/bin/env bash
# Installation initiale du serveur Oracle Cloud (Ubuntu 24.04, ARM A1.Flex).
# À lancer une seule fois, en tant qu'utilisateur "ubuntu" :
#   scp -i ~/.ssh/odoo_academy_oracle deploy/oracle/bootstrap.sh ubuntu@<IP>:/tmp/
#   ssh -i ~/.ssh/odoo_academy_oracle ubuntu@<IP> 'sudo bash /tmp/bootstrap.sh'
# Le script est rejouable : chaque étape vérifie si elle est déjà faite.
# Références : docs/infra/serveurs.md (section 5) et docs/securite/regles-securite.md.
set -euo pipefail

DEPLOY_USER="deploy"
export DEBIAN_FRONTEND=noninteractive

log() { printf '\n==> %s\n' "$*"; }

[ "$(id -u)" -eq 0 ] || { echo "Lancer avec sudo." >&2; exit 1; }

log "1/7 Mise à jour du système et paquets de base"
apt-get update -q
apt-get upgrade -yq
apt-get install -yq ca-certificates curl gnupg fail2ban unattended-upgrades iptables-persistent

log "2/7 Mises à jour de sécurité automatiques"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

log "3/7 Utilisateur de déploiement '${DEPLOY_USER}' (clé SSH reprise de 'ubuntu')"
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$DEPLOY_USER"
fi
install -d -m 700 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "/home/${DEPLOY_USER}/.ssh"
install -m 600 -o "$DEPLOY_USER" -g "$DEPLOY_USER" /home/ubuntu/.ssh/authorized_keys "/home/${DEPLOY_USER}/.ssh/authorized_keys"
install -d -m 750 -o "$DEPLOY_USER" -g "$DEPLOY_USER" /srv/odoo-academy

log "4/7 Durcissement SSH (clé uniquement, pas de root)"
cat > /etc/ssh/sshd_config.d/99-odoo-academy.conf <<EOF
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
LoginGraceTime 30
X11Forwarding no
AllowUsers ubuntu ${DEPLOY_USER}
EOF
sshd -t            # refuse de continuer si la configuration est invalide
systemctl reload ssh

log "5/7 fail2ban (protection SSH)"
cat > /etc/fail2ban/jail.d/sshd.local <<'EOF'
[sshd]
enabled = true
maxretry = 5
findtime = 10m
bantime = 1h
EOF
systemctl enable --now fail2ban
systemctl restart fail2ban

log "6/7 Pare-feu : ouvrir 80 et 443 (les images Oracle n'autorisent que le 22)"
# Les images Ubuntu d'Oracle ont des règles iptables qui rejettent tout sauf SSH.
# On insère 80/443 juste avant la première règle REJECT, sans toucher au reste.
# (Il faut AUSSI ouvrir 80/443 dans la "Security List" du VCN, côté console Oracle.)
for port in 80 443; do
  if ! iptables -C INPUT -p tcp -m state --state NEW --dport "$port" -j ACCEPT 2>/dev/null; then
    pos=$(iptables -L INPUT --line-numbers -n | awk '/REJECT/ {print $1; exit}')
    if [ -n "$pos" ]; then
      iptables -I INPUT "$pos" -p tcp -m state --state NEW --dport "$port" -j ACCEPT
    else
      iptables -A INPUT -p tcp -m state --state NEW --dport "$port" -j ACCEPT
    fi
  fi
done
netfilter-persistent save

log "7/7 Docker Engine + Compose (dépôt officiel, arm64)"
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
# Journaux Docker limités en taille, pour ne pas remplir le disque.
cat > /etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "5" },
  "live-restore": true
}
EOF
systemctl enable docker
systemctl restart docker
usermod -aG docker "$DEPLOY_USER"

log "Terminé. Vérification rapide :"
echo "  Architecture : $(uname -m)"
echo "  Docker       : $(docker --version)"
echo "  Compose      : $(docker compose version)"
echo "  RAM          : $(free -h | awk '/Mem:/ {print $2}')"
echo "  Ports ouverts (iptables) :"
iptables -L INPUT -n | awk '/ACCEPT.*dpt:(22|80|443)/'
echo
echo "Testez maintenant, SANS fermer la session actuelle :"
echo "  ssh -i ~/.ssh/odoo_academy_oracle ${DEPLOY_USER}@<IP> docker ps"
