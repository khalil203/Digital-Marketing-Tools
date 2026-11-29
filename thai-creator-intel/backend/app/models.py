"""Database tables (SQLAlchemy ORM models).

The Alembic migration in `alembic/versions/` creates exactly these tables, on SQLite
locally or on Supabase PostgreSQL in the cloud.
"""
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey,
    Index, Integer, Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from . import constants as C
from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Timestamps are always stored and returned in UTC (SQLite drops the timezone otherwise)."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False
    )


# ---------------------------------------------------------------- users & settings

class AppUser(TimestampMixin, Base):
    """Platform users. `id` is the Supabase Auth user UUID."""
    __tablename__ = "app_users"
    __table_args__ = (CheckConstraint(C.check_in("role", C.USER_ROLES), name="ck_app_users_role"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="viewer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AppSetting(Base):
    """Key/value settings, e.g. customizable follower-tier thresholds."""
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)


class Category(Base):
    """Admin-extendable categories for creators and brands."""
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("name", "kind", name="uq_categories_name_kind"),
        CheckConstraint(C.check_in("kind", C.CATEGORY_KINDS), name="ck_categories_kind"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


# ---------------------------------------------------------------- creators

class Creator(TimestampMixin, Base):
    __tablename__ = "creators"
    __table_args__ = (
        CheckConstraint(C.check_in("data_label", C.DATA_LABELS), name="ck_creators_data_label"),
        CheckConstraint(f"region IS NULL OR {C.check_in('region', C.REGIONS)}", name="ck_creators_region"),
        Index("ix_creators_province", "province"),
        Index("ix_creators_region", "region"),
        Index("ix_creators_category", "category_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200))
    username: Mapped[str | None] = mapped_column(String(100), index=True)  # primary handle
    biography: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    region: Mapped[str | None] = mapped_column(String(30))
    province: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    language: Mapped[str | None] = mapped_column(String(50))  # e.g. "th,en"
    # Only when lawfully and reliably provided — never guessed from name/appearance/language.
    nationality: Mapped[str | None] = mapped_column(String(80))
    nationality_source: Mapped[str | None] = mapped_column(String(300))
    data_label: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    category: Mapped[Category | None] = relationship()
    social_accounts: Mapped[list["SocialAccount"]] = relationship(
        back_populates="creator", cascade="all, delete-orphan", order_by="SocialAccount.id"
    )
    contacts: Mapped[list["CreatorContact"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    metrics: Mapped[list["CreatorMetric"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    relationships: Mapped[list["BrandRelationship"]] = relationship(
        back_populates="creator", cascade="all, delete-orphan"
    )

    @property
    def max_followers(self) -> int:
        return max((a.follower_count or 0 for a in self.social_accounts), default=0)


class SocialAccount(Base):
    """One row per platform account. Usernames are never assumed identical across platforms."""
    __tablename__ = "social_accounts"
    __table_args__ = (
        UniqueConstraint("platform", "username", name="uq_social_accounts_platform_username"),
        CheckConstraint(C.check_in("platform", C.PLATFORMS), name="ck_social_accounts_platform"),
        CheckConstraint(C.check_in("data_label", C.DATA_LABELS), name="ck_social_accounts_data_label"),
        CheckConstraint("follower_count IS NULL OR follower_count >= 0", name="ck_social_followers_nonneg"),
        CheckConstraint("following_count IS NULL OR following_count >= 0", name="ck_social_following_nonneg"),
        Index("ix_social_accounts_followers", "follower_count"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    username: Mapped[str] = mapped_column(String(100), nullable=False)
    profile_url: Mapped[str | None] = mapped_column(String(500))
    profile_picture_url: Mapped[str | None] = mapped_column(String(1000))
    follower_count: Mapped[int | None] = mapped_column(BigInteger)
    # A following COUNT — this is NOT a following list.
    following_count: Mapped[int | None] = mapped_column(BigInteger)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    provider_source: Mapped[str | None] = mapped_column(String(100))
    data_label: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)

    creator: Mapped[Creator] = relationship(back_populates="social_accounts")


class CreatorMetric(Base):
    """Point-in-time performance snapshot (history kept, never overwritten)."""
    __tablename__ = "creator_metrics"
    __table_args__ = (
        CheckConstraint(C.check_in("data_label", C.DATA_LABELS), name="ck_creator_metrics_data_label"),
        CheckConstraint("engagement_rate IS NULL OR (engagement_rate >= 0 AND engagement_rate <= 100)",
                        name="ck_creator_metrics_er"),
        Index("ix_creator_metrics_creator_time", "creator_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False)
    social_account_id: Mapped[int | None] = mapped_column(ForeignKey("social_accounts.id", ondelete="SET NULL"))
    followers: Mapped[int | None] = mapped_column(BigInteger)
    engagement_rate: Mapped[float | None] = mapped_column(Float)  # percent, e.g. 3.4
    average_views: Mapped[int | None] = mapped_column(BigInteger)
    average_likes: Mapped[int | None] = mapped_column(BigInteger)
    average_comments: Mapped[int | None] = mapped_column(BigInteger)
    posts_per_week: Mapped[float | None] = mapped_column(Float)
    estimated_reach: Mapped[int | None] = mapped_column(BigInteger)  # always an ESTIMATE
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    data_source: Mapped[str | None] = mapped_column(String(100))
    data_label: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)

    creator: Mapped[Creator] = relationship(back_populates="metrics")
    social_account: Mapped[SocialAccount | None] = relationship()


class CreatorContact(Base):
    """PUBLIC BUSINESS contacts only. Private personal contact details are never stored."""
    __tablename__ = "creator_contacts"
    __table_args__ = (
        CheckConstraint(C.check_in("contact_type", C.CONTACT_TYPES), name="ck_creator_contacts_type"),
        CheckConstraint(C.check_in("verification_status", C.CONTACT_VERIFICATION),
                        name="ck_creator_contacts_verification"),
        UniqueConstraint("creator_id", "contact_type", "contact_value", name="uq_creator_contacts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_type: Mapped[str] = mapped_column(String(40), nullable=False)
    contact_value: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    creator: Mapped[Creator] = relationship(back_populates="contacts")


# ---------------------------------------------------------------- brands

class Brand(TimestampMixin, Base):
    __tablename__ = "brands"
    __table_args__ = (
        CheckConstraint(C.check_in("data_label", C.DATA_LABELS), name="ck_brands_data_label"),
        Index("ix_brands_category", "category_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brand_name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    industry: Mapped[str | None] = mapped_column(String(100))
    product_category: Mapped[str | None] = mapped_column(String(100))
    website: Mapped[str | None] = mapped_column(String(500))
    country: Mapped[str | None] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    pr_agency: Mapped[str | None] = mapped_column(String(200))
    data_label: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)

    category: Mapped[Category | None] = relationship()
    social_accounts: Mapped[list["BrandSocialAccount"]] = relationship(
        back_populates="brand", cascade="all, delete-orphan"
    )
    contacts: Mapped[list["BrandContact"]] = relationship(back_populates="brand", cascade="all, delete-orphan")
    relationships: Mapped[list["BrandRelationship"]] = relationship(back_populates="brand", cascade="all, delete-orphan")


class BrandSocialAccount(Base):
    __tablename__ = "brand_social_accounts"
    __table_args__ = (
        UniqueConstraint("platform", "username", name="uq_brand_social_platform_username"),
        CheckConstraint(C.check_in("platform", C.PLATFORMS), name="ck_brand_social_platform"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    username: Mapped[str] = mapped_column(String(100), nullable=False)
    profile_url: Mapped[str | None] = mapped_column(String(500))

    brand: Mapped[Brand] = relationship(back_populates="social_accounts")


class BrandContact(Base):
    __tablename__ = "brand_contacts"
    __table_args__ = (
        CheckConstraint(C.check_in("contact_type", C.CONTACT_TYPES), name="ck_brand_contacts_type"),
        CheckConstraint(C.check_in("verification_status", C.CONTACT_VERIFICATION),
                        name="ck_brand_contacts_verification"),
        UniqueConstraint("brand_id", "contact_type", "contact_value", name="uq_brand_contacts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    contact_type: Mapped[str] = mapped_column(String(40), nullable=False)
    contact_value: Mapped[str] = mapped_column(String(500), nullable=False)
    department: Mapped[str | None] = mapped_column(String(100))  # e.g. "Marketing", "PR"
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    brand: Mapped[Brand] = relationship(back_populates="contacts")


# ---------------------------------------------------------------- evidence & relationships

class Evidence(Base):
    """A source that supports a relationship. Nothing is recorded without one."""
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(C.check_in("evidence_type", C.EVIDENCE_TYPES), name="ck_evidence_type"),
        CheckConstraint(C.check_in("verification_status", C.VERIFICATION_STATUSES), name="ck_evidence_verification"),
        CheckConstraint(C.check_in("permission_status", C.PERMISSION_STATUSES), name="ck_evidence_permission"),
        CheckConstraint(C.check_in("data_label", C.DATA_LABELS), name="ck_evidence_data_label"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_platform: Mapped[str] = mapped_column(String(50), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="needs_review", nullable=False)
    collection_method: Mapped[str] = mapped_column(String(100), default="manual_research", nullable=False)
    permission_status: Mapped[str] = mapped_column(String(30), default="public", nullable=False)
    data_label: Mapped[str] = mapped_column(String(20), default="unverified", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class BrandRelationship(Base):
    __tablename__ = "brand_relationships"
    __table_args__ = (
        CheckConstraint(C.check_in("relationship_type", C.RELATIONSHIP_TYPES), name="ck_rel_type"),
        CheckConstraint(C.check_in("verification_status", C.VERIFICATION_STATUSES), name="ck_rel_verification"),
        CheckConstraint(C.check_in("permission_status", C.PERMISSION_STATUSES), name="ck_rel_permission"),
        CheckConstraint(f"collaboration_kind IS NULL OR {C.check_in('collaboration_kind', C.COLLABORATION_KINDS)}",
                        name="ck_rel_collab_kind"),
        CheckConstraint("relationship_type = 'collaborated' OR collaboration_kind IS NULL",
                        name="ck_rel_collab_kind_only_for_collab"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_rel_confidence_range"),
        UniqueConstraint("creator_id", "brand_id", "relationship_type", "evidence_id", name="uq_rel_evidence"),
        Index("ix_rel_brand_type", "brand_id", "relationship_type"),
        Index("ix_rel_creator_type", "creator_id", "relationship_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(20), nullable=False)
    collaboration_kind: Mapped[str | None] = mapped_column(String(30))
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="needs_review", nullable=False)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="RESTRICT"), nullable=False)
    discovered_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    provider_source: Mapped[str] = mapped_column(String(100), default="manual_research", nullable=False)
    permission_status: Mapped[str] = mapped_column(String(30), default="public", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    creator: Mapped[Creator] = relationship(back_populates="relationships")
    brand: Mapped[Brand] = relationship(back_populates="relationships")
    evidence: Mapped[Evidence] = relationship()


# ---------------------------------------------------------------- campaigns & CRM (used from Phase 6)

class Campaign(TimestampMixin, Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        CheckConstraint(C.check_in("status", C.CAMPAIGN_STATUSES), name="ck_campaign_status"),
        CheckConstraint("end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="ck_campaign_dates"),
        CheckConstraint("budget IS NULL OR budget >= 0", name="ck_campaign_budget"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id", ondelete="SET NULL"), index=True)
    campaign_name: Mapped[str] = mapped_column(String(200), nullable=False)
    campaign_objective: Mapped[str | None] = mapped_column(Text)
    product: Mapped[str | None] = mapped_column(String(200))
    target_audience: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(200))
    creator_category: Mapped[str | None] = mapped_column(String(100))
    min_followers: Mapped[int | None] = mapped_column(BigInteger)
    max_followers: Mapped[int | None] = mapped_column(BigInteger)
    preferred_platforms: Mapped[list | None] = mapped_column(JSON)
    required_content: Mapped[str | None] = mapped_column(Text)
    budget: Mapped[float | None] = mapped_column(Numeric(14, 2))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)


class CampaignCreator(Base):
    __tablename__ = "campaign_creators"
    __table_args__ = (
        UniqueConstraint("campaign_id", "creator_id", name="uq_campaign_creator"),
        CheckConstraint("matching_score IS NULL OR (matching_score >= 0 AND matching_score <= 100)",
                        name="ck_campaign_creator_score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False)
    matching_score: Mapped[float | None] = mapped_column(Float)
    score_explanation: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default="suggested", nullable=False)


class Outreach(Base):
    __tablename__ = "outreach"
    __table_args__ = (CheckConstraint(C.check_in("status", C.OUTREACH_STATUSES), name="ck_outreach_status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int | None] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), index=True)
    brand_id: Mapped[int | None] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), index=True)
    contact_channel: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="not_contacted", nullable=False)
    message_draft: Mapped[str | None] = mapped_column(Text)
    human_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    follow_up_date: Mapped[date | None] = mapped_column(Date)
    internal_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


# ---------------------------------------------------------------- providers, consent, audit

class ProviderSource(Base):
    __tablename__ = "provider_sources"
    __table_args__ = (
        CheckConstraint(C.check_in("permission_status", C.PROVIDER_PERMISSION), name="ck_provider_permission"),
        CheckConstraint(C.check_in("configuration_status", C.PROVIDER_CONFIG), name="ck_provider_config"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    endpoint: Mapped[str | None] = mapped_column(String(500))
    permission_status: Mapped[str] = mapped_column(String(20), default="not_evaluated", nullable=False)
    configuration_status: Mapped[str] = mapped_column(String(20), default="not_configured", nullable=False)
    evaluation: Mapped[dict | None] = mapped_column(JSON)  # checklist answers, each with a source
    last_sync: Mapped[datetime | None] = mapped_column(UTCDateTime())


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    __table_args__ = (
        CheckConstraint("expiry_date IS NULL OR expiry_date >= consent_date", name="ck_consent_dates"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_scope: Mapped[str] = mapped_column(String(300), nullable=False)
    consent_date: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    expiry_date: Mapped[datetime | None] = mapped_column(UTCDateTime())
    withdrawal_date: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict | None] = mapped_column(JSON)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False, index=True)
