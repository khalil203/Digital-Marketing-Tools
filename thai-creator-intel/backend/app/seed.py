"""Development seed data.

EVERYTHING HERE IS FICTIONAL. Names end in "[MOCK]", usernames start with "mock_",
links point to example.com (a domain reserved for examples), and every row has
data_label = 'mock'. No real creator, brand or relationship is represented.

Run manually:  python -m app.seed
"""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import constants as C
from .models import (
    Brand, BrandContact, BrandRelationship, BrandSocialAccount, Category, Creator, CreatorContact,
    CreatorMetric, Evidence, ProviderSource, SocialAccount, utcnow,
)
from .reference.thailand import find_province

MOCK = "mock"

BRANDS = [
    ("Siam Glow Skincare [MOCK]", "Skincare", "Beauty", "Thailand"),
    ("Mekong Coffee Roasters [MOCK]", "Food and beverages", "Food and beverages", "Thailand"),
    ("Andaman Bay Resorts [MOCK]", "Hotels", "Travel", "Thailand"),
    ("Kinetic Run Gear [MOCK]", "Fitness", "Sportswear", "Thailand"),
    ("NovaPhone Electronics [MOCK]", "Electronics", "Technology", "Singapore"),
    ("Lanna Threads Fashion [MOCK]", "Fashion", "Fashion", "Thailand"),
    ("Tuk Tuk Eats Delivery [MOCK]", "E-commerce", "Food delivery", "Thailand"),
    ("Pixel Arena Gaming [MOCK]", "Gaming", "Gaming", "Thailand"),
]

# name, username, platform accounts [(platform, followers, ER%)], category, province, city, language
CREATORS = [
    ("Ploy Eats BKK [MOCK]", "mock_ploy_eats", [("instagram", 86_400, 4.2), ("tiktok", 152_000, 7.9)],
     "Food and beverages", "Bangkok", "Bangkok", "th,en"),
    ("Nong Fah Beauty [MOCK]", "mock_nongfah_beauty", [("instagram", 412_000, 2.9), ("youtube", 98_000, 3.1)],
     "Beauty", "Bangkok", "Bangkok", "th"),
    ("Chiang Mai Cafe Hopper [MOCK]", "mock_cnx_cafehopper", [("instagram", 7_850, 8.4)],
     "Food and beverages", "Chiang Mai", "Mueang Chiang Mai", "th,en"),
    ("Isan Farm Life [MOCK]", "mock_isan_farmlife", [("tiktok", 2_300, 11.2)],
     "Lifestyle", "Udon Thani", "Mueang Udon Thani", "th"),
    ("Korat Gamer Boy [MOCK]", "mock_korat_gamer", [("youtube", 1_350_000, 2.1), ("tiktok", 640_000, 5.0)],
     "Gaming", "Nakhon Ratchasima", "Mueang Nakhon Ratchasima", "th"),
    ("Phuket Island Runner [MOCK]", "mock_phuket_runner", [("instagram", 23_400, 5.6)],
     "Fitness", "Phuket", "Patong", "th,en"),
    ("Krabi Travel Couple [MOCK]", "mock_krabi_couple", [("instagram", 288_000, 3.3), ("youtube", 145_000, 2.4)],
     "Travel", "Krabi", "Ao Nang", "en,th"),
    ("Pattaya Night Bites [MOCK]", "mock_pattaya_bites", [("tiktok", 54_000, 6.8)],
     "Restaurants", "Chonburi", "Pattaya", "th"),
    ("Hat Yai Tech Talk [MOCK]", "mock_hatyai_tech", [("youtube", 760_000, 1.9)],
     "Technology", "Songkhla", "Hat Yai", "th"),
    ("Kanchanaburi Outdoor [MOCK]", "mock_kan_outdoor", [("instagram", 9_100, 7.1)],
     "Travel", "Kanchanaburi", "Mueang Kanchanaburi", "th"),
    ("Silom Street Style [MOCK]", "mock_silom_style", [("instagram", 132_000, 3.8)],
     "Fashion", "Bangkok", "Bangkok", "th,en"),
    ("Rayong Fruit Mama [MOCK]", "mock_rayong_fruitmama", [("facebook", 18_700, 4.9)],
     "Food and beverages", "Rayong", "Mueang Rayong", "th"),
    ("Nan Slow Living [MOCK]", "mock_nan_slowliving", [("instagram", 640, 12.5)],
     "Lifestyle", "Nan", "Mueang Nan", "th"),
    ("Hua Hin Golf Uncle [MOCK]", "mock_huahin_golf", [("youtube", 41_000, 3.0)],
     "Lifestyle", "Prachuap Khiri Khan", "Hua Hin", "th"),
    ("Khon Kaen Glow Up [MOCK]", "mock_kk_glowup", [("tiktok", 520_000, 6.2), ("instagram", 77_000, 3.5)],
     "Beauty", "Khon Kaen", "Mueang Khon Kaen", "th"),
    ("Ayutthaya History Walks [MOCK]", "mock_ayutthaya_walks", [("youtube", 3_400, 9.0), ("x", 1_200, 1.5)],
     "Education", "Phra Nakhon Si Ayutthaya", "Ayutthaya", "th,en"),
]

