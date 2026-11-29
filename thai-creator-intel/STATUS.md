# Project status

_Last updated: 29 Nov 2026_

## ✅ Phase 1 — Working MVP (complete)
- [x] Project structure (backend + frontend)
- [x] Database: 18 tables, foreign keys, unique constraints, CHECK rules, indexes, Alembic migrations (tested up/down on SQLite and PostgreSQL 16)
- [x] Row Level Security migration for Supabase
- [x] Authentication layer: dev mode + Supabase JWT verification, 4 active roles, permission checks
- [x] Dashboard with all requested counters + charts by tier/region/category
- [x] Creator management: add, edit, delete (PDPA erasure), multi-platform accounts, metric history
- [x] Creator search: text (Thai/English), platform, tier, region, province (Thai or English name), category, language, follower range, engagement, business-contact, brand + relationship type, sorting, pagination, CSV export (Excel-safe Thai)
- [x] Customisable tier thresholds
- [x] Brand management + brand page with the 4 relationship types kept separate
- [x] Relationship records with mandatory evidence and the evidence/type rules
- [x] Human verification workflow (confirm / high confidence / reject)
- [x] Public business contacts with source + verification status
- [x] Data-provider interface, mock provider, disabled placeholders for Meta/Modash/HypeAuditor/Phyllo, evaluation checklist
- [x] Audit log, security headers, production safety locks
- [x] 52 automated tests passing (SQLite and PostgreSQL)

## ⏭ Phase 2 — Cloud deployment (next)
- [ ] Create Supabase project (free tier) and run migrations on it
- [ ] Supabase Auth sign-in page in the dashboard; first Super Admin user
- [ ] Push code to a private GitHub repository
- [ ] Deploy backend + dashboard on Render (free tier where possible)
- [ ] Rate limiting, backup policy, privacy notice page
- [ ] Security check before anything is public

## Later
- Phase 3 — Provider evaluation (with sources), Meta Graph API, TikTok/YouTube, Thai nano-creator discovery
- Phase 4 — Brand intelligence, public evidence research, brand-affinity scores
- Phase 5 — OpenAI: creator analysis, classification suggestions (human-reviewed), campaign matching, reports
- Phase 6 — CRM: campaigns, contacts, outreach drafts (human review, no bulk DMs), proposals
- Phase 7 — Creator profile claiming & consent portal, advanced analytics, teams, billing

## Decisions made
- Next.js **16** instead of 15: v15 ships a PostCSS version with a known high-severity advisory; v16 audits clean.
- Local development uses SQLite so you can start without any cloud account; production must use PostgreSQL (enforced).
- Mock brands and creators are fictional. Real brands (e.g. Nike) were deliberately not used, so no relationship is invented for a real company.
