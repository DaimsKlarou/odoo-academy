# syntax=docker/dockerfile:1.7
#
# Image des labs Odoo Academy : Odoo Enterprise (17, 18 ou 19) sur la base de l'image officielle odoo:<version>
# (qui apporte Python, wkhtmltopdf et les dépendances système de la version).
#
# IMAGE PRIVÉE : elle contient le code Odoo Enterprise. Ne jamais la pousser sur un registre public.
#
# Construction (voir README.md) :
#   bash images/odoo-lab/prepare-src.sh <sources Enterprise> <dossier allégé>
#   docker buildx build --load --build-arg ODOO_VERSION=19 -t academy/odoo-lab:19e \
#     --build-context odoo_src=<dossier allégé> images/odoo-lab
ARG ODOO_VERSION=19
FROM odoo:${ODOO_VERSION}
ARG ODOO_VERSION

USER root
# Remplace le paquet Odoo Community de l'image par les sources Enterprise allégées.
RUN rm -rf /usr/lib/python3/dist-packages/odoo
COPY --from=odoo_src --chown=root:root odoo /usr/lib/python3/dist-packages/odoo
RUN python3 -c "import odoo.release as r, sys; assert str(r.version_info[0]) == sys.argv[1], (r.version_info, sys.argv[1]); print('Odoo', r.version)" "${ODOO_VERSION}" \
 && test -d /usr/lib/python3/dist-packages/odoo/addons/account_accountant

LABEL org.opencontainers.image.title="academy/odoo-lab" \
      org.opencontainers.image.description="Odoo ${ODOO_VERSION} Enterprise pour les labs Odoo Academy (image privée)"

# Les labs tournent avec l'utilisateur non privilégié de l'image officielle (règle L1).
USER odoo
