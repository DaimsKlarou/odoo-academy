#!/usr/bin/env bash
# Crée le rôle PostgreSQL "academy" et la base "academy_dev" pour le développement local.
# Le mot de passe est lu dans apps/api/.env (ACADEMY_DB_PASSWORD) : il n'apparaît ni à l'écran ni dans
# l'historique du shell. psql demande le mot de passe de votre compte PostgreSQL administrateur.
#
# Usage (depuis apps/api) : bash scripts/create-dev-db.sh
set -euo pipefail

cd "$(dirname "$0")/.."
PW=$(grep '^ACADEMY_DB_PASSWORD=' .env | cut -d= -f2-)
[ -n "$PW" ] || { echo "ACADEMY_DB_PASSWORD absent de .env" >&2; exit 1; }

PSQL=${PSQL:-psql}
command -v "$PSQL" >/dev/null || PSQL=/opt/homebrew/opt/postgresql/bin/psql

# Les instructions sont envoyées sur l'entrée standard pour que psql remplace :'pw' en toute sécurité.
"$PSQL" -v ON_ERROR_STOP=1 -v pw="$PW" -d postgres <<'SQL'
SELECT 'CREATE ROLE academy LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'academy')\gexec
ALTER ROLE academy WITH LOGIN PASSWORD :'pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
SELECT 'CREATE DATABASE academy_dev OWNER academy' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'academy_dev')\gexec
SQL

echo "Rôle 'academy' et base 'academy_dev' prêts."
