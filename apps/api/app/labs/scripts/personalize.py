# Exécuté dans `odoo shell` sur la base d'une nouvelle session de lab (la variable `env` est fournie par Odoo).
# Rend la session unique : mot de passe du consultant et clés API du correcteur propres à cette session,
# pour qu'aucun secret ne soit partagé entre les labs clonés depuis la même base modèle.
import datetime
import json
import os

password = os.environ["LAB_CONSULTANT_PASSWORD"]
admin = env.ref("base.user_admin")  # noqa: F821
admin.write({"login": "consultant", "password": password})

expiration = datetime.datetime.now() + datetime.timedelta(days=1)
apikeys = env["res.users.apikeys"]  # noqa: F821
keys = {"__admin__": apikeys.with_user(admin).sudo()._generate(None, "Correcteur Academy", expiration)}
for login in filter(None, os.environ.get("LAB_KEY_USERS", "").split(",")):
    user = env["res.users"].with_context(active_test=False).search([("login", "=", login)], limit=1)  # noqa: F821
    if not user:
        raise ValueError(f"Utilisateur {login} absent de la base du lab")
    keys[login] = apikeys.with_user(user).sudo()._generate(None, "Correcteur Academy", expiration)

env.cr.commit()  # noqa: F821
print("ACADEMY_RESULT:" + json.dumps({"api_keys": keys}))
