"""Centre de notifications (la cloche) : création par les autres modules, historique de 30 jours.

Types actuels : « grade » (grade débloqué), « certificat » (certificat obtenu), « mention » (@pseudo dans un
groupe ou un commentaire), « tache » (échéance du bloc-notes, app.rappels), « message » (message privé, une par
conversation), « connexion_demande » et « connexion_acceptee », « groupe » (ajout à un groupe), « carte »
(challenge, offre ou défi publié dans un groupe), « commentaire », « reponse » et « reaction » (publications),
« entretien_pret » (XP du grade suivant atteinte, app.progression).
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import Notification

RETENTION = timedelta(days=30)


def notify(db: Session, user_id: uuid.UUID, kind: str, payload: dict, now: datetime) -> None:
    """Ajoute une notification à la transaction en cours : le commit est celui de l'appelant.

    Profite de la création pour effacer les notifications de plus de 30 jours de CETTE personne (requête indexée,
    sans parcourir toute la table) : l'historique reste borné sans tâche planifiée supplémentaire.
    """
    db.execute(delete(Notification).where(Notification.user_id == user_id, Notification.created_at < now - RETENTION))
    db.add(Notification(user_id=user_id, kind=kind, payload=payload, created_at=now))
