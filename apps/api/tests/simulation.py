"""Simulation de charge de l'admission des labs (places, file d'attente, démarrages limités), sans Docker.

Elle exécute les VRAIES fonctions du service (création de session, file d'attente, promotion, arrêt) sur une base
SQLite en mémoire avec un moteur factice, minute par minute, et vérifie les invariants de capacité.
Elle ne mesure PAS la mémoire ni le processeur d'Odoo : pour cela, voir docs/infra/capacite-labs.md.

    cd apps/api && uv run python scripts/simulate_labs_load.py 1000 --slots 120
"""

import random
import statistics
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.db import make_engine, make_sessionmaker
from app.labs import service
from app.models import Base, LabSession, LabStatus, Role, User


class _SimBackend:
    """Moteur factice : tout réussit tout de suite (la durée de démarrage est simulée par la boucle)."""

    def start(self, lab, name, version, on_phase=None, lang="fr_FR"):
        return SimpleNamespace(url=f"http://{name}.labs.test", host=name, secrets={"consultant": {}, "api_keys": {}})

    def stop(self, name):
        pass

    def ensure_running(self, name):
        return True


def simulate(
    users: int,
    slots: int,
    parallel: int = 2,
    window_minutes: int = 1,
    lab_minutes: tuple[int, int] = (10, 30),
    start_minutes: int = 1,
    queue_max: int | None = None,
    seed: int = 7,
) -> dict:
    """`users` apprenants arrivent uniformément pendant `window_minutes` ; chacun garde son lab `lab_minutes`."""
    rng = random.Random(seed)  # noqa: S311 - simulation déterministe, aucun usage cryptographique
    settings = Settings(
        _env_file=None,
        env="test",
        secret_key="cle-de-simulation-suffisamment-longue-0123456789",
        database_url="sqlite://",
        labs_max_active=slots,
        labs_max_parallel_starts=parallel,
        labs_queue_max=queue_max if queue_max is not None else users,
        labs_queue_timeout_minutes=10**6,
        labs_ttl_minutes=10**6,
        labs_idle_minutes=10**6,
    )
    engine = make_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = make_sessionmaker(engine)
    backend, lab = _SimBackend(), SimpleNamespace(id="sim-lab")
    catalog = {"sim-lab": lab}
    t0 = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)

    with factory() as db:
        db.add_all(
            User(email=f"u{i:05d}@sim.test", password_hash="x", display_name="u", role=Role.APPRENANT, created_at=t0)
            for i in range(users)
        )
        db.commit()
        user_ids = list(db.scalars(select(User.id).order_by(User.email)))
    arrivals: dict[int, list[int]] = {}
    for i in range(users):
        arrivals.setdefault(i * window_minutes // users, []).append(i)

    starting: dict = {}  # id de session -> minute où le démarrage se termine
    running_until: dict = {}
    arrival_minute: dict = {}
    rank: dict = {}  # id de session -> numéro d'arrivée (pour vérifier l'ordre de la file)
    promoted_ranks: list[int] = []
    waits: list[int] = []
    rejected = served = 0
    peak = {"slots": 0, "starting": 0, "queue": 0}
    minute = 0

    def spawn(_fn, *args):
        sid = args[-1]
        starting[sid] = minute + start_minutes
        promoted_ranks.append(rank[sid])

    while served + rejected < users and minute < 100_000:
        now = t0 + timedelta(minutes=minute)
        with factory() as db:
            for sid in [sid for sid, due in starting.items() if due <= minute]:
                del starting[sid]
                service.run_start(factory, settings, backend, lab, sid)
                running_until[sid] = minute + rng.randint(*lab_minutes)
                waits.append(minute - arrival_minute[sid])
            for sid in [sid for sid, due in running_until.items() if due <= minute]:
                del running_until[sid]
                service.stop_session(db, backend, db.get(LabSession, sid))
                served += 1
            for i in arrivals.get(minute, []):
                user = db.get(User, user_ids[i])
                try:
                    session = service.create_session(
                        db, settings, user, lab, now + timedelta(milliseconds=i), backend=backend
                    )
                except service.LabCapacityError:
                    rejected += 1
                    continue
                rank[session.id], arrival_minute[session.id] = i, minute
                if session.status == LabStatus.STARTING:
                    starting[session.id] = minute + start_minutes
            service.promote_queue(db, factory, settings, backend, catalog, now, spawn=spawn)
            peak["slots"] = max(peak["slots"], service.slots_used(db))
            peak["starting"] = max(peak["starting"], service.starting_count(db))
            peak["queue"] = max(peak["queue"], service.queue_length(db))
        minute += 1

    # Ordre d'arrivée respecté : les promotions de la file sortent dans l'ordre croissant des arrivées.
    fifo_violations = sum(1 for a, b in zip(promoted_ranks, promoted_ranks[1:], strict=False) if b < a)
    waits.sort()
    return {
        "users": users,
        "served": served,
        "rejected": rejected,
        "minutes": minute,
        "max_slots_used": peak["slots"],
        "max_starting": peak["starting"],
        "max_queue": peak["queue"],
        "fifo_violations": fifo_violations,
        "wait_median_min": statistics.median(waits) if waits else 0,
        "wait_p95_min": waits[max(0, int(len(waits) * 0.95) - 1)] if waits else 0,
        "wait_max_min": waits[-1] if waits else 0,
    }