# creator username, brand index, type, collaboration kind, evidence type, confidence, status, permission, excerpt
RELATIONSHIPS = [
    ("mock_ploy_eats", 1, "collaborated", "paid_partnership", "paid_partnership_label", 0.95, "confirmed", "public",
     "[MOCK] Post carries a 'Paid partnership with Mekong Coffee Roasters' label."),
    ("mock_ploy_eats", 6, "mentioned", None, "tag_or_mention", 0.9, "confirmed", "public",
     "[MOCK] Caption tags the delivery app when reviewing a late-night meal."),
    ("mock_ploy_eats", 2, "wishlist", None, "interview_statement", 0.8, "high_confidence", "public",
     "[MOCK] In an interview the creator says she would love to review Andaman Bay Resorts."),
    ("mock_nongfah_beauty", 0, "collaborated", "brand_ambassador", "ambassador_announcement", 0.97, "confirmed",
     "public", "[MOCK] Brand press page announces the creator as 2026 brand ambassador."),
    ("mock_nongfah_beauty", 0, "follows", None, "creator_authorized_data", 0.99, "confirmed", "consented",
     "[MOCK] Creator connected her account and consented to sharing followed brand accounts."),
    ("mock_cnx_cafehopper", 1, "collaborated", "gifted_product", "gifted_product", 0.85, "high_confidence", "public",
     "[MOCK] Story says 'thank you for the gifted beans' — gifted, not a paid partnership."),
    ("mock_cnx_cafehopper", 1, "mentioned", None, "tag_or_mention", 0.9, "confirmed", "public",
     "[MOCK] Several posts tag the coffee brand's account."),
    ("mock_korat_gamer", 7, "collaborated", "sponsored_content", "sponsored_post", 0.92, "confirmed", "public",
     "[MOCK] Video description states 'Sponsored by Pixel Arena Gaming'."),
    ("mock_korat_gamer", 4, "mentioned", None, "tag_or_mention", 0.6, "needs_review", "public",
     "[MOCK] Phone appears in a video and is named briefly; no sign of sponsorship."),
    ("mock_phuket_runner", 3, "collaborated", "affiliate", "affiliate_content", 0.88, "high_confidence", "public",
     "[MOCK] Bio contains an affiliate discount code for Kinetic Run Gear."),
    ("mock_phuket_runner", 3, "wishlist", None, "creator_submission", 0.9, "confirmed", "consented",
     "[MOCK] Creator submitted a form listing Kinetic Run Gear as a dream partner."),
    ("mock_krabi_couple", 2, "collaborated", "event_attendance", "event_participation", 0.8, "high_confidence",
     "public", "[MOCK] Couple appears in the resort's public launch-event photo gallery."),
    ("mock_krabi_couple", 2, "mentioned", None, "tag_or_mention", 0.95, "confirmed", "public",
     "[MOCK] Reel geotags and tags the resort."),
    ("mock_silom_style", 5, "collaborated", "campaign", "campaign_announcement", 0.9, "confirmed", "public",
     "[MOCK] Brand's campaign page lists the creator in its Songkran 2026 lookbook."),
    ("mock_silom_style", 0, "mentioned", None, "public_post_statement", 0.5, "unverified", "public",
     "[MOCK] Comment reply mentions the skincare brand in passing."),
    ("mock_hatyai_tech", 4, "collaborated", "paid_partnership", "paid_partnership_label", 0.75, "needs_review",
     "public", "[MOCK] Label appears on one video but the brand name is partly cut off — needs human review."),
    ("mock_kk_glowup", 0, "wishlist", None, "public_post_statement", 0.85, "high_confidence", "public",
     "[MOCK] Post says 'my dream is to work with Siam Glow one day'."),
    ("mock_kk_glowup", 5, "mentioned", None, "tag_or_mention", 0.7, "needs_review", "public",
     "[MOCK] Outfit tagged in a story; could be a mention or undisclosed partnership."),
]


