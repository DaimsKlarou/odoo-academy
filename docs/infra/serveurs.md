# Serveurs et hébergement — Odoo Academy

Ce document décrit comment les serveurs sont organisés et utilisés. Les règles de sécurité numérotées
renvoient à `docs/securite/regles-securite.md`.

## 1. Environnements

| Environnement | Rôle | Données | Accès |
|---|---|---|---|
| `dev` | Poste développeur, `docker compose` | Fictives | Développeur |
| `staging` | Préproduction, identique à la prod en plus petit ; scans DAST (règle 27) | Fictives, jamais de copie de prod non anonymisée | Équipe |
| `prod` | Plateforme ouverte aux apprenants | Réelles | Déploiement par CI uniquement |

Aucun déploiement manuel en prod : tout passe par la CI (tests, gitleaks, audits de dépendances, scan d'images).

## 2. Topologie cible (Kubernetes)

```
Internet
   │  DNS + WAF/anti-DDoS (Cloudflare ou équivalent)
   ▼
Ingress Nginx (TLS cert-manager, HSTS, limit_req, en-têtes)      ← règles 6, 13, 14, 21
   ├── app.<domaine>          → web (Next.js)      ┐
   ├── api.<domaine>          → api (FastAPI)      │ pool « plateforme »
   │                            workers (correction, orchestration)
   │                            Redis              ┘
   └── *.labs.<domaine>       → proxy d'authentification des labs
                                  │
                                  ▼
                        pool « labs » (nœuds dédiés, gVisor/Kata)    ← règles L1–L6
                          namespace lab-<session> :
                            Odoo 19 + PostgreSQL éphémère + terminal
                            NetworkPolicy deny-all, ResourceQuota, TTL

PostgreSQL plateforme : service managé ou cluster dédié (hors pool labs), sauvegardes PITR
Stockage objet (MinIO/S3) : livrables, dumps modèles des labs (jamais exposés en HTTP)
Supervision : Prometheus, Grafana, Loki, Alertmanager (namespace monitoring)
```

**Principe clé** : les labs (code non fiable) et la plateforme (données des apprenants) ne partagent
ni nœuds, ni réseau, ni secrets.

## 3. Phase MVP : un seul serveur

### 3.1 Hébergement retenu (décision du 28/11/2026) : gratuit

| Rôle | Hébergeur | Offre |
|---|---|---|
| PWA Next.js | Vercel | Hobby (gratuit, **usage non commercial uniquement**) |
| API, orchestrateur, labs Odoo, PostgreSQL, Redis, supervision | Oracle Cloud | Always Free : VM `VM.Standard.A1.Flex` ARM, **2 OCPU / 12 Go**, Ubuntu 24.04, 200 Go de disque |
| DNS, TLS de bord, anti-DDoS | Cloudflare | Gratuit |

- Capacité : environ 3 Go pour la plateforme et le système, soit **6 à 8 labs Odoo simultanés**. Suffisant pour un pilote.
- Installation du serveur : `deploy/oracle/bootstrap.sh` (durcissement SSH, fail2ban, mises à jour automatiques,
  pare-feu 80/443, Docker). Utilisateur de déploiement : `deploy`. Clé SSH dédiée : `~/.ssh/odoo_academy_oracle`.
- **Risques acceptés** :
  - pas de SLA ;
  - Oracle peut récupérer une VM gratuite inactive (CPU, réseau et mémoire sous 20 % pendant 7 jours) ;
    passer le compte en « Pay As You Go » réduirait ce risque, à confirmer auprès d'Oracle ;
  - architecture ARM : toutes les images Docker doivent exister en arm64 ;
  - Vercel Hobby interdit l'usage commercial : passer en Pro (ou servir le front depuis la VM) si la formation devient payante.
- Sur cette VM, les labs DevOps imbriqués (Docker-in-Docker, Kubernetes) ne sont pas proposés.

### 3.2 Serveur unique cible quand la plateforme grandit

- **Taille indicative** : 16 vCPU, 64 Go RAM, 500 Go NVMe.
- Un lab Odoo (Odoo + PostgreSQL) consomme environ 0,8 à 1,2 Go actif. En réservant environ 10 Go pour la
  plateforme et le système, cela donne une **quarantaine de labs simultanés**. À mesurer en charge réelle avant d'ouvrir.
- Les labs tournent avec le runtime gVisor (`runsc`), un réseau Docker interne sans sortie, et des limites
  `--memory`, `--cpus`, `--pids-limit`.
- Les labs DevOps imbriqués (Docker, Kubernetes) ne sont **pas** proposés sur ce serveur : ils attendent le pool isolé de la phase 3.

## 4. Cycle de vie d'un lab

1. L'apprenant ouvre un exercice → l'API vérifie ses droits et ses quotas (règles 3 et 6).
2. L'orchestrateur crée le lab depuis une base modèle (clone `CREATE DATABASE … TEMPLATE`, quelques secondes).
3. Le lab est accessible via `https://<session>.labs.<domaine>` derrière le proxy d'authentification (cookie de lab signé, règle 15).
4. Le terminal passe par l'API (WebSocket → exec), journalisé (règle 26).
5. Correction : un conteneur correcteur séparé interroge le lab (JSON-RPC, tests, état) et renvoie le score à l'API (règles 10 et L5).
6. Sans trafic HTTP, le lab se met en veille après 10 min (conteneur arrêté, base conservée, reprise en quelques secondes), puis est supprimé après 30 min d'inactivité ; durée de vie maximale 3 h. Quand la plateforme est pleine, la demande attend dans une file d'attente (rang visible). Un gardien nettoie aussi les conteneurs et bases orphelins. Détails, mesures et plan de montée en charge : [capacite-labs.md](capacite-labs.md). Le travail de l'apprenant (modules, dump) est sauvegardé dans le stockage objet s'il le demande.

**Quotas par défaut d'un lab** : 1 vCPU, 1,2 Go RAM, 5 Go disque, 512 processus, 1 lab actif par apprenant.

## 5. Accès aux serveurs

- SSH par clé uniquement, pas de connexion root, pas de mot de passe ; accès via bastion ou VPN (WireGuard).
- `fail2ban`, pare-feu « tout refuser » sauf 443 (public) et SSH (depuis le bastion).
- Mises à jour de sécurité automatiques (`unattended-upgrades`), redémarrages planifiés.
- Accès `kubectl` en prod : comptes nominatifs, RBAC au moindre privilège, journal d'audit Kubernetes activé.

## 6. Sauvegardes et reprise

- Base plateforme : sauvegarde complète quotidienne + WAL continu (restauration à un instant précis), chiffrées, copiées hors site.
- Stockage objet : versionnement + réplication hors site.
- Labs : éphémères, pas de sauvegarde (hors export demandé par l'apprenant).
- **Test de restauration mensuel** sur staging, consigné. Une sauvegarde jamais restaurée n'est pas une sauvegarde.
- Objectifs : RPO 15 min, RTO 4 h pour la plateforme.

## 7. Supervision

| Quoi | Indicateurs | Alerte |
|---|---|---|
| Disponibilité | Sondes HTTP externes sur web, api, un lab témoin | Indisponibilité > 2 min |
| API | Latence p95, taux d'erreurs 5xx | p95 > 1 s ou 5xx > 2 % |
| Labs | Nombre actifs, temps de création, échecs de création | Création > 60 s, capacité > 85 % |
| Sécurité | Échecs de connexion, 403/429, trafic sortant des labs, CPU anormal | Voir règle 26 |
| Système | CPU, RAM, disque, certificats | Disque > 80 %, certificat < 14 jours |
| Sauvegardes | Dernière sauvegarde réussie | > 26 h |

## 8. Évolutions prévues

- Phase 2 : passage à Kubernetes (pools plateforme et labs séparés, autoscaling du pool labs).
- Phase 3 : pool « labs DevOps » sur machines virtuelles légères (Kata ou Firecracker) pour les exercices Docker, Kubernetes et supervision.
