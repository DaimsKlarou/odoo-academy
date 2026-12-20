"""Modèles SQLAlchemy de la plateforme."""

import uuid
from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    Uuid,
    false,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class UTCDateTime(TypeDecorator):
    """Datetime toujours en UTC : stocké sans fuseau, relu avec tzinfo=UTC (identique sur PostgreSQL et SQLite)."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Datetime sans fuseau horaire refusé : utiliser datetime.now(UTC)")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value is not None else None


class Base(DeclarativeBase):
    pass


class Role(StrEnum):
    APPRENANT = "apprenant"
    MENTOR = "mentor"
    FORMATEUR = "formateur"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20), default=Role.APPRENANT)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)

    # Préférences
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Abidjan")
    daily_goal_minutes: Mapped[int] = mapped_column(Integer, default=30)

    # Progression : modifiée uniquement par le serveur (règle 10)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    grade_level: Mapped[int] = mapped_column(Integer, default=0)

    # Temps actif et série
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    streak_current: Mapped[int] = mapped_column(Integer, default=0)
    streak_best: Mapped[int] = mapped_column(Integer, default=0)
    last_goal_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    freeze_used_week: Mapped[str | None] = mapped_column(String(8), nullable=True)

    # Réglages et classement (docs/produit/mecaniques.md, sections 10 et 11)
    pseudo: Mapped[str | None] = mapped_column(String(24), unique=True, nullable=True)
    leaderboard_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    theme: Mapped[str] = mapped_column(String(8), default="system", server_default="system")
    reminder_hour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reduced_motion: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    # Photo de profil : 0 = aucune ; sinon un numéro qui change à chaque nouvelle photo (invalide le cache navigateur).
    avatar_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    # Communauté : profil public (pseudo, avatar, grade, bio), demandes de connexion, e-mail des messages non lus.
    bio: Mapped[str | None] = mapped_column(String(280), nullable=True)
    accepts_connections: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    message_email: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Langue de l'interface Odoo dans les labs (code de langue Odoo). Français par défaut ; l'apprenant peut la changer.
    lab_lang: Mapped[str] = mapped_column(String(5), default="fr_FR", server_default="fr_FR")


class RefreshToken(Base):
    """Jeton de rafraîchissement opaque, stocké haché, à usage unique (rotation).

    Tous les jetons issus d'une même connexion partagent une `family_id` : si un jeton déjà utilisé est
    présenté à nouveau (vol probable), toute la famille est révoquée.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AuditEvent(Base):
    """Journal des événements de sécurité (règle 26). Sert aussi au comptage des échecs de connexion."""

    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_event_at", "event", "at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime)
    event: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    # Empreinte SHA-256 de l'e-mail saisi : permet de compter les échecs sans stocker d'adresses inconnues.
    subject: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ip: Mapped[str | None] = mapped_column(String(45), nullable=True, index=True)
    detail: Mapped[str | None] = mapped_column(String(300), nullable=True)


class LabStatus(StrEnum):
    QUEUED = "queued"  # plateforme pleine : l'apprenant attend une place (aucune ressource n'est encore créée)
    STARTING = "starting"
    RUNNING = "running"
    SLEEPING = "sleeping"  # sans trafic : conteneur arrêté (mémoire libérée), base conservée pour reprendre
    STOPPED = "stopped"
    FAILED = "failed"


class LabSession(Base):
    """Une instance Odoo d'apprenant pour un lab (docs/infra/serveurs.md, section 4)."""

    __tablename__ = "lab_sessions"
    __table_args__ = (Index("ix_lab_sessions_user_status", "user_id", "status"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    lab_id: Mapped[str] = mapped_column(String(64), index=True)
    odoo_version: Mapped[str] = mapped_column(String(4), default="19", server_default="19")
    status: Mapped[str] = mapped_column(String(16), default=LabStatus.STARTING)
    # Étape du démarrage affichée à l'apprenant : modele, copie, personnalisation, demarrage, pret.
    phase: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # False : lab préparé en arrière-plan pendant que l'apprenant lit le ticket, pas encore ouvert.
    claimed: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    name: Mapped[str] = mapped_column(String(32), unique=True)  # lab_<court> : base, rôle et conteneur
    url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Identifiants du consultant et clés API JSON-2, chiffrés (Fernet) : jamais stockés en clair.
    secrets: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_activity_at: Mapped[datetime] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    xp_awarded: Mapped[int] = mapped_column(Integer, default=0)


class LabAttempt(Base):
    """Une correction demandée par l'apprenant, avec le résultat de chaque vérification."""

    __tablename__ = "lab_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lab_sessions.id", ondelete="CASCADE"), index=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime)
    passed: Mapped[bool] = mapped_column(Boolean)
    results: Mapped[list] = mapped_column(JSON)


