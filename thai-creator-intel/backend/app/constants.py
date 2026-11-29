"""Fixed vocabularies used across the platform.

Stored as plain text columns guarded by CHECK constraints so the same schema works
on SQLite (local) and PostgreSQL (Supabase).
"""

PLATFORMS = ["instagram", "tiktok", "youtube", "facebook", "x", "other"]

# Rule 11: every data record says where it stands.
DATA_LABELS = ["mock", "verified", "unverified", "estimated"]

REGIONS = ["Bangkok", "Central", "Northern", "Northeastern", "Eastern", "Western", "Southern"]

RELATIONSHIP_TYPES = ["follows", "collaborated", "wishlist", "mentioned"]

VERIFICATION_STATUSES = ["confirmed", "high_confidence", "needs_review", "unverified", "rejected", "expired"]

# How a collaboration happened. Kept separate so paid partnerships are never
# confused with gifted products, affiliate links or event attendance.
COLLABORATION_KINDS = [
    "paid_partnership",
    "brand_ambassador",
    "sponsored_content",
    "campaign",
    "gifted_product",
    "affiliate",
    "event_attendance",
    "other",
]

EVIDENCE_TYPES = [
    "verified_follow_data",      # a permitted provider/API explicitly returned the follow
    "creator_authorized_data",   # the creator connected their account and consented
    "paid_partnership_label",    # platform "Paid partnership" label
    "sponsored_post",
    "ambassador_announcement",
    "campaign_announcement",
    "event_participation",
    "gifted_product",
    "affiliate_content",
    "press_release",
    "interview_statement",
    "public_post_statement",
    "creator_submission",        # creator told us directly (e.g. via form)
    "tag_or_mention",
    "other",
]

# Which kinds of evidence are allowed to support which relationship type.
# This is the core safety rule: a mention can never "become" a follow or a collaboration.
ALLOWED_EVIDENCE_FOR_RELATIONSHIP = {
    "follows": {"verified_follow_data", "creator_authorized_data"},
    "collaborated": {
        "paid_partnership_label", "sponsored_post", "ambassador_announcement",
        "campaign_announcement", "event_participation", "gifted_product",
        "affiliate_content", "press_release", "creator_submission",
    },
    "wishlist": {"interview_statement", "public_post_statement", "creator_submission"},
    "mentioned": set(EVIDENCE_TYPES),  # any public evidence can show a mention
}

PERMISSION_STATUSES = ["public", "consented", "licensed_provider", "restricted", "unknown"]

# Only business / professional contact channels are stored. No personal contacts.
CONTACT_TYPES = [
    "business_email", "business_phone", "website", "contact_form",
    "agency", "management", "business_inquiry", "line_official_account",
]

CONTACT_VERIFICATION = ["verified", "unverified", "needs_review", "invalid"]

USER_ROLES = ["super_admin", "researcher", "marketing_manager", "viewer", "creator"]

CATEGORY_KINDS = ["creator", "brand"]

DEFAULT_CATEGORIES = [
    "Fashion", "Beauty", "Skincare", "Cosmetics", "Restaurants", "Food and beverages",
    "Hotels", "Travel", "Tourism", "Fitness", "Health and wellness", "Technology",
    "Electronics", "Automotive", "Real estate", "Luxury", "Lifestyle", "Entertainment",
    "Finance", "Education", "Gaming", "E-commerce", "Retail", "Events", "Other",
]

CAMPAIGN_STATUSES = ["draft", "active", "completed", "cancelled"]
OUTREACH_STATUSES = [
    "not_contacted", "draft_prepared", "contacted", "replied",
    "interested", "negotiating", "confirmed", "declined",
]
PROVIDER_PERMISSION = ["not_evaluated", "evaluating", "approved", "rejected"]
PROVIDER_CONFIG = ["not_configured", "mock", "configured", "error"]


def check_in(column: str, values: list[str]) -> str:
    """Build a SQL CHECK expression like: platform IN ('a','b')."""
    quoted = ",".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"
