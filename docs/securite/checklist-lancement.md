# Checklist avant mise en production

À remplir pour chaque mise en production majeure. Cocher uniquement si la vérification de la règle
(voir `regles-securite.md`) a été exécutée **sur l'environnement staging** ou en CI.

Version : ______  Date : ______  Responsable : ______

## Identité et accès
- [ ] 1. Routes protégées → 401 sans session ou avec jeton expiré
- [ ] 2. Mots de passe en Argon2id, aucun mot de passe dans les logs
- [ ] 3. Test anti-IDOR passé (A ne voit pas les données de B)
- [ ] 4. Routes admin → 403 pour un apprenant
- [ ] 5. Lien de réinitialisation : usage unique, expire à 15 min
- [ ] 6. Limitation de débit active (login, API, création de labs)

## Données et entrées
- [ ] 7. Schémas Pydantic stricts sur toutes les routes d'écriture
- [ ] 8. Semgrep/Bandit sans alerte d'injection SQL
- [ ] 9. Contenu utilisateur assaini (test `<script>` passé)
- [ ] 10. Scores et XP calculés côté serveur uniquement
- [ ] 11. Contrôle des fichiers envoyés (type, taille, antivirus)
- [ ] 12. Webhooks signés et protégés contre le rejeu

## Navigateur et transport
- [ ] 13. HTTPS partout, HSTS, note testssl ≥ A
- [ ] 14. En-têtes de sécurité présents (CSP, HSTS, nosniff, Referrer-Policy, frame-ancestors)
- [ ] 15. Cookies `__Host-`, HttpOnly, Secure, SameSite
- [ ] 16. Protection CSRF active
- [ ] 17. CORS limité au domaine de la PWA

## Secrets et configuration
- [ ] 18. Aucun secret dans le bundle JS
- [ ] 19. Aucun `.env` commité, secrets de prod dans le coffre
- [ ] 20. Mode debug désactivé (API, web, Odoo des labs « production »)
- [ ] 21. `/.git`, `/.env*`, `*.sql`, `*.bak` → 404
- [ ] 22. gitleaks sur tout l'historique : 0 résultat
- [ ] 23. Procédure de rotation des clés à jour

## Dépendances
- [ ] 24. pip-audit, npm audit, Trivy : aucune vulnérabilité haute ou critique
- [ ] 25. Pas de paquet inutilisé

## Supervision et audit
- [ ] 26. Journal d'audit et alertes testés (5 échecs → alerte)
- [ ] 27. Scan OWASP ZAP sur staging + rapport d'audit rédigé

## Labs
- [ ] L1. Labs sous gVisor/Kata, aucun conteneur privilégié
- [ ] L2. Sortie réseau des labs bloquée (test `curl` depuis un lab → échec)
- [ ] L3. Quotas et TTL appliqués (test : boucle mémoire → lab tué, pas le nœud)
- [ ] L4. Aucun secret plateforme visible depuis un lab (`env`, fichiers montés)
- [ ] L5. Correcteurs illisibles depuis le lab
- [ ] L6. Aucun lab DevOps imbriqué sur les nœuds plateforme

## Exploitation
- [ ] Dernière restauration de sauvegarde testée le : ______
- [ ] Alertes de supervision reçues par l'astreinte (test envoyé)

Décision : ☐ Mise en production autorisée  ☐ Refusée — points bloquants : ______
