"""Request/response shapes (Pydantic). These validate every input before it reaches the database."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from . import constants as C

Platform = Literal["instagram", "tiktok", "youtube", "facebook", "x", "other"]
DataLabel = Literal["mock", "verified", "unverified", "estimated"]
Region = Literal["Bangkok", "Central", "Northern", "Northeastern", "Eastern", "Western", "Southern"]
RelType = Literal["follows", "collaborated", "wishlist", "mentioned"]
VerStatus = Literal["confirmed", "high_confidence", "needs_review", "unverified", "rejected", "expired"]
ContactType = Literal[
    "business_email", "business_phone", "website", "contact_form",
    "agency", "management", "business_inquiry", "line_official_account",
]
ContactVer = Literal["verified", "unverified", "needs_review", "invalid"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- categories

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["creator", "brand"]


class CategoryOut(ORM):
    id: int
    name: str
    kind: str


# ---------------------------------------------------------------- social accounts / metrics / contacts

class SocialAccountIn(BaseModel):
    platform: Platform
    username: str = Field(min_length=1, max_length=100)
    profile_url: HttpUrl | None = None
    profile_picture_url: HttpUrl | None = None
    follower_count: int | None = Field(default=None, ge=0)
    following_count: int | None = Field(default=None, ge=0)
    is_primary: bool = False
    provider_source: str | None = None
    data_label: DataLabel = "unverified"

    @field_validator("username")
    @classmethod
    def strip_at(cls, v: str) -> str:
        return v.strip().lstrip("@")


class SocialAccountOut(ORM):
    id: int
    platform: str
    username: str
    profile_url: str | None
    profile_picture_url: str | None
    follower_count: int | None
    following_count: int | None
    is_primary: bool
    last_synced_at: datetime | None
    provider_source: str | None
    data_label: str


class MetricIn(BaseModel):
    social_account_id: int | None = None
    followers: int | None = Field(default=None, ge=0)
    engagement_rate: float | None = Field(default=None, ge=0, le=100)
    average_views: int | None = Field(default=None, ge=0)
    average_likes: int | None = Field(default=None, ge=0)
    average_comments: int | None = Field(default=None, ge=0)
    posts_per_week: float | None = Field(default=None, ge=0)
    estimated_reach: int | None = Field(default=None, ge=0)
    data_source: str | None = None
    data_label: DataLabel = "unverified"


class MetricOut(ORM):
    id: int
    social_account_id: int | None
    followers: int | None
    engagement_rate: float | None
    average_views: int | None
    average_likes: int | None
    average_comments: int | None
    posts_per_week: float | None
    estimated_reach: int | None
    recorded_at: datetime
    data_source: str | None
    data_label: str


class ContactIn(BaseModel):
    """Public BUSINESS contacts only. A source URL proving it is public is required."""
    contact_type: ContactType
    contact_value: str = Field(min_length=1, max_length=500)
    source_url: HttpUrl
    verification_status: ContactVer = "unverified"
    department: str | None = None  # brands only


class ContactOut(ORM):
    id: int
    contact_type: str
    contact_value: str
    source_url: str
    verification_status: str
    last_verified_at: datetime | None


# ---------------------------------------------------------------- creators

class CreatorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    display_name: str | None = None
    username: str | None = None
    biography: str | None = None
    category_id: int | None = None
    region: Region | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    language: str | None = Field(default=None, description="Comma-separated, e.g. 'th,en'")
    nationality: str | None = None
    nationality_source: str | None = Field(default=None, description="Required if nationality is set")
    data_label: DataLabel = "unverified"
    social_accounts: list[SocialAccountIn] = []

    @model_validator(mode="after")
    def nationality_needs_source(self):
        # Never inferred from name, appearance or language — only stored with a lawful, reliable source.
        if self.nationality and not self.nationality_source:
            raise ValueError("nationality may only be stored with a lawful, reliable source (nationality_source)")
        return self


class CreatorUpdate(BaseModel):
    name: str | None = None
    display_name: str | None = None
    username: str | None = None
    biography: str | None = None
    category_id: int | None = None
    region: Region | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    language: str | None = None
    data_label: DataLabel | None = None


class RelationshipCounts(BaseModel):
    follows: int = 0
    collaborated: int = 0
    wishlist: int = 0
    mentioned: int = 0
    total: int = 0


class CreatorSummary(ORM):
    """One row in search results."""
    id: int
    name: str
    display_name: str | None
    username: str | None
    category: str | None
    region: str | None
    province: str | None
    city: str | None
    language: str | None
    platforms: list[str]
    profile_picture_url: str | None
    followers: int
    engagement_rate: float | None
    tier: str | None
    relationship_counts: RelationshipCounts
    has_business_contact: bool
    last_verified_at: datetime | None
    data_label: str


class CreatorDetail(CreatorSummary):
    biography: str | None
    district: str | None
    nationality: str | None
    nationality_source: str | None
    social_accounts: list[SocialAccountOut]
    contacts: list[ContactOut]
    metrics: list[MetricOut]
    created_at: datetime
    updated_at: datetime


class Page(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------- brands

class BrandSocialIn(BaseModel):
    platform: Platform
    username: str
    profile_url: HttpUrl | None = None


class BrandSocialOut(ORM):
    id: int
    platform: str
    username: str
    profile_url: str | None


class BrandIn(BaseModel):
    brand_name: str = Field(min_length=1, max_length=200)
    category_id: int | None = None
    industry: str | None = None
    product_category: str | None = None
    website: HttpUrl | None = None
    country: str | None = None
    description: str | None = None
    pr_agency: str | None = None
    data_label: DataLabel = "unverified"
    social_accounts: list[BrandSocialIn] = []


class BrandUpdate(BaseModel):
    brand_name: str | None = None
    category_id: int | None = None
    industry: str | None = None
    product_category: str | None = None
    website: HttpUrl | None = None
    country: str | None = None
    description: str | None = None
    pr_agency: str | None = None
    data_label: DataLabel | None = None


class BrandSummary(ORM):
    id: int
    brand_name: str
    category: str | None
    industry: str | None
    country: str | None
    website: str | None
    data_label: str
    relationship_counts: RelationshipCounts


class BrandDetail(BrandSummary):
    product_category: str | None
    description: str | None
    pr_agency: str | None
    social_accounts: list[BrandSocialOut]
    contacts: list[ContactOut]


# ---------------------------------------------------------------- evidence & relationships

class EvidenceIn(BaseModel):
    source_url: HttpUrl
    source_platform: str = Field(min_length=1, max_length=50)
    evidence_type: Literal[tuple(C.EVIDENCE_TYPES)]  # type: ignore[valid-type]
    evidence_excerpt: str = Field(min_length=5, description="Quote or description of what the source shows")
    observed_at: datetime | None = None
    collection_method: str = "manual_research"
    permission_status: Literal["public", "consented", "licensed_provider", "restricted", "unknown"] = "public"
    data_label: DataLabel = "unverified"


class EvidenceOut(ORM):
    id: int
    source_url: str
    source_platform: str
    evidence_type: str
    evidence_excerpt: str
    observed_at: datetime
    verification_status: str
    collection_method: str
    permission_status: str
    data_label: str


class RelationshipIn(BaseModel):
    creator_id: int
    brand_id: int
    relationship_type: RelType
    collaboration_kind: Literal[tuple(C.COLLABORATION_KINDS)] | None = None  # type: ignore[valid-type]
    confidence: float = Field(ge=0, le=1)
    verification_status: VerStatus = "needs_review"
    provider_source: str = "manual_research"
    notes: str | None = None
    evidence: EvidenceIn


class RelationshipVerify(BaseModel):
    verification_status: VerStatus
    confidence: float | None = Field(default=None, ge=0, le=1)
    notes: str | None = None


class RelationshipOut(ORM):
    id: int
    creator_id: int
    creator_name: str
    brand_id: int
    brand_name: str
    relationship_type: str
    collaboration_kind: str | None
    confidence: float
    verification_status: str
    discovered_at: datetime
    last_verified_at: datetime | None
    provider_source: str
    permission_status: str
    notes: str | None
    evidence: EvidenceOut


# ---------------------------------------------------------------- tiers

class TierDef(BaseModel):
    tier: str
    label: str
    min: int = Field(ge=1)
    max: int | None = None
