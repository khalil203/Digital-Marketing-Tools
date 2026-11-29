# Security & PDPA checklist

Status of each requirement from the project brief. ✅ = implemented and tested · 📋 = needs action by you.

## Access & authentication
- ✅ Supabase Auth; the API verifies tokens with Supabase's public keys (JWKS) or the legacy secret
- ✅ Roles: Super Admin, Researcher, Marketing Manager, Viewer, Creator — checked on every endpoint
- ✅ First Super Admin via `BOOTSTRAP_ADMIN_EMAIL` (only while none exists); teammates by invitation
- ✅ Unknown sign-ups become *creator* accounts that can see only their own claimed profile
- ✅ Production refuses to start without real logins and PostgreSQL; mock data and mock provider are disabled
- ✅ No social-media passwords are ever requested or stored

## Data protection (PDPA)
- ✅ Purpose limitation & minimisation: only public professional data and business contacts; nationality only with a lawful source
- ✅ Lawful basis recorded: consent records (scope, date, expiry, withdrawal, privacy-notice version)
- ✅ Privacy notice page (`/privacy`) — 📋 fill in operator name/contact and have it reviewed by a Thai lawyer
- ✅ Data-subject rights: creators can access/export (JSON), withdraw consent, and erase their profile in the creator portal; admins can delete any creator; all logged in the DSR log
- ✅ Retention: unverified relationships expire (default 365 days); rejected submissions and findings are purged after 90 days; expired consents are treated as withdrawn; consent-based follows expire when consent is withdrawn
- ✅ Human review of uncertain or sensitive findings (needs-review queue, pending findings, submissions)
- ✅ Audit log of every create / update / delete / verify / export-relevant action

## Infrastructure
- ✅ Encryption in transit: Render and Supabase serve HTTPS only; HSTS header in production
- ✅ Row Level Security enabled on all 29 tables — Supabase's public REST API cannot read them
- ✅ Secrets only in environment variables; `.env` files are git-ignored; repo scanned — no secrets committed
- ✅ Rate limiting per IP (stricter for public form, research, exports, reports)
- ✅ Security headers (nosniff, frame deny, referrer policy, no-store); API docs disabled in production
- ✅ Web research: public addresses only (blocks localhost/private networks), no redirects followed, robots.txt respected, social platforms excluded, size/time limits
- ✅ Dependency audit at build time: `pip-audit` → no known vulnerabilities; `npm audit` → 0 vulnerabilities
- ✅ CI runs all tests on SQLite and PostgreSQL on every push
- 📋 Backups: follow `DEPLOYMENT.md → Backups` and test a restore once
- 📋 Decide GitHub repository visibility (currently public)

## Platform terms
- ✅ Official APIs only for social platforms; no login bypass, no private content
- ✅ Instagram: follow lists are never inferred — a following count is not a following list
- ✅ No automated or bulk DMs; outreach drafts require human approval and are sent by the user
- 📋 Read and accept each provider's terms before approving it in Data Providers
