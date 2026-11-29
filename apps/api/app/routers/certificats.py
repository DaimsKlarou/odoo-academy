"""Certificats de grade : liste et détail pour leur titulaire, vérification publique par numéro."""

import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user, get_now
from app.domain.grades import grade_for_level
from app.models import Certificate, User

router = APIRouter(tags=["certificats"])

NUMBER_RE = re.compile(r"^OA-\d{2}-\d{4}-[A-Z]{3}-\d{5}$")
VERIFY_EVENT = "certificate_verify"
VERIFY_LIMIT = 30  # consultations par heure et par adresse IP (règle 26)


def _out(certificate: Certificate) -> dict:
    return {
        "numero": certificate.number,
        "nom": certificate.holder_name,
        "grade": certificate.grade,
        "grade_titre": grade_for_level(certificate.grade).title,
        "odoo_version": certificate.odoo_version,
        "score": certificate.score,
        "mention": certificate.mention,
        "date": certificate.issued_at,
    }


@router.get("/certificats")
def my_certificates(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Certificate).where(Certificate.user_id == user.id).order_by(Certificate.grade))
    return [_out(row) for row in rows]


@router.get("/certificats/{numero}")
def my_certificate(numero: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    certificate = db.scalar(select(Certificate).where(Certificate.number == numero))
    if certificate is None or certificate.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Certificat introuvable")
    return _out(certificate)


@router.get("/verifier/{numero}")
def verify(
    numero: str,
    request: Request,
    db: Session = Depends(get_db),
    now: datetime = Depends(get_now),
) -> dict:
    """Page publique : nom, grade, version, date et mention, rien d'autre (docs/produit/mecaniques.md, §9)."""
    ip = audit.client_ip(request)
    if audit.count_recent(db, VERIFY_EVENT, now, timedelta(hours=1), ip=ip) >= VERIFY_LIMIT:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de vérifications : réessayez plus tard.")
    audit.record(db, VERIFY_EVENT, now, ip=ip, subject=numero[:64])
    db.commit()
    certificate = (
        db.scalar(select(Certificate).where(Certificate.number == numero)) if NUMBER_RE.match(numero) else None
    )
    if certificate is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun certificat ne porte ce numéro.")
    data = _out(certificate)
    return {key: data[key] for key in ("numero", "nom", "grade_titre", "odoo_version", "mention", "date")}