def ensure_categories(db: Session) -> None:
    """Default creator/brand categories exist in every environment (production included)."""
    have = {(c.name, c.kind) for c in db.scalars(select(Category)).all()}
    for kind in C.CATEGORY_KINDS:
        for name in C.DEFAULT_CATEGORIES:
            if (name, kind) not in have:
                db.add(Category(name=name, kind=kind))
    db.commit()


def seed(db: Session) -> bool:
    """Insert mock data only into an empty database. Returns True if seeded."""
    if db.scalar(select(func.count(Creator.id))):
        return False
    now = utcnow()

    ensure_categories(db)
    cats = {(c.name, c.kind): c for c in db.scalars(select(Category)).all()}

    brands = []
    for i, (name, cat, industry, country) in enumerate(BRANDS):
        slug = name.split(" [")[0].lower().replace(" ", "-")
        b = Brand(brand_name=name, category_id=cats[(cat, "brand")].id, industry=industry, country=country,
                  product_category=cat, website=f"https://{slug}.example.com",
                  description=f"Fictional brand for development and testing ({industry}).", data_label=MOCK)
        b.social_accounts.append(BrandSocialAccount(platform="instagram", username=f"mock_brand_{i}",
                                                    profile_url=f"https://example.com/mock/brand_{i}"))
        b.contacts.append(BrandContact(contact_type="business_email", contact_value=f"marketing@{slug}.example.com",
                                       department="Marketing", source_url=f"https://{slug}.example.com/contact",
                                       verification_status="unverified"))
        db.add(b)
        brands.append(b)
    db.flush()

    by_username: dict[str, Creator] = {}
    for idx, (name, uname, accounts, cat, province, city, lang) in enumerate(CREATORS):
        p = find_province(province)
        c = Creator(name=name, display_name=name.replace(" [MOCK]", ""), username=uname,
                    biography=f"Fictional {cat.lower()} creator from {province} used for testing.",
                    category_id=cats[(cat, "creator")].id, province=p["en"], region=p["region"], city=city,
                    language=lang, data_label=MOCK, created_at=now - timedelta(days=idx * 4))
        for j, (platform, followers, er) in enumerate(accounts):
            acc = SocialAccount(platform=platform, username=uname if j == 0 else f"{uname}_{platform}",
                                profile_url=f"https://example.com/mock/{platform}/{uname}",
                                follower_count=followers, following_count=max(50, followers // 300),
                                is_primary=j == 0, last_synced_at=now - timedelta(days=idx),
                                provider_source="mock", data_label=MOCK)
            c.social_accounts.append(acc)
            c.metrics.append(CreatorMetric(social_account=acc, followers=followers, engagement_rate=er,
                                           average_likes=int(followers * er / 100 * 0.9),
                                           average_comments=int(followers * er / 100 * 0.1),
                                           posts_per_week=3.0, estimated_reach=int(followers * 0.3),
                                           recorded_at=now - timedelta(days=idx), data_source="mock",
                                           data_label=MOCK))
        if idx % 3 != 2:  # some creators deliberately have no business contact
            c.contacts.append(CreatorContact(contact_type="business_email",
                                             contact_value=f"work@{uname.replace('_', '-')}.example.com",
                                             source_url=f"https://example.com/mock/{uname}/bio",
                                             verification_status="verified" if idx % 2 == 0 else "unverified",
                                             last_verified_at=now - timedelta(days=idx) if idx % 2 == 0 else None))
        db.add(c)
        by_username[uname] = c
    db.flush()

    for (uname, bi, rtype, kind, etype, conf, status, perm, excerpt) in RELATIONSHIPS:
        ev = Evidence(source_url=f"https://example.com/mock/evidence/{uname}/{bi}/{rtype}",
                      source_platform="instagram", evidence_type=etype, evidence_excerpt=excerpt,
                      observed_at=now - timedelta(days=10), verification_status=status,
                      collection_method="mock_seed", permission_status=perm, data_label=MOCK)
        db.add(ev)
        db.flush()
        db.add(BrandRelationship(
            creator_id=by_username[uname].id, brand_id=brands[bi].id, relationship_type=rtype,
            collaboration_kind=kind, confidence=conf, verification_status=status, evidence_id=ev.id,
            provider_source="mock", permission_status=perm, discovered_at=now - timedelta(days=10),
            last_verified_at=now - timedelta(days=2) if status in ("confirmed", "high_confidence") else None))

    db.add(ProviderSource(provider_name="mock", endpoint="internal", permission_status="approved",
                          configuration_status="mock"))
    db.commit()
    return True


if __name__ == "__main__":
    from .database import SessionLocal
    with SessionLocal() as s:
        print("Seeded mock data." if seed(s) else "Database already has creators — nothing added.")