class LearnerProfile(Base):
    """Réponses au questionnaire d'orientation (docs/produit/orientation.md)."""

    __tablename__ = "learner_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    odoo_version: Mapped[str] = mapped_column(String(4))
    version_choice: Mapped[str] = mapped_column(String(8))  # "17", "18", "19" ou "inconnue"
    objectif: Mapped[str] = mapped_column(String(32))
    poste: Mapped[str] = mapped_column(String(32))
    niveaux: Mapped[dict] = mapped_column(JSON)
    modules_prioritaires: Mapped[list] = mapped_column(JSON)
    secteur: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)


class LessonProgress(Base):
    """Leçon de l'Académie validée (70 %), par version d'Odoo de l'apprenant."""

    __tablename__ = "lesson_progress"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lesson_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    odoo_version: Mapped[str] = mapped_column(String(4), primary_key=True)
    best_score: Mapped[int] = mapped_column(Integer, default=0)  # pourcentage
    validated_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    xp_awarded: Mapped[int] = mapped_column(Integer, default=0)
    # Lecture du cours en diaporama : les exercices ne s'ouvrent qu'après la dernière diapositive (anti-saut).
    opened_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class PlacementAttempt(Base):
    """Test de niveau d'un module : 15 questions tirées au hasard, 20 minutes, 12 bonnes réponses."""

    __tablename__ = "placement_attempts"
    __table_args__ = (Index("ix_placement_user_module", "user_id", "module", "odoo_version"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    module: Mapped[str] = mapped_column(String(32))
    odoo_version: Mapped[str] = mapped_column(String(4))
    # [{"id": "t03", "ordre": [2, 0, 1, 3]}] : questions tirées et ordre des choix présenté
    questions: Mapped[list] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    deadline: Mapped[datetime] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class DailyActivity(Base):
    __tablename__ = "daily_activity"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    active_seconds: Mapped[int] = mapped_column(Integer, default=0)
    goal_seconds: Mapped[int] = mapped_column(Integer)
    goal_met: Mapped[bool] = mapped_column(Boolean, default=False)


class InterviewAttempt(Base):
    """Entretien d'embauche pour un grade : 4 épreuves, 70 % de moyenne et 50 % par épreuve, 48 h après un échec."""

    __tablename__ = "interview_attempts"
    __table_args__ = (Index("ix_interview_user_grade", "user_id", "grade", "odoo_version"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    grade: Mapped[int] = mapped_column(Integer)
    odoo_version: Mapped[str] = mapped_column(String(4))
    # {"technique": [{"id": "e04", "ordre": [2, 0, 1, 3]}], "situation": [...]} : questions et ordre des choix
    questions: Mapped[dict] = mapped_column(JSON)
    # {"technique": 80, "pratique": 100, ...} et le détail présenté dans le rapport final
    scores: Mapped[dict] = mapped_column(JSON, default=dict)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    deadline: Mapped[datetime] = mapped_column(UTCDateTime)
    practical_started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    practical_deadline: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class Certificate(Base):
    """Certificat de grade, vérifiable publiquement par son numéro (nom, grade, version, date, mention)."""

    __tablename__ = "certificates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interview_attempts.id", ondelete="CASCADE"))
    grade: Mapped[int] = mapped_column(Integer)
    odoo_version: Mapped[str] = mapped_column(String(4))
    holder_name: Mapped[str] = mapped_column(String(80))  # nom au jour de la délivrance
    score: Mapped[int] = mapped_column(Integer)
    mention: Mapped[str] = mapped_column(String(20))
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Note(Base):
    """Page du bloc-notes. Contenu en blocs (éditeur façon Notion, `content`) ; `body` en est l'export Markdown
    (recherche, export, notes de cours). Une ancienne note n'a que `body` : l'éditeur la convertit à l'ouverture."""

    __tablename__ = "notes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text, default="")
    content: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)
    icon: Mapped[str | None] = mapped_column(String(16), nullable=True, default=None)
    # Sous-page : trois niveaux au plus (contrôlé par l'API).
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=True, default=None
    )
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Note prise pendant un cours : la leçon et la diapo (0 = titre), comme l'horodatage d'une vidéo.
    lesson_id: Mapped[str | None] = mapped_column(String(64), index=True, default=None)
    slide: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)


