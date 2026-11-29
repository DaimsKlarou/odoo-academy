# syntax=docker/dockerfile:1.7
#
# Image des labs Odoo Academy : Odoo 19 Enterprise sur la base de l'image officielle odoo:19
# (qui apporte Python 3.12, wkhtmltopdf et les dépendances système).
#
# IMAGE PRIVÉE : elle contient le code Odoo Enterprise. Ne jamais la pousser sur un registre public.
#
# Construction (voir README.md) :
#   bash images/odoo-lab/prepare-src.sh <sources Enterprise> <dossier allégé>
#   docker buildx build --load -t academy/odoo-lab:19e \
#     --build-context odoo_src=<dossier allégé> images/odoo-lab
FROM odoo:19

USER root
# Remplace le paquet Odoo Community de l'image par les sources Enterprise allégées.
RUN rm -rf /usr/lib/python3/dist-packages/odoo
COPY --from=odoo_src --chown=root:root odoo /usr/lib/python3/dist-packages/odoo
RUN python3 -c "import odoo.release as r; assert r.version_info[0] == 19, r.version_info; print('Odoo', r.version)" \
 && test -d /usr/lib/python3/dist-packages/odoo/addons/account_accountant

LABEL org.opencontainers.image.title="academy/odoo-lab" \
      org.opencontainers.image.description="Odoo 19 Enterprise pour les labs Odoo Academy (image privée)"

# Les labs tournent avec l'utilisateur non privilégié de l'image officielle (règle L1).
USER odoo
