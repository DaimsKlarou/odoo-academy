#!/usr/bin/env bash
# Prépare une copie allégée des sources Odoo 19 Enterprise pour construire l'image des labs.
#
# Les sources Enterprise ne sont JAMAIS copiées dans ce dépôt : elles restent sur le poste (ou la VM) et la
# copie allégée part dans un dossier de travail hors dépôt. L'image produite est privée (licence Enterprise).
#
# Usage : bash images/odoo-lab/prepare-src.sh <sources Odoo 19 Enterprise> <dossier de sortie>
# Allègements :
#   - traductions : seulement le français (fr*.po) ;
#   - localisations : seulement Côte d'Ivoire, SYSCOHADA et France ;
#   - tests internes d'Odoo et fichiers compilés exclus.
set -euo pipefail

SRC=${1:?"chemin des sources Odoo Enterprise 17, 18 ou 19 (dossier contenant odoo/)"}
OUT=${2:?"dossier de sortie"}
[ -f "$SRC/odoo/release.py" ] || { echo "Sources Odoo introuvables dans $SRC" >&2; exit 1; }
grep -qE "version_info = \((17|18|19)," "$SRC/odoo/release.py" || { echo "Seules les versions 17, 18 et 19 sont prises en charge" >&2; exit 1; }
[ -d "$SRC/odoo/addons/account_accountant" ] || { echo "Ce ne sont pas des sources Enterprise (account_accountant absent)" >&2; exit 1; }

mkdir -p "$OUT"
rsync -a --delete --delete-excluded \
  --exclude '__pycache__/' --exclude '*.pyc' \
  --exclude 'addons/*/tests/' --exclude 'addons/test_*/' \
  --include 'addons/l10n_ci*/***' \
  --include 'addons/l10n_syscohada*/***' \
  --include 'addons/l10n_fr*/***' \
  --exclude 'addons/l10n_*/' \
  --include '*/i18n/fr*.po' --include '*/i18n/' --exclude '*/i18n/*' \
  --include '*/i18n_extra/fr*.po' --include '*/i18n_extra/' --exclude '*/i18n_extra/*' \
  "$SRC/odoo/" "$OUT/odoo/"

du -sh "$OUT/odoo" | awk '{print "Sources allégées : " $1}'
