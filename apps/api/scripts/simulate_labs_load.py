"""Simule l'arrivée de N apprenants qui lancent tous un lab, et vérifie que la plateforme tient ses limites.

Exécute les vraies fonctions d'admission du service (places, file d'attente FIFO, démarrages limités) avec un moteur
factice : aucun Docker, aucune mémoire d'Odoo n'est mesurée. Voir docs/infra/capacite-labs.md pour ce que cela prouve
et ce que cela ne prouve pas.

    cd apps/api
    PYTHONPATH=. uv run python scripts/simulate_labs_load.py 1000 --slots 120
    PYTHONPATH=. uv run python scripts/simulate_labs_load.py 20000 --slots 120 --window 1 --queue-max 200
"""

import argparse
import sys
import time

from tests.simulation import simulate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("users", type=int, help="nombre d'apprenants qui demandent un lab")
    parser.add_argument("--slots", type=int, required=True, help="labs simultanés autorisés (ACADEMY_LABS_MAX_ACTIVE)")
    parser.add_argument(
        "--parallel", type=int, default=2, help="démarrages simultanés (ACADEMY_LABS_MAX_PARALLEL_STARTS)"
    )
    parser.add_argument("--window", type=int, default=1, help="minutes sur lesquelles les demandes arrivent (défaut 1)")
    parser.add_argument("--lab-min", type=int, default=10, help="durée minimale d'utilisation d'un lab, en minutes")
    parser.add_argument("--lab-max", type=int, default=30, help="durée maximale d'utilisation d'un lab, en minutes")
    parser.add_argument("--start-min", type=int, default=1, help="durée d'un démarrage, en minutes (défaut 1)")
    parser.add_argument("--queue-max", type=int, default=None, help="taille maximale de la file (défaut : illimitée)")
    args = parser.parse_args()

    began = time.time()
    r = simulate(
        users=args.users,
        slots=args.slots,
        parallel=args.parallel,
        window_minutes=args.window,
        lab_minutes=(args.lab_min, args.lab_max),
        start_minutes=args.start_min,
        queue_max=args.queue_max,
    )
    print(f"{r['users']} demandes sur {args.window} min · {args.slots} places · {args.parallel} démarrages à la fois")
    print(f"  servis                 : {r['served']}")
    print(f"  refusés (file pleine)  : {r['rejected']}")
    print(f"  places occupées (max)  : {r['max_slots_used']} / {args.slots}")
    print(f"  démarrages en même temps (max) : {r['max_starting']} / {args.parallel}")
    print(f"  file d'attente (max)   : {r['max_queue']}")
    print(f"  attente médiane / p95 / max : {r['wait_median_min']} / {r['wait_p95_min']} / {r['wait_max_min']} min")
    print(f"  ordre d'arrivée violé  : {r['fifo_violations']} fois")
    print(f"  durée simulée          : {r['minutes']} min (calculée en {time.time() - began:.1f} s)")

    ok = (
        r["max_slots_used"] <= args.slots
        and r["max_starting"] <= args.parallel
        and r["fifo_violations"] == 0
        and r["served"] + r["rejected"] == r["users"]
    )
    print("  invariants             : " + ("respectés" if ok else "VIOLÉS"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
