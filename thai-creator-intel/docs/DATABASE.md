# Database schema

Created by `backend/alembic/versions/0001_initial_schema.py` (tables) and `0002_enable_rls.py` (Supabase security).
Source of truth: `backend/app/models.py`.

| Table | Purpose | Key rules |
|---|---|---|
| `app_users` | Platform users (id = Supabase user id) | role ∈ super_admin, researcher, marketing_manager, viewer, creator |
| `app_settings` | Key/value settings (e.g. tier thresholds) | |
| `categories` | Admin-extendable creator & brand categories | unique (name, kind) |
| `creators` | Unified creator profile | region/province validated against the 77 provinces; nationality only with a source; `data_label` |
| `social_accounts` | One row per platform account | unique (platform, username); follower/following counts ≥ 0 |
| `creator_metrics` | Performance snapshots (history kept) | engagement 0–100 %; estimated reach labelled as estimated |
| `creator_contacts` | Public **business** contacts only | contact_type from a business-only list; source_url required |
| `brands` | Brand profile | unique brand_name |
| `brand_social_accounts` | Brand accounts per platform | unique (platform, username) |
| `brand_contacts` | Public brand/marketing/PR contacts | source_url required |
| `evidence` | Source behind a relationship | source_url, platform, type, excerpt, permission, verification |
| `brand_relationships` | follows / collaborated / wishlist / mentioned | evidence_id required; confidence 0–1; collaboration_kind only for collaborations |
| `campaigns`, `campaign_creators` | Phase 5–6 | dates/budget/score checks |
| `outreach` | Phase 6 CRM | `human_reviewed` flag — nothing is sent automatically |
| `provider_sources` | Provider approval & config state + evaluation checklist | |
| `consent_records` | Creator consent scope, dates, withdrawal | expiry ≥ consent date |
| `audit_logs` | Who did what, when | indexed by entity |

Creator tier is **not a column**: it is calculated from the highest follower count across the creator's accounts and the thresholds in `app_settings`.