class NoteTask(Base):
    """Case à cocher d'une note, recopiée à chaque enregistrement : vue « Mes tâches » et rappels d'échéance.

    `tid` est l'identifiant stable du bloc dans le contenu (attribut du taskItem) : cocher la tâche depuis la vue
    « Mes tâches » coche aussi la case dans la note.
    """

    __tablename__ = "note_tasks"
    __table_args__ = (Index("ix_note_task_user_open", "user_id", "done", "due_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    note_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    tid: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(String(500))
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    remind: Mapped[bool] = mapped_column(Boolean, default=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    notified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class PasswordReset(Base):
    """Lien de réinitialisation du mot de passe : jeton haché, usage unique, 30 minutes."""

    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class UserAvatar(Base):
    """Photo de profil : image réencodée par le serveur (WebP 256x256), jamais le fichier envoyé par l'utilisateur."""

    __tablename__ = "user_avatars"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    content_type: Mapped[str] = mapped_column(String(32), default="image/webp")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Notification(Base):
    """Notification du centre de notifications (la cloche) : historique de 30 jours, lue ou non."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notification_user_at", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))  # grade, certificat, mention (et défi, à venir)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AdventureProgress(Base):
    """Progression d'un défi d'aventure (lab sur mesure) : meilleur score, temps, indices, XP déjà accordée."""

    __tablename__ = "adventure_progress"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    odoo_version: Mapped[str] = mapped_column(String(4), primary_key=True)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_score: Mapped[int] = mapped_column(Integer, default=0)
    last_fixed: Mapped[int] = mapped_column(Integer, default=0)
    best_score: Mapped[int] = mapped_column(Integer, default=0)
    best_fixed: Mapped[int] = mapped_column(Integer, default=0)
    best_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    solved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    xp_awarded: Mapped[int] = mapped_column(Integer, default=0)


# --- Communauté : connexions, messagerie, publications (migration 0014) ---


class Connection(Base):
    """Demande de connexion entre deux membres : « attente », puis « acceptee » ou « refusee » (7 jours de répit)."""

    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("requester_id", "addressee_id", name="uq_connection_pair"),
        Index("ix_connection_addressee", "addressee_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requester_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    addressee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(12), default="attente")
    message: Mapped[str | None] = mapped_column(String(280), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class UserBlock(Base):
    """Blocage : plus de demande, de message privé ni de profil visible entre les deux personnes."""

    __tablename__ = "user_blocks"

    blocker_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    blocked_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Media(Base):
    """Image envoyée (message ou publication) : réencodée en WebP par le serveur, jamais servie telle quelle."""

    __tablename__ = "media"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    usage: Mapped[str] = mapped_column(String(12))  # message | publication
    content: Mapped[bytes] = mapped_column(LargeBinary)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Conversation(Base):
    """Conversation : « prive » (deux membres connectés), « groupe » (créé par l'équipe) ou « grade » (officiel)."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(8))
    title: Mapped[str | None] = mapped_column(String(80), nullable=True)
    description: Mapped[str | None] = mapped_column(String(280), nullable=True)
    icon: Mapped[str | None] = mapped_column(String(16), nullable=True)
    category: Mapped[str | None] = mapped_column(String(12), nullable=True)  # challenge | offres | defis | libre
    announce: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    grade_level: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)
    pair_key: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_message_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ConversationMember(Base):
    """Membre d'une conversation : rôle, dernier message lu, fond choisi, suivi de l'e-mail des non-lus."""

    __tablename__ = "conversation_members"

    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(8), default="membre")  # admin | membre
    joined_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_read_id: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    background: Mapped[str | None] = mapped_column(String(24), nullable=True)
    unread_since: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    emailed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Message(Base):
    """Message d'une conversation : texte, image, réponse citée ou carte (challenge, offre, défi)."""

    __tablename__ = "messages"
    __table_args__ = (Index("ix_message_conversation", "conversation_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(String(2000), default="")
    media_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id", ondelete="SET NULL"), nullable=True)
    reply_to_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"), nullable=True)
    card: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class MessageReaction(Base):
    """Réaction (un emoji par personne et par message, comme WhatsApp)."""

    __tablename__ = "message_reactions"

    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    emoji: Mapped[str] = mapped_column(String(16))


class CardParticipation(Base):
    """« Je participe » / « Je postule » sur une carte de groupe."""

    __tablename__ = "card_participations"

    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Report(Base):
    """Signalement d'un message, d'une publication, d'un commentaire ou d'un membre, traité par l'équipe."""

    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("reporter_id", "target_kind", "target_id", name="uq_report_once"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reporter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    target_kind: Mapped[str] = mapped_column(String(12))
    target_id: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(String(280))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    handled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Post(Base):
    """Publication du blog communautaire : document de l'éditeur en blocs, brouillon ou publiée."""

    __tablename__ = "posts"
    __table_args__ = (Index("ix_post_published", "published", "published_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(140))
    content: Mapped[dict] = mapped_column(JSON)
    body: Mapped[str] = mapped_column(Text, default="")  # Markdown dérivé : recherche, extrait, export
    module: Mapped[str | None] = mapped_column(String(24), nullable=True)
    kind: Mapped[str] = mapped_column(String(16), default="astuce")  # astuce | retour | question | opportunite
    cover_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media.id", ondelete="SET NULL"), nullable=True)
    published: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class PostComment(Base):
    """Commentaire d'une publication ; une réponse pointe vers le commentaire d'origine (un seul niveau)."""

    __tablename__ = "post_comments"
    __table_args__ = (Index("ix_comment_post", "post_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("post_comments.id", ondelete="CASCADE"), nullable=True)
    body: Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    deleted: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class PostReaction(Base):
    __tablename__ = "post_reactions"

    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    emoji: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)


class PostBookmark(Base):
    __tablename__ = "post_bookmarks"

    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
